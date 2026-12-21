"""Stanzas de 'Personas cerca' (Near) de ToDus (``xmpp.iq.near`` oficial).

La app oficial no fija destino (``o``) en estas IQ: las atiende el propio servidor.
"""

from .utils import build_iq

LOCATION_JID = ""


def set_location(lat: float, lon: float) -> str:
    """Comparte tu ubicación (``tnearp:loc:set``). Respuesta: atributo ``code``."""
    query = f"<query xmlns='tnearp:loc:set' lat='{lat}' lon='{lon}'/>"
    return build_iq("set", LOCATION_JID, query)


def hide_location() -> str:
    """Oculta tu ubicación (``tnearp:loc:hide``)."""
    query = "<query xmlns='tnearp:loc:hide'/>"
    return build_iq("set", LOCATION_JID, query)


def get_people_near(limit: int = 20, offset: int = 0) -> str:
    """Personas cerca (``tnearp:find``). Respuesta: ``<user dist pic alias desc>jid</user>``."""
    query = f"<query xmlns='tnearp:find' offset='{offset}' limit='{limit}'/>"
    return build_iq("get", LOCATION_JID, query)


def get_near_status() -> str:
    """Visibilidad actual (``tnearp:status:get``). Respuesta: atributo ``is_show_in``."""
    query = "<query xmlns='tnearp:status:get'/>"
    return build_iq("get", LOCATION_JID, query)
