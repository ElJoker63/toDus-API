"""Stanzas de notificaciones Push (Firebase) de ToDus (``ToDusPushIQ`` oficial)."""

from .utils import build_iq
from .. import util

PUSH_JID = "im.todus.cu"


def register_push(firebase_token: str, msg_id: str = "") -> str:
    """Registra el token de Firebase (``todus:fb:push`` con hijo ``<push_id>``)."""
    query = f"<query xmlns='todus:fb:push'><push_id>{util.escape_xml(firebase_token)}</push_id></query>"
    return build_iq("set", PUSH_JID, query, msg_id=msg_id)


def unregister_push(msg_id: str = "") -> str:
    """Elimina el token de push registrado (envía un ``push_id`` vacío)."""
    return register_push("", msg_id=msg_id)
