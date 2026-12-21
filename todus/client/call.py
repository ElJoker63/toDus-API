from ..stanzas import call
import uuid
from .. import util

class ToDusCallMixin:
    """Mixin que añade capacidades de Señalización de Llamadas (WebRTC) a los clientes ToDus."""

    def request_turn_credentials(self) -> str:
        """
        Solicita las credenciales temporales de TURN al servidor.
        El servidor responderá con un IQ de tipo 'result' que contiene 
        los servidores TURN, nombre de usuario y contraseña para WebRTC.

        Returns:
            La stanza enviada.
        """
        # Se envía al propio usuario (el jid actual del cliente)
        iq = call.get_turn_credentials_iq(self.jid)
        return self.send_stanza(iq)

    def get_turn_credentials(self) -> dict:
        """Solicita las credenciales TURN y las devuelve decodificadas.

        La respuesta oficial trae en el texto del ``<query>`` un JSON en Base64:
        ``{"uris": [{"uri": ..., "proto": ...}], "username": ..., "password": ...}``.
        """
        import json
        res = self.send_iq_and_wait(call.get_turn_credentials_iq(self.jid))
        text = res.get("query_text", "") or (res.get("query", "") or "").strip()
        if not text:
            return {}
        decoded = util.b64_decode_app(text)
        try:
            return json.loads(decoded)
        except ValueError:
            return {"raw": decoded}

    def send_call_status(self, to_phone: str, status: str, content: str = "{}", call_id: str = "",
                         data: str = "", msg_id: str = ""):
        """Envía un comando de señalización de llamada (``todus:call:status``).

        Si ``content`` se deja por defecto se construye el ``CallContent`` oficial
        (JSON + Base64) con ``call_id`` y ``data`` (SDP/ICE/config). Pasa ``content``
        explícito para enviar un payload propio sin transformarlo.
        """
        to_user = util.build_jid(to_phone)
        from_user = self.jid
        if content == "{}" or content is None:
            if not call_id:
                call_id = getattr(self, "_current_call_id", "") or f"call_{uuid.uuid4().hex}"
            self._current_call_id = call_id
            content = call.call_content(from_user, call_id, data=data, msg_id=msg_id)
        iq = call.call_status_iq(to_user=to_user, from_user=from_user, status=status, content=content)
        return self.send_stanza(iq)

    def start_call(self, phone_number: str, content: str = "{}", call_id: str = "", video: bool = False) -> str:
        """Inicia una llamada (comando ``CALL``). ``video`` se indica en los datos como la app."""
        self._current_call_id = call_id or f"call_{uuid.uuid4().hex}"
        return self.send_call_status(phone_number, call.SignalingCommand.CALL, content,
                                     call_id=self._current_call_id, data="1" if video else "0")

    def pickup_call(self, phone_number: str, content: str = "{}", call_id: str = "") -> str:
        """Responde a una llamada entrante (``PICKED``)."""
        return self.send_call_status(phone_number, call.SignalingCommand.PICKED, content, call_id=call_id)

    def end_call(self, phone_number: str, reason: str = "{}", call_id: str = "") -> str:
        """Finaliza o cuelga una llamada (``END``)."""
        res = self.send_call_status(phone_number, call.SignalingCommand.END, reason, call_id=call_id)
        self._current_call_id = ""
        return res

    def reject_call(self, phone_number: str, reason: str = "{}", call_id: str = "") -> str:
        """Rechaza una llamada entrante (``REJECT``, nombre oficial)."""
        res = self.send_call_status(phone_number, call.SignalingCommand.REJECT, reason, call_id=call_id)
        self._current_call_id = ""
        return res

    def send_call_offer(self, phone_number: str, sdp: str, call_id: str = "") -> str:
        """Envía la oferta SDP (``OFFER``)."""
        return self.send_call_status(phone_number, call.SignalingCommand.OFFER, call_id=call_id, data=sdp)

    def send_call_answer(self, phone_number: str, sdp: str, call_id: str = "") -> str:
        """Envía la respuesta SDP (``ANSWER``)."""
        return self.send_call_status(phone_number, call.SignalingCommand.ANSWER, call_id=call_id, data=sdp)

    def send_ice_candidate(self, phone_number: str, candidate: str, call_id: str = "") -> str:
        """Envía un candidato ICE (``ICE``)."""
        return self.send_call_status(phone_number, call.SignalingCommand.ICE, call_id=call_id, data=candidate)

    def send_call_config(self, phone_number: str, key: str, enabled: bool, call_id: str = "") -> str:
        """Notifica cambios de cámara/micrófono/sonido (``CONFIG``, datos ``CLAVE_valor``)."""
        return self.send_call_status(phone_number, call.SignalingCommand.CONFIG, call_id=call_id,
                                     data=f"{key}_{str(bool(enabled)).lower()}")
