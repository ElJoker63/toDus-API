import logging
import threading
import time
import socket
import hashlib
from typing import Callable
from .. import util, stanza, constants
from ..errors import TokenExpiredError, ConnectionLostError
from ..types import FileType

logger = logging.getLogger("todus")


class ToDusMessageMixin:
    """Mixin que contiene la lógica de mensajería (envío y recepción) de ToDus."""

    # --- Mensajeria Privada ---

    def send_message(self, token: str, to_jid: str, body: str, reply_to: str = "") -> str:
        """Envía mensaje de texto privado. Retorna el msg_id generado."""
        mid = util.generate_token(8)
        # Textos > 8192 caracteres se fragmentan como la app oficial (msg:fragment:n)
        pieces = stanza.chunked_messages(to_jid, body, msg_id=mid, reply_to=reply_to, msg_type="c")
        with self._xmpp_session(token) as sock:
            for msg in pieces:
                sock.send(msg.encode())
        return mid

    def edit_message(self, token: str, to_jid: str, new_body: str, original_msg_id: str, reply_to: str = "") -> str:
        """Edita un mensaje privado."""
        edit_id = util.generate_token(8)
        msg = stanza.edit_message(to_jid, new_body, original_msg_id, edit_id=edit_id, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return edit_id

    def send_file_message(self, token: str, to_jid: str, url: str, file_type: FileType, caption: str = "", file_name: str = "", file_size: int = 0, reply_to: str = "") -> str:
        mid = util.generate_token(8)
        msg = stanza.file_message(to_jid, url, int(file_type), caption, msg_id=mid, reply_to=reply_to, file_name=file_name, file_size=file_size)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_image_message(self, token: str, to_jid: str, url: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", caption: str = "", reply_to: str = "") -> str:
        """Envía mensaje privado con imagen adjunta."""
        mid = util.generate_token(8)
        msg = stanza.image_message(to_jid, url, file_name, file_size, width, height, thumbnail, caption, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_image_message_simple(self, token: str, to_jid: str, url: str, file_name: str, file_size: int, msg_id: str = "", reply_to: str = "") -> str:
        """Envía mensaje privado con imagen SIN metadata."""
        mid = msg_id or util.generate_token(8)
        msg = stanza.image_message_simple(to_jid, url, file_name, file_size, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_button_message(self, token: str, to_jid: str, text: str, buttons: list[dict], reply_to: str = "") -> str:
        """Envía mensaje con botones interactivos."""
        mid = util.generate_token(8)
        mtype = "gc" if "muclight" in to_jid else "c"
        msg = stanza.button_message(to_jid, text, buttons, msg_id=mid, reply_to=reply_to, msg_type=mtype)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_contact_message(self, token: str, to_jid: str, contact_id: str, contact_name: str, contact_phone: str, reply_to: str = "") -> str:
        mid = util.generate_token(8)
        msg = stanza.contact_message(to_jid, contact_id, contact_name, contact_phone, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_sticker_message(self, token: str, to_jid: str, sticker_id: str, sticker_name: str, sticker_pack: str, sticker_hash: str, reply_to: str = "",
                             sticker_url: str = "", sticker_size: int = 0, sticker_json: str = "") -> str:
        mid = util.generate_token(8)
        msg = stanza.sticker_message(to_jid, sticker_id, sticker_name, sticker_pack, sticker_hash, msg_id=mid, reply_to=reply_to,
                                     sticker_url=sticker_url, sticker_size=sticker_size, sticker_json=sticker_json)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_video_message(self, token: str, to_jid: str, url: str, video_id: str, file_name: str, file_size: int, duration: int, width: int, height: int, thumbnail: str, info_text: str = "", reply_to: str = "") -> str:
        mid = hashlib.md5(util.generate_token(16).encode()).hexdigest()
        msg = stanza.video_message(to_jid, url, video_id, file_name, file_size, duration, width, height, thumbnail, msg_id=mid, reply_to=reply_to, info_text=info_text)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_location_message(self, token: str, to_jid: str, lat: float, lon: float, zoom: float = 11.0, text: str = "", reply_to: str = "") -> str:
        """Envía un mensaje con ubicación adjunta."""
        mid = util.generate_token(8)
        msg = stanza.location_message(to_jid, lat, lon, zoom, text, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_event_message(self, token: str, to_jid: str, title: str, start: int, end: int, all_day: bool, ics_data: str, event_id: str = "", reply_to: str = "") -> str:
        """Envía un mensaje con evento/calendario adjunto."""
        mid = util.generate_token(8)
        msg = stanza.event_message(to_jid, event_id, title, start, end, all_day, ics_data, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_voice_message(self, token: str, to_jid: str, url: str, voice_id: str, file_size: int, duration: int, wave_sample: str = "", reply_to: str = "") -> str:
        """Envía un mensaje con nota de voz adjunta."""
        mid = util.generate_token(8)
        msg = stanza.voice_message(to_jid, url, voice_id, file_size, duration, wave_sample, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_audio_message(self, token: str, to_jid: str, url: str, audio_id: str, file_name: str, file_size: int, duration: int, reply_to: str = "") -> str:
        """Envía un mensaje con audio adjunto."""
        mid = util.generate_token(8)
        msg = stanza.audio_message(to_jid, url, audio_id, file_name, file_size, duration, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_gif_message(self, token: str, to_jid: str, url: str, gif_id: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", reply_to: str = "") -> str:
        """Envía un mensaje con GIF adjunto."""
        mid = util.generate_token(8)
        msg = stanza.gif_message(to_jid, url, gif_id, file_name, file_size, width, height, thumbnail, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def forward_message(self, token: str, to_jid: str, original_from: str, original_id: str, reply_to: str = "") -> str:
        """Reenvía un mensaje existente."""
        mid = util.generate_token(8)
        msg = stanza.forward_message(to_jid, original_from, original_id, msg_id=mid, reply_to=reply_to)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return mid

    def send_deleted_owner_message(self, token: str, to_jid: str, message_id: str) -> str:
        """Elimina un mensaje propio (deletedowner)."""
        msg = stanza.deleted_owner_message(to_jid, message_id)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return message_id

    def send_chat_state(self, token: str, to_jid: str, state: str) -> None:
        """Envía estado de escritura (``composing``/``paused``/...)."""
        st = stanza.chat_state(to_jid, state)
        with self._xmpp_session(token) as sock:
            sock.send(st.encode())

    def delete_message(self, token: str, to_jid: str, message_id: str, msg_type: str = "c", body: str = "", media_xml: str = "") -> str:
        """Elimina un mensaje propio."""
        msg = stanza.delete_message(to_jid, message_id, msg_id=message_id, msg_type=msg_type, body=body, media_xml=media_xml)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return message_id

    def send_read_receipt(self, token: str, to_jid: str, msg_id: str, msg_type: str = "") -> str:
        """Envía una confirmación de lectura (read receipt)."""
        rid = util.generate_token(8)
        msg = stanza.read_receipt(to_jid, msg_id, receipt_id=rid, msg_type=msg_type)
        with self._xmpp_session(token) as sock:
            sock.send(msg.encode())
        return rid

    def get_message_archive(self, token: str, since: str = "", before: str = "", limit: int = 50) -> str:
        """Consulta el archivo de mensajes de ToDus (XMPP MAM)."""
        qid = util.generate_token(8)
        mam_stanza = stanza.mam_query(qid, since=since, before=before, limit=limit)
        with self._xmpp_session(token) as sock:
            sock.send(mam_stanza.encode())
        return qid

    def send_raw_message(self, token: str, xml: str) -> str:
        """Envía una stanza ya construida y devuelve su id."""
        with self._xmpp_session(token) as sock:
            sock.send(xml.encode())
        import re as _re
        m = _re.search(r" i='([^']+)'", xml)
        return m.group(1) if m else ""

    def send_reaction(self, token: str, to_jid: str, target_msg_id: str, emoji: str) -> str:
        """Reacciona a un mensaje con un emoji (``emoji=''`` quita la reacción)."""
        return self.send_raw_message(token, stanza.reaction_message(to_jid, target_msg_id, emoji))

    def send_mention_message(self, token: str, to_jid: str, body: str, mentions: list[dict], reply_to="") -> str:
        """Envía texto con menciones ``[{"user", "offset", "length"}]``."""
        return self.send_raw_message(token, stanza.mention_message(to_jid, body, mentions, reply_to=reply_to))

    def send_link_message(self, token: str, to_jid: str, body: str, url: str, title: str = "",
                          description: str = "", img: str = "", site_name: str = "", reply_to="") -> str:
        """Envía texto con previsualización de enlace (``linkInfo``)."""
        mtype = "gc" if "muclight" in to_jid else "c"
        return self.send_raw_message(token, stanza.link_message(
            to_jid, body, url, title=title, description=description, img=img, site_name=site_name,
            reply_to=reply_to, msg_type=mtype))

    def send_markers(self, token: str, to_jid: str, markers: list[tuple[str, str]]) -> str:
        """Envía marcadores (``received``/``read``/``acknowledged``) en un solo mensaje."""
        return self.send_raw_message(token, stanza.markers(to_jid, markers))

    def send_delivery_receipt(self, token: str, to_jid: str, msg_id: str) -> str:
        """Confirma la entrega (marker ``rd``)."""
        return self.send_raw_message(token, stanza.receipt(to_jid, msg_id))

    def send_ack(self, token: str, msg_id: str, own_jid: str = "") -> None:
        """Envía el ACK oficial ``<tdack>`` de un mensaje recibido."""
        with self._xmpp_session(token) as sock:
            sock.send(stanza.ack(msg_id, own_jid or self._own_jid_from_token(token)).encode())

    def fetch_offline_messages(self, token: str, timeout: float = 8.0, confirm: bool = True) -> list[dict]:
        """Descarga los mensajes offline pendientes (``t:offline``) y opcionalmente los confirma.

        Abre una conexión dedicada, recoge los mensajes que el servidor entrega
        hasta que pasa ``timeout`` sin recibir nada, y envía ``t:offline:del``.
        """
        messages: list[dict] = []
        own_jid = self._own_jid_from_token(token)
        with self._xmpp_session(token, reuse=False) as sock:
            sock.send(stanza.offline_query().encode())
            local_parser = type(self._xml_parser)()
            deadline = time.time() + timeout
            while time.time() < deadline:
                data = self._recv_all(sock)
                if data is None:
                    break
                if not data:
                    continue
                finished = False
                for item in local_parser.feed(data):
                    if item.get("offline_end"):
                        finished = True
                    if item.get("raw", "").startswith("<m") and item.get("id"):
                        messages.append(item)
                        sock.send(stanza.ack(item["id"], own_jid).encode())
                        deadline = time.time() + timeout
                if finished:
                    break
            messages = [x for x in messages if not x.get("offline_end") or x.get("body")]
            ids = [m["id"] for m in messages if m.get("offline_ts")]
            if confirm and ids:
                for i in range(0, len(ids), 50):
                    sock.send(stanza.offline_delete(ids[i:i + 50]).encode())
        return messages

    # --- Recepción de mensajes ---

    def listen_messages(self, token: str, callback: Callable[[dict], None], stop_event: threading.Event | None = None,
                        fetch_offline: bool = True, send_receipts: bool = True) -> None:
        """Escucha mensajes entrantes (reconecta automáticamente).

        Args:
            fetch_offline: pide al conectar los mensajes pendientes (``t:offline``) y
                confirma su recepción (``t:offline:del``) como la app oficial.
            send_receipts: envía el marcador de recibido (``rd``) por cada mensaje.
        """
        backoff = 2.0
        while stop_event is None or not stop_event.is_set():
            try:
                with self._xmpp_session(token, reuse=False) as sock:
                    backoff = 2.0 # Reset tras conexión exitosa
                    self._listen_loop(sock, callback, stop_event=stop_event, token=token,
                                      fetch_offline=fetch_offline, send_receipts=send_receipts)
            except TokenExpiredError:
                raise
            except (ConnectionLostError, OSError, socket.error) as e:
                if stop_event and stop_event.is_set():
                    break
                logger.warning(f"Conexión de recepción perdida ({e}). Reintentando en {backoff:.1f}s...")
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 60.0)

    def _own_jid_from_token(self, token: str) -> str:
        """JID desnudo propio (``Owner.getNameWithDomain``) a partir del token."""
        jid = getattr(self, "jid", "") or ""
        if jid:
            return jid
        try:
            phone, _ = self._authstr_from_token(token)
            return util.build_jid(phone) if phone else ""
        except Exception:
            return ""

    @staticmethod
    def _is_content_message(msg: dict) -> bool:
        """True si el mensaje tiene contenido visible (no solo marcadores/estados)."""
        return bool(
            msg.get("body")
            or msg.get("url")
            or msg.get("contact_id")
            or msg.get("sticker_id")
            or msg.get("video_url")
            or msg.get("audio_url")
            or msg.get("voice_url")
            or msg.get("gif_url")
            or msg.get("buttons")
            or msg.get("location_id")
            or msg.get("event_id")
            or msg.get("forward_id")
            or msg.get("reaction")
            or msg.get("call")
            or msg.get("link_info")
            or msg.get("edited")
        )

    @staticmethod
    def _add_chunk(buffer: dict, msg: dict) -> dict | None:
        """Acumula fragmentos; devuelve el mensaje completo cuando llegan todos."""
        key = msg["chunk_msg"]
        entry = buffer.setdefault(key, {"parts": {}, "total": msg["chunk_total"], "first": msg})
        entry["parts"][msg.get("chunk_index", 0)] = msg.get("body", "")
        if msg.get("chunk_index") == 1:
            entry["first"] = msg
        if len(entry["parts"]) < entry["total"]:
            return None
        buffer.pop(key, None)
        combined = dict(entry["first"])
        combined["body"] = "".join(entry["parts"][i] for i in sorted(entry["parts"]))
        combined["id"] = key
        combined["chunk_fragments"] = entry["total"]
        return combined

    def _listen_loop(self, sock, callback: Callable[[dict], None], stop_event: threading.Event | None = None,
                     token: str = "", fetch_offline: bool = True, send_receipts: bool = True) -> None:
        loop_stop = stop_event or threading.Event()
        ping_id = util.generate_token(5)
        ka = threading.Thread(
            target=self._keepalive_worker,
            args=(sock, loop_stop, ping_id),
            daemon=True,
        )
        ka.start()
        self._xml_parser.reset()
        own_jid = self._own_jid_from_token(token) if token else getattr(self, "jid", "")
        offline_ids: list[str] = []
        last_offline_flush = time.time()
        chunk_buffer: dict[str, dict] = {}

        def flush_offline(force: bool = False) -> None:
            nonlocal last_offline_flush
            if offline_ids and (force or len(offline_ids) >= 50 or time.time() - last_offline_flush > 2):
                try:
                    sock.send(stanza.offline_delete(list(offline_ids)).encode())
                except OSError:
                    pass
                offline_ids.clear()
                last_offline_flush = time.time()

        if fetch_offline:
            # Igual que XMPPDataSource.getOfflineMessages(): pide los mensajes pendientes
            try:
                sock.send(stanza.offline_query().encode())
            except OSError as e:
                raise ConnectionLostError(e)
        try:
            while not loop_stop.is_set():
                try:
                    response = self._recv_all(sock)
                except OSError as e:
                    raise ConnectionLostError(e)
                if response is None:
                    raise ConnectionLostError("Servidor cerró conexión")
                if response == "":
                    flush_offline()
                    continue
                stanzas = self._xml_parser.feed(response)
                for msg in stanzas:
                    if msg.get("type") in ("sm_request",):
                        continue
                    # IQ entrantes (p.ej. señalización de llamadas todus:call:status o
                    # todus:ch:updated_info): se responden con 'result' como hace Smack
                    raw_msg = msg.get("raw", "")
                    if raw_msg.startswith("<iq") and msg.get("type") in ("get", "set"):
                        try:
                            to_attr = f" o='{msg['from']}'" if msg.get("from") else ""
                            sock.send(f"<iq i='{msg.get('id', '')}' t='result'{to_attr}/>".encode())
                        except OSError:
                            pass
                        msg["is_iq_request"] = True
                        if msg.get("query_ns") == "todus:call:status":
                            msg["call_status"] = dict(msg.get("query_attr", {}))
                            from ..stanzas.call import decode_call_content
                            msg["call_status"]["decoded"] = decode_call_content(
                                msg["call_status"].get("content", ""))
                        callback(msg)
                        continue
                    # Enriquecer mensajes de grupo automáticamente (#6)
                    if msg.get("type") == "gc" and hasattr(self, "groups"):
                        try:
                            msg = self.groups.process_group_message(msg)
                        except Exception:
                            pass
                    msg_id = msg.get("id", "")
                    skip_ack = False
                    # Reensamblado de mensajes largos fragmentados (msg:fragment:n)
                    if msg.get("chunk_total", 0) > 1 and msg.get("chunk_msg"):
                        if msg_id and msg.get("raw", "").startswith("<m"):
                            try:
                                sock.send(stanza.ack(msg_id, own_jid).encode())
                            except Exception:
                                pass
                            if msg.get("offline_ts"):
                                offline_ids.append(msg_id)
                        combined = self._add_chunk(chunk_buffer, msg)
                        if combined is None:
                            continue
                        msg = combined
                        msg_id = combined["id"]
                        skip_ack = True  # cada fragmento ya fue confirmado
                    is_content = self._is_content_message(msg)

                    if is_content and not msg.get("deleted") and msg_id:
                        msg_from = msg.get("from", "")
                        # Marcador de recibido (rd) como OwnerMarkersManager
                        chat_jid = msg_from.split("/")[0]
                        if send_receipts and chat_jid and not chat_jid.endswith("@ch"):
                            try:
                                sock.send(stanza.receipt(chat_jid, msg_id).encode())
                            except Exception:
                                pass
                    # ACK al servidor (SMStanza): <tdack mi='id' o='propio_jid'/>
                    if not skip_ack and msg_id and msg.get("raw", "").startswith("<m"):
                        try:
                            sock.send(stanza.ack(msg_id, own_jid).encode())
                        except Exception:
                            pass
                        if msg.get("offline_ts"):
                            offline_ids.append(msg_id)

                    if (
                        is_content
                        or msg.get("chat_state")
                        or msg.get("receipt")
                        or msg.get("deleted")
                        or msg.get("deleted_owner")
                        or msg.get("group_config")
                        or msg.get("group_affiliations")
                        or msg.get("status_existence")
                        or msg.get("pub_edited")
                        or msg.get("pubs_deleted")
                        or msg.get("refresh_todus_id")
                        or msg.get("stream_video")
                        or msg.get("channel_publication")
                        or msg.get("channel_added")
                        or msg.get("offline_end")
                    ):
                        callback(msg)
                flush_offline()
        finally:
            flush_offline(force=True)
            if stop_event is None:
                loop_stop.set()
            self._xml_parser.reset()

    def _keepalive_worker(self, sock, stop: threading.Event, ping_id: str) -> None:
        while not stop.is_set():
            time.sleep(constants.KEEPALIVE_INTERVAL)
            if stop.is_set():
                break
            try:
                sock.send(stanza.ping(ping_id).encode())
            except OSError:
                break
