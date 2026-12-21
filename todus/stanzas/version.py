"""Stanzas de Versión/Actualización de ToDus (``GetUpdateInfoIQ`` oficial)."""

from .utils import build_iq

VERSION_JID = "im.todus.cu"


def get_update_info(msg_id: str = "") -> str:
    """Información de actualización (``todus:version:getupdateinfo``).

    Respuesta: atributos ``pn``, ``vc``, ``vn``, ``min_required_vc``, ``download_url``, ``published_at``.
    """
    query = "<query xmlns='todus:version:getupdateinfo'/>"
    return build_iq("get", VERSION_JID, query, msg_id=msg_id)
