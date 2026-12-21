"""Stanzas de Privacidad de ToDus (``xmpp.iq.privacy`` de la app oficial; destino ``im.todus.cu``).

Valores usados por la app para cada opción: ``all``, ``contacts``, ``none``
(se aceptan también los alias ``everyone``/``nobody``).
"""

from .utils import build_iq

PRIVACY_JID = "im.todus.cu"
GROUP_PRIVACY_JID = "im.todus.cu"

_ALIASES = {"everyone": "all", "everybody": "all", "nobody": "none", "noone": "none"}


def _norm(value: str) -> str:
    return _ALIASES.get(str(value).lower(), value)


def get_profile_privacy() -> str:
    """Obtiene la privacidad del perfil. Respuesta: atributos ``info``, ``last``, ``profile_photo``."""
    query = "<query xmlns='todus:privacy'/>"
    return build_iq("get", PRIVACY_JID, query)


def set_profile_privacy(profile_photo: str = "everyone", last: str = "everyone", info: str = "everyone") -> str:
    """Configura la privacidad del perfil (foto, última conexión e info)."""
    query = (
        f"<query xmlns='todus:privacy' profile_photo='{_norm(profile_photo)}' "
        f"last='{_norm(last)}' info='{_norm(info)}'/>"
    )
    return build_iq("set", PRIVACY_JID, query)


def get_group_privacy() -> str:
    """Obtiene quién puede añadirte a grupos. Respuesta: atributos ``who_can`` y ``exceptions``."""
    query = "<query xmlns='todus:group:privacy'/>"
    return build_iq("get", GROUP_PRIVACY_JID, query)


def set_group_privacy(who_can: str = "everyone", exceptions: str | list[str] = "") -> str:
    """Configura quién puede añadirte a grupos (``exceptions`` = lista separada por comas)."""
    if isinstance(exceptions, (list, tuple, set)):
        exceptions = ",".join(exceptions)
    query = f"<query xmlns='todus:group:privacy' who_can='{_norm(who_can)}' exceptions='{exceptions}'/>"
    return build_iq("set", GROUP_PRIVACY_JID, query)
