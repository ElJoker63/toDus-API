"""Stanzas de Roster (Contactos) de ToDus (``xmpp.iq.roster`` de la app oficial).

Todas se dirigen a ``im.todus.cu``.
"""

from .utils import build_iq
from .. import util, cbor

ROSTER_JID = "im.todus.cu"


def _phone(value: str) -> str:
    value = str(value or "").split("@", 1)[0]
    try:
        return util.normalize_phone(value)
    except ValueError:
        return value


def get_roster_hash(msg_id: str = "") -> str:
    """Hash actual del roster (``todus:roster:hash``). Respuesta: atributo ``hash``."""
    query = "<query xmlns='todus:roster:hash'/>"
    return build_iq("get", ROSTER_JID, query, msg_id=msg_id)


def get_roster_paginated(limit: int = 50, offset: int = 0, msg_id: str = "") -> str:
    """Contactos paginados (``todus:roster:list:2``).

    Respuesta: elementos con atributos ``phone`` y ``alias`` (alias en Base64).
    """
    query = f"<query xmlns='todus:roster:list:2' limit='{limit}' offset='{offset}'/>"
    return build_iq("get", ROSTER_JID, query, msg_id=msg_id)


def get_roster_version(msg_id: str = "", user: str = "") -> str:
    """Versión del roster de un usuario (``todus:users:getrosterversion``)."""
    user_attr = f" user='{_phone(user)}'" if user else ""
    query = f"<query xmlns='todus:users:getrosterversion'{user_attr}/>"
    return build_iq("get", ROSTER_JID, query, msg_id=msg_id)


def update_roster_version(version: str | int, msg_id: str = "") -> str:
    """Actualiza la versión del roster (``todus:users:updaterosterversion``)."""
    query = f"<query xmlns='todus:users:updaterosterversion' roster_version='{int(version)}'/>"
    return build_iq("set", ROSTER_JID, query, msg_id=msg_id)


def update_roster(contacts: list[tuple[str, str]] | dict, msg_id: str = "") -> str:
    """Añade/actualiza contactos (``todus:roster:update``).

    El contenido es un array CBOR de mapas ``{"a": alias, "u": teléfono}`` en Base64
    URL-safe, exactamente como lo genera ``RosterUpdateIQ``.

    Args:
        contacts: lista de tuplas ``(telefono, alias)`` o dict ``{telefono: alias}``.
    """
    items = contacts.items() if isinstance(contacts, dict) else contacts
    payload = [{"a": alias or "", "u": _phone(phone)} for phone, alias in items]
    encoded = util.b64_encode_app(cbor.dumps(payload))
    query = f"<query xmlns='todus:roster:update'>{encoded}</query>"
    return build_iq("set", ROSTER_JID, query, msg_id=msg_id)


def update_roster_entry(jid: str, name: str = "", groups: list[str] = None, msg_id: str = "") -> str:
    """Añade o modifica un contacto (atajo de :func:`update_roster`)."""
    return update_roster([(jid, name)], msg_id=msg_id)


def delete_roster_entries(phones: list[str], msg_id: str = "") -> str:
    """Elimina contactos (``todus:roster:delete``, atributo ``contacts`` separado por comas)."""
    contacts = ",".join(_phone(p) for p in phones)
    query = f"<query xmlns='todus:roster:delete' contacts='{contacts}'/>"
    return build_iq("set", ROSTER_JID, query, msg_id=msg_id)


def delete_roster_entry(jid: str, msg_id: str = "") -> str:
    """Elimina un contacto del roster."""
    return delete_roster_entries([jid], msg_id=msg_id)


def get_todus_id(phone: str, msg_id: str = "") -> str:
    """ToDus ID (@username) de un usuario (``todus:users:gettodusid``).

    Respuesta: atributos ``todus_id`` y ``version``.
    """
    query = f"<query xmlns='todus:users:gettodusid' user='{_phone(phone)}'/>"
    return build_iq("get", ROSTER_JID, query, msg_id=msg_id)


def edit_todus_id(new_id: str, msg_id: str = "") -> str:
    """Cambia el ToDus ID propio (``todus:users:updatetodusid``). Respuesta: atributo ``code``."""
    query = f"<query xmlns='todus:users:updatetodusid' todus_id='{util.escape_xml(new_id)}'/>"
    return build_iq("set", ROSTER_JID, query, msg_id=msg_id)


def get_users_info(jids: list[str], msg_id: str = "") -> str:
    """Información pública de varios usuarios (``todus:users:getinfo``).

    Respuesta: ``<user username alias description official pic_url pic_thumb_url exists todus_id roster_version/>``.
    """
    users = ",".join(_phone(j) for j in jids)
    query = f"<query xmlns='todus:users:getinfo' users='{users}'/>"
    return build_iq("get", ROSTER_JID, query, msg_id=msg_id)
