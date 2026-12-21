"""Stanzas de administración de Canales de ToDus (verificadas contra la app oficial)."""

import hashlib
from .utils import iq
from .channels import _encode_publ
from .. import util


def _mid(msg_id: str = "") -> str:
    return msg_id or hashlib.md5(util.generate_token(16).encode()).hexdigest()


def _rights(rights) -> str:
    if isinstance(rights, (list, tuple, set)):
        return ",".join(str(r) for r in rights)
    return str(rights or "")


def get_channel_admins_iq(channel_jid: str, msg_id: str = "") -> str:
    """Obtiene la lista de administradores (``todus:ch:getadmins``)."""
    return iq(type_="get", iq_id=_mid(msg_id), payload="<query xmlns='todus:ch:getadmins'/>",
              to=util.channel_jid(channel_jid))


def add_channel_admin_iq(channel_jid: str, user_jid: str, msg_id: str = "", rights="") -> str:
    """Promueve a un suscriptor a administrador (``todus:ch:promote``)."""
    payload = (
        f"<query xmlns='todus:ch:promote' sub='{util.escape_xml(util.build_jid(user_jid))}' "
        f"rights='{util.escape_xml(_rights(rights))}'/>"
    )
    return iq(type_="set", iq_id=_mid(msg_id), payload=payload, to=util.channel_jid(channel_jid))


def remove_channel_admin_iq(channel_jid: str, user_jid: str, msg_id: str = "") -> str:
    """Degrada a un administrador (``todus:ch:demote``)."""
    payload = f"<query xmlns='todus:ch:demote' sub='{util.escape_xml(util.build_jid(user_jid))}'/>"
    return iq(type_="set", iq_id=_mid(msg_id), payload=payload, to=util.channel_jid(channel_jid))


def edit_admin_rights_iq(channel_jid: str, user_jid: str, rights, msg_id: str = "") -> str:
    """Cambia los permisos de un administrador (``todus:ch:update:rights``)."""
    payload = (
        f"<query xmlns='todus:ch:update:rights' sub='{util.escape_xml(util.build_jid(user_jid))}' "
        f"rights='{util.escape_xml(_rights(rights))}'/>"
    )
    return iq(type_="set", iq_id=_mid(msg_id), payload=payload, to=util.channel_jid(channel_jid))


def edit_channel_publication_iq(channel_jid: str, pub_id: str, publ_data: dict | str, msg_id: str = "") -> str:
    """Edita una publicación existente (``todus:ch:edit:pub``)."""
    payload = (
        f"<query xmlns='todus:ch:edit:pub' pub_id='{util.escape_xml(pub_id)}' "
        f"pub='{_encode_publ(publ_data)}'/>"
    )
    return iq(type_="set", iq_id=_mid(msg_id), payload=payload, to=util.channel_jid(channel_jid))


def delete_channel_publication_iq(channel_jid: str, pub_id: str | list[str], msg_id: str = "") -> str:
    """Elimina una o varias publicaciones (``todus:ch:delpub``)."""
    ids = pub_id if isinstance(pub_id, (list, tuple)) else [pub_id]
    payload = f"<query xmlns='todus:ch:delpub' pub_ids='{util.escape_xml(','.join(ids))}'/>"
    return iq(type_="set", iq_id=_mid(msg_id), payload=payload, to=util.channel_jid(channel_jid))
