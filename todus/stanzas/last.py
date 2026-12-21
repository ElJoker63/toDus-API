"""Stanzas de Última conexión de ToDus (``LastIQ`` oficial)."""

from .utils import build_iq


def get_last_seen(jid: str) -> str:
    """Última conexión de un usuario (``todus:last:2`` dirigido a su JID).

    Respuesta: atributo ``last`` (milisegundos; ``-1`` si está oculto/en línea).
    """
    query = "<query xmlns='todus:last:2'/>"
    return build_iq("get", jid, query)
