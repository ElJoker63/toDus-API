"""Cliente XMPP/HTTP para ToDus, unificado mediante Mixins."""

import logging
import socket
import time
import re
from base64 import b64encode
from typing import Callable

from .base import ToDusClientBase
from .auth import ToDusAuthMixin
from .message import ToDusMessageMixin
from .file import ToDusFileMixin
from .profile import ToDusProfileMixin
from .channels import ToDusChannelMixin
from .status import ToDusStatusMixin
from .privacy import ToDusPrivacyMixin
from .block import ToDusBlockMixin
from .last import ToDusLastMixin
from .location import ToDusLocationMixin
from .call import ToDusCallMixin
from .rest import ToDusRestMixin
from ..errors import AuthenticationError, TokenExpiredError, ConnectionLostError
from ..types import FileType
from .. import util, parser, stanza

logger = logging.getLogger("todus")


class ToDusClient(
    ToDusAuthMixin,
    ToDusMessageMixin,
    ToDusFileMixin,
    ToDusProfileMixin,
    ToDusChannelMixin,
    ToDusStatusMixin,
    ToDusPrivacyMixin,
    ToDusBlockMixin,
    ToDusLastMixin,
    ToDusLocationMixin,
    ToDusCallMixin,
    ToDusRestMixin,
    ToDusClientBase,
):
    """Cliente unificado para la API de ToDus."""
    pass


class ToDusClient2(ToDusClient):
    """Cliente con persistencia de credenciales, soporte para grupos y auto-detección de destino."""

    def __init__(
        self,
        phone_number: str,
        password: str = "",
        proxy: str | None = None,
        db_path: str = "todus_cache.db",
        use_cache: bool = True,
        **kwargs,
    ) -> None:
        super().__init__(proxy=proxy, **kwargs)
        self.phone_number = util.normalize_phone(phone_number) if phone_number else ""
        self.password = (password or "").strip()
        self._token = ""
        self._group_client = None
        self._db_path = db_path
        if use_cache:
            from ..cache import SQLiteCache, MessageQueue
            from ..events import EventBus
            self.cache = SQLiteCache(db_path=db_path)
            self.queue = MessageQueue(db=self.cache, client=self)
            self.bus = EventBus()
            self._joined_groups: set[str] = {
                g["group_id"] for g in self.cache.get_joined_groups()
            }
        else:
            self.cache = None
            self.queue = None
            self.bus = None
            self._joined_groups = set()

    @property
    def token(self) -> str:
        return self._token

    @token.setter
    def token(self, value: str):
        self._token = value

    @property
    def registered(self) -> bool:
        return bool(self.phone_number and self.password)

    @property
    def logged(self) -> bool:
        return bool(self._token)

    @property
    def jid(self) -> str:
        """JID asociado al cliente."""
        if self.phone_number:
            return util.build_jid(self.phone_number)
        return ""

    @property
    def groups(self):
        """Acceso al cliente de grupos MUC Light."""
        if self._group_client is None:
            from ..group import GroupClient
            self._group_client = GroupClient(self)
        return self._group_client

    def login(self, phone: str = None, password: str = None) -> str:
        phone = phone or self.phone_number
        password = password or self.password
        if not phone or not password:
            raise AuthenticationError("Faltan credenciales (teléfono o contraseña)")
        self._token = super().login(phone, password)
        self.phone_number = util.normalize_phone(phone)
        return self._token

    def request_code(self, phone: str = None) -> None:
        phone = phone or self.phone_number
        super().request_code(phone)
        self.phone_number = util.normalize_phone(phone)

    def validate_code(self, code: str, phone: str = None) -> str:
        phone = phone or self.phone_number
        self.password = super().validate_code(phone, code)
        self.phone_number = util.normalize_phone(phone)
        return self.password

    def send_stanza(self, stanza_str: str) -> str:
        """
        Envía una stanza XML genérica usando el token actual.
        """
        if not self._token:
            raise AuthenticationError("No autenticado: token ausente")
        with self._xmpp_session(self._token) as sock:
            sock.send(stanza_str.encode())
        
        match = re.search(r" i=['\"]([^'\"]+)['\"]", stanza_str)
        return match.group(1) if match else ""

    def send_iq_and_wait(self, stanza_str: str, timeout: int = 15) -> dict:
        """
        Envía una stanza IQ y espera su respuesta de forma síncrona.
        """
        if not self._token:
            raise AuthenticationError("No autenticado")
            
        match = re.search(r" i=['\"]([^'\"]+)['\"]", stanza_str)
        iq_id = match.group(1) if match else ""
        
        with self._xmpp_session(self._token) as sock:
            sock.send(stanza_str.encode())
            if not iq_id:
                return {}
                
            start_time = time.time()
            while (time.time() - start_time) < timeout:
                response = self._recv_all(sock)
                if response is None:
                    raise ConnectionLostError("Conexión perdida esperando respuesta IQ")
                if response == "":
                    continue
                
                if f"i='{iq_id}'" in response or f'i="{iq_id}"' in response:
                    stanzas = parser.extract_all_stanzas(response)
                    for iq_str in stanzas.get("iqs", []):
                        if f"i='{iq_id}'" in iq_str or f'i="{iq_id}"' in iq_str:
                            return parser.parse_iq(iq_str)
                    
                    if "t='result'" in response or "t='error'" in response:
                        return parser.parse_iq(response)
        return {}

    def _is_group_target(self, target: str) -> bool:
        """Determina si el destino es un grupo o un teléfono."""
        if not target:
            return False
        target_str = str(target).strip()
        if "@" in target_str:
            return "muclight" in target_str

        if hasattr(self, "_joined_groups") and target_str in self._joined_groups:
            return True

        clean_phone = target_str.lstrip("+")
        if clean_phone.isdigit():
            # Número cubano de 8 dígitos (5XXXXXXX) o 10/11/12 dígitos empezando con 53
            if len(clean_phone) == 8 and clean_phone.startswith("5"):
                return False
            if len(clean_phone) >= 10 and clean_phone.startswith("53"):
                return False

        # Si contiene guiones o letras -> es grupo
        if re.search(r"[a-zA-Z-]", target_str):
            return True

        if clean_phone.isdigit() and len(clean_phone) <= 15:
            return False

        return True

    # --- Mensajería ---

    def send_message(self, to: str, body: str, reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            mid = stanza._generate_msg_id()
            pieces = stanza.group_chunked_messages(util.muc_jid(to), body, msg_id=mid, reply_to=reply_to)
            self.groups.send_raw(to, "".join(pieces))
            return mid
        return super().send_message(self._token, util.build_jid(to), body, reply_to=reply_to)

    def edit_message(self, to: str, new_body: str, original_msg_id: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.edit_message(to, new_body, original_msg_id)
        return super().edit_message(self._token, util.build_jid(to), new_body, original_msg_id)

    def delete_message(self, to: str, message_id: str, body: str = "", media_xml: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.delete_message(to, message_id, body=body, media_xml=media_xml)
        return super().delete_message(self._token, util.build_jid(to), message_id, body=body, media_xml=media_xml)

    def send_file_message(self, to: str, url: str, file_type: FileType, caption: str = "", file_name: str = "", file_size: int = 0, reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_file_message(util.muc_jid(to), url, file_name, file_size, caption, reply_to=reply_to))
        return super().send_file_message(self._token, util.build_jid(to), url, file_type, caption, file_name=file_name, file_size=file_size, reply_to=reply_to)

    def send_image_message(self, to: str, url: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", caption: str = "", reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_image_message(util.muc_jid(to), url, file_name, file_size, width, height, thumbnail, caption, reply_to=reply_to))
        return super().send_image_message(
            token=self._token,
            to_jid=util.build_jid(to),
            url=url,
            file_name=file_name,
            file_size=file_size,
            width=width,
            height=height,
            thumbnail=thumbnail,
            caption=caption,
            reply_to=reply_to
        )

    def send_video_message(self, to: str, url: str, video_id: str, file_name: str, file_size: int, duration: int, width: int, height: int, thumbnail: str, info_text: str = "", reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_video_message(util.muc_jid(to), url, video_id, file_name, file_size, duration, width, height, thumbnail, info_text, reply_to=reply_to))
        return super().send_video_message(
            token=self._token,
            to_jid=util.build_jid(to),
            url=url,
            video_id=video_id,
            file_name=file_name,
            file_size=file_size,
            duration=duration,
            width=width,
            height=height,
            thumbnail=thumbnail,
            info_text=info_text,
            reply_to=reply_to
        )

    def send_image_message_simple(self, to: str, url: str, file_name: str, file_size: int, reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_image_message_simple(util.muc_jid(to), url, file_name, file_size, reply_to=reply_to))
        return super().send_image_message_simple(self._token, util.build_jid(to), url, file_name, file_size, reply_to=reply_to)

    def send_sticker_message(self, to: str, sticker_id: str, sticker_name: str, sticker_pack: str, sticker_hash: str, reply_to: str = "",
                             sticker_url: str = "", sticker_size: int = 0, sticker_json: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_sticker_message(
                util.muc_jid(to), sticker_id, sticker_name, sticker_pack, sticker_hash, reply_to=reply_to,
                sticker_url=sticker_url, sticker_size=sticker_size, sticker_json=sticker_json))
        return super().send_sticker_message(self._token, util.build_jid(to), sticker_id, sticker_name, sticker_pack, sticker_hash, reply_to=reply_to,
                                            sticker_url=sticker_url, sticker_size=sticker_size, sticker_json=sticker_json)

    def send_chat_state(self, to: str, state: str) -> None:
        if not self._token: raise AuthenticationError("No autenticado")
        super().send_chat_state(self._token, util.build_jid(to), state)

    def send_location_message(self, to: str, lat: float, lon: float, zoom: float = 11.0, text: str = "", reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_location_message(util.muc_jid(to), lat, lon, zoom, text, reply_to=reply_to))
        return super().send_location_message(self._token, util.build_jid(to), lat, lon, zoom, text, reply_to=reply_to)

    def send_voice_message(self, to: str, url: str, voice_id: str, file_size: int, duration: int, wave_sample: str = "", reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_voice_message(util.muc_jid(to), url, voice_id, file_size, duration, wave_sample, reply_to=reply_to))
        return super().send_voice_message(self._token, util.build_jid(to), url, voice_id, file_size, duration, wave_sample, reply_to=reply_to)

    def send_audio_message(self, to: str, url: str, audio_id: str, file_name: str, file_size: int, duration: int, reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_audio_message(util.muc_jid(to), url, audio_id, file_name, file_size, duration, reply_to=reply_to))
        return super().send_audio_message(self._token, util.build_jid(to), url, audio_id, file_name, file_size, duration, reply_to=reply_to)

    def send_gif_message(self, to: str, url: str, gif_id: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_gif_message(util.muc_jid(to), url, gif_id, file_name, file_size, width, height, thumbnail, reply_to=reply_to))
        return super().send_gif_message(self._token, util.build_jid(to), url, gif_id, file_name, file_size, width, height, thumbnail, reply_to=reply_to)

    def forward_message(self, to: str, original_from: str, original_id: str, reply_to: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_forward_message(util.muc_jid(to), original_from, original_id, reply_to=reply_to))
        return super().forward_message(self._token, util.build_jid(to), original_from, original_id, reply_to=reply_to)

    def send_read_receipt(self, to: str, msg_id: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().send_read_receipt(self._token, util.build_jid(to), msg_id)

    # --- Canales ---

    def get_my_channels(self) -> list[str]:
        """
        Obtiene de forma síncrona la lista de JIDs de los canales del usuario.
        """
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.get_my_channels_iq()
        res = self.send_iq_and_wait(stanza_str)
        return [c.strip() for c in parser.decode_attr_list(res, "channels") if c.strip()]

    def get_channel_info(self, channel_link: str) -> dict:
        """
        Obtiene de forma síncrona la información de un canal.
        """
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.get_channel_info_iq(channel_link)
        res = self.send_iq_and_wait(stanza_str)
        res["info"] = self._channel_info_from_iq(res)
        return res

    def get_channel_publications(self, channel_jid: str, last_id: str = "", limit: int = 25) -> dict:
        """
        Obtiene de forma síncrona las publicaciones de un canal.
        """
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.get_channel_publications_iq(channel_jid, last_id, limit)
        res = self.send_iq_and_wait(stanza_str)
        res["publications"] = self._publications_from_iq(res)
        return res

    def publish_to_channel(self, channel_jid: str, publ_data: dict | str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.publish_to_channel_iq(channel_jid, publ_data)
        return self.send_stanza(stanza_str)

    def subscribe_channel(self, channel_jid: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.subscribe_channel_iq(channel_jid)
        return self.send_stanza(stanza_str)

    def leave_channel(self, channel_jid: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.channels.leave_channel_iq(channel_jid)
        return self.send_stanza(stanza_str)

    # --- Privacidad y Otros ---

    def get_last_seen(self, phone: str) -> dict:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.last.get_last_seen(util.build_jid(phone))
        res = self.send_iq_and_wait(stanza_str)
        raw = res.get("query_attr", {}).get("last", "-1")
        try:
            res["last"] = int(raw)
        except (TypeError, ValueError):
            res["last"] = -1
        res["available"] = res["last"] >= 0
        return res

    def block_user(self, phone: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_stanza(stanza.block.block_user(util.build_jid(phone)))

    def unblock_user(self, phone: str) -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_stanza(stanza.block.unblock_user(util.build_jid(phone)))

    def get_block_list(self) -> list[str]:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.block.get_block_list()
        res = self.send_iq_and_wait(stanza_str)
        return [j.split("@")[0] for j in parser.decode_attr_list(res, "blist")]

    def get_block_list_paginated(self, limit: int = 20, offset: int = 0) -> list[str]:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.block.get_block_list_paginated(limit, offset)
        res = self.send_iq_and_wait(stanza_str)
        return [j.split("@")[0] for j in parser.decode_attr_list(res, "blist")]

    def get_profile_privacy(self) -> dict:
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.privacy.get_profile_privacy()
        res = self.send_iq_and_wait(stanza_str)
        attrs = res.get("query_attr", {})
        return {k: attrs[k] for k in ("profile_photo", "last", "info") if k in attrs}

    def set_profile_privacy(self, profile_photo: str = "everyone", last: str = "everyone", info: str = "everyone") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_stanza(stanza.privacy.set_profile_privacy(profile_photo, last, info))

    # --- Roster (Contactos) ---

    def get_roster(self, limit: int = 50, offset: int = 0) -> list[dict]:
        """Obtiene la lista de contactos del usuario."""
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.roster.get_roster_paginated(limit, offset)
        res = self.send_iq_and_wait(stanza_str)
        contacts = []
        for item in res.get("items", []):
            attrs = item.get("attrs", {})
            phone = attrs.get("phone", "") or item.get("text", "").split("@")[0]
            if not phone:
                continue
            alias = util.b64_decode_app(attrs.get("alias", "")) if attrs.get("alias") else ""
            contacts.append({"jid": util.build_jid(phone), "phone": phone, "name": alias})
        return contacts

    def add_contact(self, phone: str, name: str = "") -> str:
        """Añade un contacto al roster."""
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.roster.update_roster([(phone, name)])
        return self.send_stanza(stanza_str)

    def delete_contact(self, phone: str) -> str:
        """Elimina un contacto del roster."""
        if not self._token: raise AuthenticationError("No autenticado")
        jid = util.build_jid(phone)
        stanza_str = stanza.roster.delete_roster_entry(jid)
        return self.send_stanza(stanza_str)

    def get_todus_id(self, phone: str) -> str:
        """Obtiene el ToDus ID (@username) de un usuario."""
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.roster.get_todus_id(phone)
        res = self.send_iq_and_wait(stanza_str)
        return res.get("query_attr", {}).get("todus_id", "")

    def edit_todus_id(self, new_id: str) -> str:
        """Cambia el ToDus ID (@username) del usuario."""
        if not self._token: raise AuthenticationError("No autenticado")
        stanza_str = stanza.roster.edit_todus_id(new_id)
        return self.send_stanza(stanza_str)

    def set_todus_id(self, new_id: str, msg_id: str = "") -> str:
        """Cambia el identificador único (@username) de la cuenta."""
        if not self._token: raise AuthenticationError("No autenticado")
        return super().set_todus_id(self._token, new_id, msg_id=msg_id)

    def get_users_info(self, phones: list[str]) -> list[dict]:
        """Obtiene información de múltiples usuarios."""
        if not self._token: raise AuthenticationError("No autenticado")
        jids = [util.build_jid(p) for p in phones]
        stanza_str = stanza.roster.get_users_info(jids)
        res = self.send_iq_and_wait(stanza_str)
        res["users"] = [dict(item.get("attrs", {}), jid=item.get("text", ""))
                        for item in res.get("items", []) if item.get("tag") == "user"]
        return res

    # --- Archivos ---

    def upload_file(self, data: bytes, file_type: FileType = FileType.FILE, progress_callback: Callable[[int, int], None] = None, file_name: str = "") -> str:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().upload_file(self._token, data, file_type, progress_callback, file_name=file_name)

    def download_file(self, url: str, path: str) -> int:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().download_file(self._token, url, path)

    def download_file_to_folder(self, url: str, folder: str, filename: str = "") -> tuple[int, str]:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().download_file_to_folder(self._token, url, folder, filename)

    # --- Perfil ---

    def update_profile(self, alias: str = "", bio: str = "", picture_url: str = "", thumbnail_url: str = "") -> bool:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().update_profile(self._token, alias, bio, picture_url, thumbnail_url)

    def upload_avatar(self, image_data: bytes, thumbnail_data: bytes = None) -> tuple[str, str]:
        if not self._token: raise AuthenticationError("No autenticado")
        return super().upload_avatar(self._token, image_data, thumbnail_data)

    def upload_avatar_from_file(self, filepath: str, thumbnail_path: str = None) -> tuple[str, str]:
        with open(filepath, "rb") as f:
            image_data = f.read()
        thumbnail_data = None
        if thumbnail_path:
            with open(thumbnail_path, "rb") as f:
                thumbnail_data = f.read()
        return self.upload_avatar(image_data, thumbnail_data)

    # --- Mensajería avanzada (extensiones oficiales) ---

    def _chat_jid(self, to: str) -> str:
        if self._is_group_target(to):
            return util.muc_jid(to)
        return util.build_jid(to)

    def send_reaction(self, to: str, target_msg_id: str, emoji: str) -> str:
        """Reacciona a un mensaje con un emoji (``emoji=''`` elimina la reacción)."""
        if not self._token: raise AuthenticationError("No autenticado")
        return super().send_reaction(self._token, self._chat_jid(to), target_msg_id, emoji)

    def send_mention_message(self, to: str, body: str, mentions: list[dict], reply_to="") -> str:
        """Envía texto con menciones: ``mentions=[{"user": tel, "offset": 0, "length": 5}]``."""
        if not self._token: raise AuthenticationError("No autenticado")
        return super().send_mention_message(self._token, self._chat_jid(to), body, mentions, reply_to=reply_to)

    def send_link_message(self, to: str, body: str, url: str, title: str = "", description: str = "",
                          img: str = "", site_name: str = "", reply_to="", auto_preview: bool = False) -> str:
        """Envía un enlace con previsualización. Con ``auto_preview`` usa ``get_link_preview``."""
        if not self._token: raise AuthenticationError("No autenticado")
        if auto_preview and not title:
            prev = self.get_link_preview(url) or {}
            title = prev.get("title", "")
            description = description or prev.get("description", "")
            img = img or prev.get("img", "")
            site_name = site_name or prev.get("site_name", "")
        return super().send_link_message(self._token, self._chat_jid(to), body, url, title=title,
                                         description=description, img=img, site_name=site_name,
                                         reply_to=reply_to)

    def send_button_message(self, to: str, text: str, buttons: list[dict], reply_to="") -> str:
        """Envía mensaje con botones interactivos."""
        if not self._token: raise AuthenticationError("No autenticado")
        return super().send_button_message(self._token, self._chat_jid(to), text, buttons, reply_to=reply_to)

    def send_contact_message(self, to: str, contact_id: str, contact_name: str, contact_phone: str, reply_to="") -> str:
        """Comparte un contacto."""
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_contact_message(util.muc_jid(to), contact_id, contact_name, contact_phone, reply_to=reply_to))
        return super().send_contact_message(self._token, util.build_jid(to), contact_id, contact_name,
                                            contact_phone, reply_to=reply_to)

    def send_event_message(self, to: str, title: str, start: int, end: int, all_day: bool = False,
                           ics_data: str = "", event_id: str = "", reply_to="") -> str:
        """Envía un evento de calendario."""
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_event_message(util.muc_jid(to), event_id, title, start, end, all_day, ics_data, reply_to=reply_to))
        return super().send_event_message(self._token, util.build_jid(to), title, start, end, all_day,
                                          ics_data, event_id=event_id, reply_to=reply_to)

    def delete_own_message(self, to: str, message_id: str) -> str:
        """Borra un mensaje propio para mí (``deletedowner``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        if self._is_group_target(to):
            return self.groups.send_raw(to, stanza.group_deleted_owner_message(util.muc_jid(to), message_id))
        return super().send_deleted_owner_message(self._token, util.build_jid(to), message_id)

    def send_typing(self, to: str, typing: bool = True) -> None:
        """Indicador de escritura como ``XMPPDataSource.sendTyping`` (csc/csp)."""
        if not self._token: raise AuthenticationError("No autenticado")
        super().send_chat_state(self._token, self._chat_jid(to), "composing" if typing else "paused")

    def mark_as_delivered(self, to: str, msg_ids: str | list[str]) -> str:
        """Envía el marcador de entregado (``rd``) para uno o varios mensajes."""
        if not self._token: raise AuthenticationError("No autenticado")
        ids = [msg_ids] if isinstance(msg_ids, str) else list(msg_ids)
        return super().send_markers(self._token, self._chat_jid(to), [("received", i) for i in ids])

    def mark_as_read(self, to: str, msg_ids: str | list[str]) -> str:
        """Envía el marcador de leído (``dd``) para uno o varios mensajes."""
        if not self._token: raise AuthenticationError("No autenticado")
        ids = [msg_ids] if isinstance(msg_ids, str) else list(msg_ids)
        return super().send_markers(self._token, self._chat_jid(to), [("displayed", i) for i in ids])

    def fetch_offline_messages(self, timeout: float = 8.0, confirm: bool = True) -> list[dict]:
        """Descarga (y confirma) los mensajes que llegaron estando desconectado."""
        if not self._token: raise AuthenticationError("No autenticado")
        return super().fetch_offline_messages(self._token, timeout=timeout, confirm=confirm)

    # --- Presencia ---

    def set_online(self, status: str = "") -> str:
        """Presencia 'en línea' (``show=chat``) como la app oficial."""
        return self.send_stanza(stanza.presence_online(status))

    def set_away(self, status: str = "") -> str:
        """Presencia 'ausente' (``show=xa``) como la app oficial."""
        return self.send_stanza(stanza.presence_away(status))

    def set_unavailable(self) -> str:
        """Presencia 'no disponible'."""
        return self.send_stanza(stanza.presence_unavailable())

    # --- Push / versión ---

    def register_push_token(self, firebase_token: str) -> dict:
        """Registra el token de Firebase para notificaciones (``todus:fb:push``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.push.register_push(firebase_token))

    def get_update_info(self) -> dict:
        """Información de la última versión de la app (``todus:version:getupdateinfo``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.version.get_update_info())
        a = res.get("query_attr", {})
        return {
            "package_name": a.get("pn", ""),
            "version_code": a.get("vc", ""),
            "version_name": a.get("vn", ""),
            "min_required_version_code": a.get("min_required_vc", ""),
            "download_url": a.get("download_url", ""),
            "published_at": a.get("published_at", ""),
            "raw": res.get("raw", ""),
        }

    # --- Roster avanzado ---

    def get_full_roster(self, page_size: int = 100) -> list[dict]:
        """Descarga todo el roster paginando (``todus:roster:list:2``)."""
        result, offset = [], 0
        while True:
            page = self.get_roster(limit=page_size, offset=offset)
            result.extend(page)
            if len(page) < page_size:
                return result
            offset += page_size

    def sync_contacts(self, contacts: dict[str, str] | list[tuple[str, str]]) -> dict:
        """Añade/actualiza varios contactos a la vez (``todus:roster:update``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.roster.update_roster(contacts))
        res["status"] = res.get("query_attr", {}).get("status", "")
        return res

    def delete_contacts(self, phones: list[str]) -> str:
        """Elimina varios contactos del roster."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_stanza(stanza.roster.delete_roster_entries(phones))

    def get_roster_hash(self) -> str:
        """Hash del roster en el servidor (para detectar cambios)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.roster.get_roster_hash())
        return res.get("query_attr", {}).get("hash", "")

    def get_roster_version(self, phone: str = "") -> int:
        """Versión del roster de un usuario (por defecto el propio)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.roster.get_roster_version(user=phone or self.phone_number))
        try:
            return int(res.get("query_attr", {}).get("roster_version", "0") or 0)
        except ValueError:
            return 0

    def set_roster_version(self, version: int) -> str:
        """Actualiza la versión del roster propio."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_stanza(stanza.roster.update_roster_version(version))

    # --- Canales: administración completa ---

    @staticmethod
    def _channel_info_from_iq(res: dict) -> dict:
        info = dict(res.get("query_attr", {}))
        for item in res.get("items", []):
            for k, v in item.get("attrs", {}).items():
                info.setdefault(k, v)
        if "rights" in info and isinstance(info["rights"], str):
            info["rights"] = [r for r in info["rights"].split(",") if r]
        if info.get("ch_id") and "@" not in info["ch_id"]:
            info["jid"] = info["ch_id"] + "@ch"
        return info

    @staticmethod
    def _publications_from_iq(res: dict) -> list[dict]:
        import json as _json
        pubs = []
        for item in res.get("items", []):
            attrs = dict(item.get("attrs", {}))
            publ = attrs.get("publ", "")
            if publ:
                decoded = util.b64_decode_app(publ)
                try:
                    attrs["data"] = _json.loads(decoded)
                except ValueError:
                    attrs["data"] = decoded
            pubs.append(attrs)
        return pubs

    def get_my_channels_paginated(self, limit: int = 50, offset: int = 0) -> list[str]:
        """Canales del usuario paginados (``todus:ch:my_channels:2``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.channels.get_my_channels_iq(limit=limit, offset=offset))
        return parser.decode_attr_list(res, "channels")

    def get_channel_info_by_id(self, channel_jid: str) -> dict:
        """Información de un canal por id (``todus:ch:info:id``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.channels.get_channel_info_by_id_iq(channel_jid))
        res["info"] = self._channel_info_from_iq(res)
        return res

    def get_channel_publication(self, channel_jid: str, pub_id: str) -> dict:
        """Obtiene una publicación concreta (``todus:ch:getpub:id``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.channels.get_publication_by_id_iq(channel_jid, pub_id))
        res["publications"] = self._publications_from_iq(res)
        return res

    def get_channel_subscribers(self, channel_jid: str, limit: int = 50, offset: int = 0) -> list[dict]:
        """Suscriptores de un canal con su rol (``todus:ch:getsubscribers:2``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.channels.get_channel_subscribers_iq(channel_jid, limit, offset))
        return [dict(i.get("attrs", {}), text=i.get("text", "")) for i in res.get("items", [])]

    def get_channel_admins(self, channel_jid: str) -> list[dict]:
        """Administradores de un canal (``todus:ch:getadmins``)."""
        if not self._token: raise AuthenticationError("No autenticado")
        res = self.send_iq_and_wait(stanza.channel_admin.get_channel_admins_iq(channel_jid))
        admins = []
        for item in res.get("items", []):
            a = dict(item.get("attrs", {}))
            if isinstance(a.get("rights"), str):
                a["rights"] = [r for r in a["rights"].split(",") if r]
            admins.append(a)
        return admins

    def promote_channel_admin(self, channel_jid: str, user: str, rights=()) -> dict:
        """Promueve a un suscriptor a administrador."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channel_admin.add_channel_admin_iq(channel_jid, user, rights=rights))

    def demote_channel_admin(self, channel_jid: str, user: str) -> dict:
        """Quita el rol de administrador."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channel_admin.remove_channel_admin_iq(channel_jid, user))

    def set_channel_admin_rights(self, channel_jid: str, user: str, rights) -> dict:
        """Cambia los permisos de un administrador."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channel_admin.edit_admin_rights_iq(channel_jid, user, rights))

    def edit_channel_info(self, channel_jid: str, name: str = "", link: str = "", public: int | str = 1,
                          profile_photo: str = "", profile_photo_thumb: str = "", desc: str = "") -> dict:
        """Edita nombre, enlace, visibilidad, foto y descripción del canal."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channels.edit_channel_info_iq(
            channel_jid, name=name, link=link, public=public, profile_photo=profile_photo,
            profile_photo_thumb=profile_photo_thumb, desc=desc))

    def edit_channel_publication(self, channel_jid: str, pub_id: str, publ_data: dict | str) -> dict:
        """Edita una publicación del canal."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channel_admin.edit_channel_publication_iq(channel_jid, pub_id, publ_data))

    def delete_channel_publications(self, channel_jid: str, pub_ids: str | list[str]) -> dict:
        """Elimina una o varias publicaciones del canal."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channel_admin.delete_channel_publication_iq(channel_jid, pub_ids))

    def add_channel_subscribers(self, channel_jid: str, phones: list[str]) -> dict:
        """Añade suscriptores al canal."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channels.add_subscribers_iq(channel_jid, phones))

    def remove_channel_subscriber(self, channel_jid: str, phone: str) -> dict:
        """Expulsa a un suscriptor del canal."""
        if not self._token: raise AuthenticationError("No autenticado")
        return self.send_iq_and_wait(stanza.channels.remove_subscriber_iq(channel_jid, phone))

    def publish_text_to_channel(self, channel_jid: str, text: str) -> dict:
        """Publica un texto en un canal con el formato JSON oficial."""
        if not self._token: raise AuthenticationError("No autenticado")
        publ = stanza.channels.build_publication(text=text, sender=self.phone_number, channel=channel_jid)
        res = self.send_iq_and_wait(stanza.channels.publish_to_channel_iq(channel_jid, publ))
        res["pub_id"] = res.get("query_attr", {}).get("pub_id", "")
        return res

    def create_channel(self, name: str, link: str, public: int = 1, desc: str = "", picture: str = "",
                       subs: list[str] = None) -> str:
        """Crea un canal y devuelve su ``ch_id`` (o el id de la petición si no hay respuesta)."""
        if not self._token: raise AuthenticationError("No autenticado")
        xml = stanza.channels.create_channel_iq(name=name, link=link, public=public, desc=desc,
                                                 picture=picture, subs=subs)
        res = self.send_iq_and_wait(xml)
        return res.get("query_attr", {}).get("ch_id", "") or res.get("id", "")

    # --- Recepción ---

    def listen_messages(self, callback: Callable[[dict], None], fetch_offline: bool = True,
                        send_receipts: bool = True) -> None:
        if not self._token: raise AuthenticationError("No autenticado")

        def _callback_wrapper(msg: dict):
            if msg.get("type") == "gc":
                msg = self.groups.process_group_message(msg)
            callback(msg)

        while True:
            try:
                super().listen_messages(self._token, _callback_wrapper, fetch_offline=fetch_offline,
                                        send_receipts=send_receipts)
            except TokenExpiredError:
                logger.info("Token expirado, reintentando login...")
                try:
                    self.login()
                except Exception:
                    time.sleep(30)
            except (ConnectionLostError, OSError, socket.error):
                logger.warning("Conexión perdida, reintentando en 15s...")
                time.sleep(15)
            except Exception as e:
                logger.error(f"Error inesperado en listen_messages: {e}")
                time.sleep(5)
