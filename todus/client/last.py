"""Mixin para interacciones de Última Conexión de ToDus."""

from ..stanzas import last
from .. import util

class ToDusLastMixin:
    """Mixin que añade capacidades de consultar Última Conexión a los clientes ToDus."""

    def get_last_seen(self, phone_number: str) -> dict:
        """Obtiene la última vez que un usuario estuvo conectado de forma síncrona."""
        jid = util.build_jid(phone_number)
        stanza = last.get_last_seen(jid)
        res = self.send_iq_and_wait(stanza)
        # Respuesta oficial (LastIQProvider): atributo 'last' en milisegundos, -1 = no disponible
        attrs = res.get("query_attr", {})
        raw = attrs.get("last", attrs.get("seconds", "-1"))
        try:
            last_ms = int(raw)
        except (TypeError, ValueError):
            last_ms = -1
        return {"last": last_ms, "seconds": raw, "available": last_ms >= 0}
