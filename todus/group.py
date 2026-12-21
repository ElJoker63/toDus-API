"""Soporte para grupos MUC Light de ToDus."""

from __future__ import annotations

import logging
import re
import hashlib
import time
import socket
from typing import Callable, Optional, List, Dict, TYPE_CHECKING, Any

from . import util, constants, stanza, parser
from .errors import AuthenticationError, ConnectionLostError, GroupError, TokenExpiredError
from .types import FileType

if TYPE_CHECKING:
    from .client import ToDusClient2

logger = logging.getLogger("todus.groups")


class GroupRole:
    """Afiliaciones en grupo MUC Light (``GroupAffiliation`` de la app oficial)."""
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    NONE = "none"
    # Alias de compatibilidad con versiones anteriores de la librería
    PARTICIPANT = MEMBER
    MODERATOR = ADMIN


class GroupEvent:
    """Eventos de grupo."""
    MEMBER_JOINED = "joined"
    MEMBER_LEFT = "left"
    MEMBER_KICKED = "kicked"
    MEMBER_BANNED = "banned"
    SUBJECT_CHANGED = "subject_changed"
    ROOM_CREATED = "created"
    ROOM_DESTROYED = "destroyed"


class GroupClient:
    """Cliente para manejo de grupos MUC Light de ToDus."""
    
    def __init__(self, parent_client: ToDusClient2):
        self.client = parent_client
        self._joined_groups: set[str] = set()
        self._group_callbacks: Dict[str, List[Callable]] = {}
        
    def _get_group_jid(self, group_id: str) -> str:
        """Construye JID del grupo (acepta id o JID completo)."""
        return util.muc_jid(group_id)

    @staticmethod
    def _group_id(group: str) -> str:
        return group.split("@", 1)[0] if group else ""

    def _require_token(self) -> None:
        if not self.client.token:
            raise AuthenticationError("No autenticado")

    def send_raw(self, group_id: str, xml: str) -> str:
        """Envía una stanza ya construida al servidor y devuelve su id."""
        self._require_token()
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(xml.encode())
        match = re.search(r" i='([^']+)'", xml)
        return match.group(1) if match else ""
    
    def _generate_msg_id(self) -> str:
        """Genera ID de mensaje en formato hex MD5 de 32 chars."""
        return hashlib.md5(util.generate_token(16).encode()).hexdigest()
    
    def _extract_group_info(self, stanza_dict: dict) -> tuple[str, str]:
        """Extrae group_id y sender_phone de una stanza de grupo."""
        from_jid = stanza_dict.get("from", "")
        if "@muclight.im.todus.cu" not in from_jid:
            return "", ""
        
        # group_id@muclight.im.todus.cu/sender@im.todus.cu
        parts = from_jid.split("/", 1)
        group_id = ""
        if parts:
            group_part = parts[0]
            if "@" in group_part:
                group_id = group_part.split("@")[0]
        
        sender = ""
        if len(parts) > 1:
            sender_jid = parts[1]
            if "@" in sender_jid:
                sender = sender_jid.split("@")[0]
        
        return group_id, sender
    
    # --- Acciones de grupo ---
    
    def join(self, group_id: str, nickname: str = "") -> bool:
        """Unirse a un grupo MUC Light."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        nick = nickname or self.client.phone_number
        
        presence = stanza.muc_presence(group_jid, nick)
        
        try:
            with self.client._xmpp_session(self.client.token) as sock:
                sock.send(presence.encode())
                self._joined_groups.add(group_id)
                logger.info(f"Unido al grupo: {group_id}")
                return True
        except Exception as e:
            logger.error(f"Error uniéndose al grupo {group_id}: {e}")
            raise GroupError(f"No se pudo unir al grupo: {e}")
    
    def leave(self, group_id: str, msg_id: str = "") -> bool:
        """Salir formalmente de un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
            
        if group_id not in self._joined_groups:
            # Intentamos enviar el leave de todas formas por si es un grupo del que 
            # no nos hemos unido en esta sesion pero queremos salir de verdad.
            pass
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        leave_iq = stanza.group_leave_iq(group_jid, msg_id=mid)
        
        try:
            with self.client._xmpp_session(self.client.token) as sock:
                sock.send(leave_iq.encode())
                self._joined_groups.discard(group_id)
                logger.info(f"Salido del grupo: {group_id}")
                return True
        except Exception as e:
            logger.error(f"Error saliendo del grupo {group_id}: {e}")
            return False
    
    def send_message(self, group_id: str, body: str, msg_id: str = "") -> str:
        """Enviar mensaje de texto a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        pieces = stanza.group_chunked_messages(group_jid, body, msg_id=mid)

        with self.client._xmpp_session(self.client.token) as sock:
            for msg in pieces:
                sock.send(msg.encode())
        
        return mid
    
    def send_file(self, group_id: str, url: str, file_name: str, 
                  file_size: int, caption: str = "", msg_id: str = "") -> str:
        """Enviar archivo a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_file_message(group_jid, url, file_name, file_size, caption, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid
    
    def send_image(self, group_id: str, url: str, file_name: str,
                   file_size: int, width: int, height: int,
                   thumbnail: str = "", caption: str = "", msg_id: str = "") -> str:
        """Enviar imagen a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_image_message(group_jid, url, file_name, file_size,
                                          width, height, thumbnail, caption, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid
    
    def send_video(self, group_id: str, url: str, video_id: str,
                   file_name: str, file_size: int, duration: int,
                   width: int, height: int, thumbnail: str,
                   caption: str = "", msg_id: str = "") -> str:
        """Enviar video a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_video_message(group_jid, url, video_id, file_name,
                                          file_size, duration, width, height,
                                          thumbnail, caption, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid
    
    def send_sticker(self, group_id: str, sticker_id: str,
                     sticker_name: str, sticker_pack: str,
                     sticker_hash: str, msg_id: str = "") -> str:
        """Enviar sticker a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_sticker_message(group_jid, sticker_id, sticker_name,
                                            sticker_pack, sticker_hash, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid
    
    def send_contact(self, group_id: str, contact_id: str,
                     contact_name: str, contact_phone: str,
                     msg_id: str = "") -> str:
        """Enviar contacto a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_contact_message(group_jid, contact_id, contact_name,
                                            contact_phone, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def send_location(self, group_id: str, lat: float, lon: float,
                      zoom: float = 11.0, text: str = "", msg_id: str = "") -> str:
        """Enviar ubicación a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_location_message(group_jid, lat, lon, zoom, text, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def send_event(self, group_id: str, title: str, start: int, end: int,
                   all_day: bool, ics_data: str, event_id: str = "") -> str:
        """Enviar evento a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = self._generate_msg_id()
        
        msg = stanza.group_event_message(group_jid, event_id, title, start, end, all_day, ics_data, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def send_voice(self, group_id: str, url: str, voice_id: str,
                   file_size: int, duration: int, wave_sample: str = "",
                   msg_id: str = "") -> str:
        """Enviar nota de voz a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_voice_message(group_jid, url, voice_id, file_size, duration, wave_sample, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def send_audio(self, group_id: str, url: str, audio_id: str,
                   file_name: str, file_size: int, duration: int,
                   msg_id: str = "") -> str:
        """Enviar audio a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_audio_message(group_jid, url, audio_id, file_name, file_size, duration, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def send_gif(self, group_id: str, url: str, gif_id: str,
                 file_name: str, file_size: int, width: int = 0,
                 height: int = 0, thumbnail: str = "",
                 msg_id: str = "") -> str:
        """Enviar GIF a un grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_gif_message(group_jid, url, gif_id, file_name, file_size, width, height, thumbnail, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def forward_message(self, group_id: str, original_from: str,
                        original_id: str, msg_id: str = "") -> str:
        """Reenviar un mensaje en grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_forward_message(group_jid, original_from, original_id, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def set_name(self, group_id: str, name: str, msg_id: str = "") -> str:
        """Actualizar el nombre del grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_change_config_iq(group_jid, name=name, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def set_subject(self, group_id: str, subject: str, msg_id: str = "") -> str:
        """Actualizar el asunto o descripción del grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        msg = stanza.group_change_config_iq(group_jid, subject=subject, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid

    def set_avatar(self, group_id: str, avatar_url: str, thumbnail_url: str = "", msg_id: str = "") -> str:
        """Actualizar el avatar del grupo.
        
        Típicamente requiere subir la imagen a los servidores de ToDus primero (como 'profile' o 'picture')
        y obtener las URLs de la imagen y la miniatura.
        """
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        
        # La app oficial cambia la foto con ChangeGroupConfigsIQ (x10) y claves personalizadas
        configs = {"picture": avatar_url}
        if thumbnail_url:
            configs["picture_thumbnail_url"] = thumbnail_url
        msg1 = stanza.group_change_config_iq(group_jid, custom_configs=configs, msg_id=mid)

        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg1.encode())

        return mid
    
    def get_invite_link(self, group_id: str, msg_id: str = "") -> str:
        """Solicitar el enlace de invitación del grupo.
        Retorna el msg_id de la petición. El resultado llegará por listen_messages()."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
            
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        iq_msg = stanza.group_get_link_iq(group_jid, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
            
        return mid

    def revoke_invite_link(self, group_id: str, msg_id: str = "") -> str:
        """Revocar el enlace actual y generar uno nuevo.
        Retorna el msg_id de la petición."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
            
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        iq_msg = stanza.group_set_link_iq(group_jid, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
            
        return mid

    def get_members(self, group_id: str, msg_id: str = "") -> str:
        """Solicitar la lista de miembros del grupo.
        Retorna el msg_id de la petición. El resultado llegará por listen_messages()."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
            
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        iq_msg = stanza.group_get_members_iq(group_jid, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
            
        return mid

    def set_member_role(self, group_id: str, user_phone: str, role: str, msg_id: str = "") -> str:
        """Modificar el rol de un miembro o añadirlo (ej. participant, moderator, owner)."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
            
        group_jid = self._get_group_jid(group_id)
        mid = msg_id or self._generate_msg_id()
        affiliations = {user_phone: role}
        iq_msg = stanza.group_set_members_iq(group_jid, affiliations, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
            
        return mid

    def kick_member(self, group_id: str, user_phone: str, msg_id: str = "") -> str:
        """Expulsar a un miembro del grupo (asignar rol 'none')."""
        return self.set_member_role(group_id, user_phone, "none", msg_id=msg_id)

    def get_group_info_by_id(self, group_id: str) -> dict:
        """Obtiene información de un grupo por su ID de forma síncrona."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        stanza_str = stanza.group_info_by_id_iq(group_id)
        res = self.client.send_iq_and_wait(stanza_str)
        res["info"] = parser.decode_group_info(res)
        return res

    def get_group_info_by_link(self, invite_link: str) -> dict:
        """Obtiene información de un grupo por su enlace de invitación de forma síncrona."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        stanza_str = stanza.group_info_by_link_iq(invite_link)
        res = self.client.send_iq_and_wait(stanza_str)
        res["info"] = parser.decode_group_info(res)
        return res

    def get_group_list_paginated(self, limit: int = 20, offset: int = 0) -> list[str]:
        """Obtiene la lista paginada de grupos del usuario de forma síncrona."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        stanza_str = stanza.group_list_paginated_iq(limit, offset)
        res = self.client.send_iq_and_wait(stanza_str)
        return [g["id"] for g in self._mucs_from_iq(res)]

    @staticmethod
    def _mucs_from_iq(res: dict) -> list[dict]:
        groups = []
        for item in res.get("items", []):
            if item.get("tag") != "muc":
                continue
            jid = item.get("text", "")
            groups.append({"id": jid.split("@")[0], "jid": jid, "version": item.get("attrs", {}).get("v", "")})
        return groups

    def get_group_list_detailed(self, limit: int = 20, offset: int = 0) -> list[dict]:
        """Lista paginada de grupos con JID y versión (``todus:muclight:my_mucs:2``)."""
        self._require_token()
        res = self.client.send_iq_and_wait(stanza.group_list_paginated_iq(limit, offset))
        return self._mucs_from_iq(res)

    def get_all_groups(self, page_size: int = 50) -> list[dict]:
        """Recorre todas las páginas de grupos del usuario."""
        result, offset = [], 0
        while True:
            page = self.get_group_list_detailed(limit=page_size, offset=offset)
            result.extend(page)
            if len(page) < page_size:
                return result
            offset += page_size

    # --- Acciones oficiales adicionales ---

    def create(self, name: str, members: list[str] | None = None, subject: str = "",
               picture_url: str = "", picture_thumbnail_url: str = "", group_id: str = "") -> dict:
        """Crea un grupo (``x16``). Devuelve la respuesta IQ con la clave ``group_jid``."""
        self._require_token()
        configs = {}
        if picture_url:
            configs["picture"] = picture_url
        if picture_thumbnail_url:
            configs["picture_thumbnail_url"] = picture_thumbnail_url
        xml = stanza.group_create_iq(name, members=members, subject=subject, custom_configs=configs,
                                     group_id=group_id)
        gjid = re.search(r"o='([^']+)'", xml).group(1)
        res = self.client.send_iq_and_wait(xml)
        res["group_jid"] = res.get("from") or gjid
        res["group_id"] = self._group_id(res["group_jid"])
        if res.get("type") == "result":
            self._joined_groups.add(res["group_id"])
        return res

    def join_by_link(self, link: str) -> dict:
        """Se une a un grupo usando su enlace de invitación (``td:g:join``)."""
        self._require_token()
        res = self.client.send_iq_and_wait(stanza.group_join_by_link_iq(link))
        if res.get("type") == "result" and res.get("from"):
            self._joined_groups.add(self._group_id(res["from"]))
        return res

    def add_members(self, group_id: str, members: list[str]) -> dict:
        """Añade miembros al grupo (``td:g:add_occupant``). Devuelve ``result``/``error_code``."""
        self._require_token()
        res = self.client.send_iq_and_wait(stanza.group_add_members_iq(self._get_group_jid(group_id), members))
        a = res.get("query_attr", {})
        res["result"] = a.get("result", "")
        res["error_code"] = a.get("error_code", res.get("error_code", ""))
        return res

    def expel_member(self, group_id: str, user_phone: str) -> dict:
        """Expulsa a un miembro (``x11`` con afiliación ``none``) esperando respuesta."""
        self._require_token()
        return self.client.send_iq_and_wait(stanza.group_expel_member_iq(self._get_group_jid(group_id), user_phone))

    def get_members_list(self, group_id: str) -> dict[str, str]:
        """Miembros y afiliaciones de forma síncrona: ``{jid: afiliación}``."""
        self._require_token()
        res = self.client.send_iq_and_wait(stanza.group_get_members_iq(self._get_group_jid(group_id)))
        return {i.get("text", ""): i.get("attrs", {}).get("affiliation", "")
                for i in res.get("items", []) if i.get("tag") == "user"}

    def get_invite_link_sync(self, group_id: str, new: bool = False) -> str:
        """Obtiene (o regenera con ``new=True``) el enlace de invitación de forma síncrona."""
        self._require_token()
        gjid = self._get_group_jid(group_id)
        xml = stanza.group_set_link_iq(gjid) if new else stanza.group_get_link_iq(gjid)
        res = self.client.send_iq_and_wait(xml)
        share_id = res.get("query_attr", {}).get("share-id", "") or res.get("query_text", "")
        if not share_id:
            return self.parse_invite_link_response(res.get("raw", "")) or ""
        return share_id if share_id.startswith("http") else f"https://chat.todus.cu/{share_id}"

    def update_config(self, group_id: str, name: str = "", subject: str = "", **custom_configs) -> dict:
        """Cambia la configuración del grupo (nombre, descripción y claves personalizadas)."""
        self._require_token()
        xml = stanza.group_change_config_iq(self._get_group_jid(group_id), name=name, subject=subject,
                                            custom_configs=custom_configs)
        return self.client.send_iq_and_wait(xml)

    def send_buttons(self, group_id: str, text: str, buttons: list[dict], reply_to="") -> str:
        """Envía un mensaje con botones interactivos al grupo."""
        return self.send_raw(group_id, stanza.group_button_message(self._get_group_jid(group_id), text, buttons,
                                                                   reply_to=reply_to))

    def send_link(self, group_id: str, body: str, url: str, title: str = "", description: str = "",
                  img: str = "", site_name: str = "", reply_to="") -> str:
        """Envía texto con previsualización de enlace al grupo."""
        return self.send_raw(group_id, stanza.group_link_message(self._get_group_jid(group_id), body, url, title,
                                                                 description, img, site_name, reply_to=reply_to))

    def send_reaction(self, group_id: str, target_msg_id: str, emoji: str) -> str:
        """Reacciona a un mensaje del grupo."""
        return self.send_raw(group_id, stanza.reaction_message(self._get_group_jid(group_id), target_msg_id, emoji))

    def send_mention_message(self, group_id: str, body: str, mentions: list[dict]) -> str:
        """Envía texto con menciones al grupo."""
        return self.send_raw(group_id, stanza.mention_message(self._get_group_jid(group_id), body, mentions))

    def promote_admin(self, group_id: str, user_phone: str) -> str:
        """Promueve a un miembro a administrador del grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = self._generate_msg_id()
        iq_msg = stanza.group_promote_admin_iq(group_jid, user_phone, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
        
        return mid

    def demote_admin(self, group_id: str, user_phone: str) -> str:
        """Degradar un administrador a participante del grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = self._generate_msg_id()
        iq_msg = stanza.group_demote_admin_iq(group_jid, user_phone, msg_id=mid)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(iq_msg.encode())
        
        return mid

    def edit_message(self, group_id: str, new_body: str, 
                     original_msg_id: str) -> str:
        """Editar un mensaje en grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        edit_id = self._generate_msg_id()
        
        msg = stanza.group_edit_message(group_jid, new_body, original_msg_id, edit_id)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return edit_id
    
    def delete_message(self, group_id: str, message_id: str, body: str = "", media_xml: str = "") -> str:
        """Eliminar un mensaje en grupo."""
        if not self.client.token:
            raise AuthenticationError("No autenticado")
        
        group_jid = self._get_group_jid(group_id)
        mid = self._generate_msg_id()
        
        msg = stanza.group_delete_message(group_jid, message_id, mid, body=body, media_xml=media_xml)
        
        with self.client._xmpp_session(self.client.token) as sock:
            sock.send(msg.encode())
        
        return mid
    
    # --- Recepción de mensajes de grupo ---
    
    def process_group_message(self, msg: dict) -> dict:
        """Procesa y enriquece un mensaje de grupo."""
        if msg.get("type") != "gc":
            return msg
        
        group_id, sender = self._extract_group_info(msg)
        
        msg["is_group"] = True
        msg["group_id"] = group_id
        msg["sender_phone"] = sender
        
        # Detectar eventos de grupo
        raw = msg.get("raw", "")
        if "<x xmlns='http://jabber.org/protocol/muc#user'>" in raw:
            msg["is_group_event"] = True
            msg["event"] = self._parse_group_event(raw)
        
        # Eventos oficiales MUC Light: cambios de configuración (x10) y afiliaciones (x11)
        if msg.get("group_config"):
            msg["is_group_event"] = True
            msg["event"] = GroupEvent.SUBJECT_CHANGED
        if msg.get("group_affiliations"):
            msg["is_group_event"] = True
            affs = msg["group_affiliations"].get("affiliations", {})
            msg["event"] = GroupEvent.MEMBER_LEFT if affs and all(a == "none" for a in affs.values()) else GroupEvent.MEMBER_JOINED

        # Extraer subject (tema del grupo)
        if "<subject>" in raw:
            subj_match = re.search(r"<subject>(.*?)</subject>", raw)
            if subj_match:
                msg["subject"] = util.unescape_xml(subj_match.group(1))
        
        return msg
    
    def _parse_group_event(self, raw_stanza: str) -> Optional[str]:
        """Parsea eventos de grupo (entrada/salida, etc.)."""
        if "<status code='110'/>" in raw_stanza:
            return GroupEvent.MEMBER_JOINED
        if '<status code="303"/>' in raw_stanza:
            return GroupEvent.MEMBER_LEFT
        if '<status code="307"/>' in raw_stanza:
            return GroupEvent.MEMBER_KICKED
        if '<status code="301"/>' in raw_stanza:
            return GroupEvent.MEMBER_BANNED
        if "<subject" in raw_stanza and "</subject>" in raw_stanza:
            return GroupEvent.SUBJECT_CHANGED
        return None
        
    def parse_invite_link_response(self, raw_stanza: str) -> Optional[str]:
        """
        Extrae el enlace de invitación a partir de la respuesta cruda de un IQ stanza (x14).
        Útil para capturar la respuesta generada por get_invite_link() o revoke_invite_link().
        """
        if "xmlns='x14'" not in raw_stanza:
            return None
        share = re.search(r"share-id=['\"]([^'\"]+)['\"]", raw_stanza)
        if share:
            return f"https://chat.todus.cu/{share.group(1)}"
        # <query xmlns='x14'>https://todus.cu/l/xxx</query> o simplemente extraer el contenido
        link_match = re.search(r"<query xmlns='x14'>([^<]+)</query>", raw_stanza)
        if link_match:
            return util.unescape_xml(link_match.group(1))
        return None

    def parse_members_response(self, raw_stanza: str) -> Optional[Dict[str, str]]:
        """
        Extrae la lista de miembros y roles a partir de la respuesta cruda de un IQ stanza (x11).
        Retorna un diccionario de la forma: {"5350000000": "participant", ...}
        """
        if "xmlns='x11'" not in raw_stanza:
            return None
        
        members = {}
        # Buscar todas las etiquetas <user affiliation='rol'>numero@im.todus.cu</user>
        matches = re.finditer(r"<user affiliation=['\"]([^'\"]+)['\"]>([^<@]+)(?:@[^<]+)?</user>", raw_stanza)
        for match in matches:
            role = match.group(1)
            phone = match.group(2)
            members[phone] = role
            
        return members
    
    def on_group_message(self, group_id: str, callback: Callable):
        """Registra callback para mensajes de un grupo específico."""
        if group_id not in self._group_callbacks:
            self._group_callbacks[group_id] = []
        self._group_callbacks[group_id].append(callback)
    
    def remove_callback(self, group_id: str, callback: Callable = None):
        """Elimina callback(s) de un grupo."""
        if group_id not in self._group_callbacks:
            return
        if callback is None:
            del self._group_callbacks[group_id]
        else:
            self._group_callbacks[group_id] = [
                cb for cb in self._group_callbacks[group_id] if cb != callback
            ]
    
    # --- Utilidades ---
    
    def is_joined(self, group_id: str) -> bool:
        """Verifica si está unido a un grupo."""
        return group_id in self._joined_groups
    
    def get_joined_groups(self) -> List[str]:
        """Lista de grupos a los que está unido."""
        return list(self._joined_groups)
    
    def upload_and_send_image(self, group_id: str, image_data: bytes,
                              filename: str = "image.jpg", caption: str = "") -> str:
        """Sube una imagen y la envía al grupo en un solo paso."""
        url = self.client.upload_file(image_data, FileType.PICTURE, file_name=filename)
        width, height = util.get_image_dimensions(image_data)
        thumbnail = util.generate_blurhash(width, height)
        
        return self.send_image(
            group_id, url, filename, len(image_data),
            width, height, thumbnail, caption
        )
    
    def upload_and_send_file(self, group_id: str, file_data: bytes,
                             filename: str, caption: str = "") -> str:
        """Sube un archivo y lo envía al grupo en un solo paso."""
        url = self.client.upload_file(file_data, FileType.FILE, file_name=filename)
        return self.send_file(group_id, url, filename, len(file_data), caption)