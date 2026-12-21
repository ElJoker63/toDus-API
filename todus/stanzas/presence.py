"""Generadores de stanzas XML de presencia para ToDus usando shorthand <p>.

La app oficial (``PresenceManager``) envía:
  * en línea  -> presencia ``available`` con ``<show>chat</show>``
  * ausente   -> presencia ``available`` con ``<show>xa</show>`` (también al cerrar la app)
"""

from .. import util


def presence(status: str = "Online", priority: int = 5, show: str = "", caps: bool = True,
             type_: str = "", to: str = "") -> str:
    """Presencia estándar para chat privado usando tag <p>."""
    cap = ""
    if caps:
        cap = (
            "<c ver='foVtX1ZDcopvf5CM63LcnVayPRs=' "
            "node='http://www.process-one.net/en/ejabberd/' "
            "hash='sha-1' xmlns='http://jabber.org/protocol/caps'/>"
        )
    to_attr = f" o='{to}'" if to else ""
    type_attr = f" type='{type_}'" if type_ and type_ != "available" else ""
    status_tag = f"<status>{util.escape_xml(status)}</status>" if status else ""
    show_tag = f"<show>{show}</show>" if show else ""
    priority_tag = f"<priority>{priority}</priority>" if priority is not None else ""
    return (
        f"<p xmlns='jc'{to_attr}{type_attr}>"
        f"{status_tag}"
        f"{show_tag}"
        f"{priority_tag}"
        f"{cap}"
        f"</p>"
    )


def presence_online(status: str = "", priority: int = 5) -> str:
    """Presencia 'en línea' como la envía la app oficial (``show=chat``)."""
    return presence(status=status, priority=priority, show="chat", caps=False)


def presence_away(status: str = "", priority: int = 5) -> str:
    """Presencia 'ausente' como la envía la app oficial (``show=xa``)."""
    return presence(status=status, priority=priority, show="xa", caps=False)


def presence_unavailable() -> str:
    """Presencia 'no disponible' (desconexión)."""
    return "<p xmlns='jc' type='unavailable'/>"


def muc_presence(group_jid: str, nickname: str) -> str:
    """Presencia para unirse a grupo MUC Light."""
    return (
        f"<p xmlns='jc' o='{group_jid}/{nickname}'>"
        f"<x xmlns='http://jabber.org/protocol/muc'/>"
        f"</p>"
    )


def muc_unavailable(group_jid: str) -> str:
    """Presencia para salir de grupo MUC Light."""
    return f"<p xmlns='jc' o='{group_jid}' type='unavailable'/>"
