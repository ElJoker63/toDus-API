"""Generadores de stanzas para Estados (Status/Stories) de ToDus."""

from .utils import build_iq

STATUS_JID = "status@status.im.todus.cu"

def publish_status(json_content_b64: str) -> str:
    """Publica un nuevo estado."""
    query = f"<query xmlns='td:status:publish' content='{json_content_b64}'/>"
    return build_iq("set", STATUS_JID, query)

def delete_status(status_id: str) -> str:
    """Borra un estado por su ID."""
    query = f"<query xmlns='td:status:delete' status_id='{status_id}'/>"
    return build_iq("set", STATUS_JID, query)

def get_status(status_id: str) -> str:
    """Obtiene un estado específico."""
    query = f"<query xmlns='td:status:get' status_id='{status_id}'/>"
    return build_iq("get", STATUS_JID, query)

def follow_user(uid: str) -> str:
    """Sigue los estados de un usuario."""
    query = f"<query xmlns='td:status:follow' follow_to='{uid}'/>"
    return build_iq("set", STATUS_JID, query)

def unfollow_user(uid: str) -> str:
    """Deja de seguir los estados de un usuario."""
    query = f"<query xmlns='td:status:unfollow' unfollow_to='{uid}'/>"
    return build_iq("set", STATUS_JID, query)

def get_followers(uid: str, limit: int = 20, offset: int = 0) -> str:
    """Obtiene la lista de usuarios que siguen los estados de uid."""
    query = f"<query xmlns='td:status:followers' user_jid='{uid}' limit='{limit}' offset='{offset}'/>"
    return build_iq("get", STATUS_JID, query)

def get_following(uid: str, limit: int = 20, offset: int = 0) -> str:
    """Obtiene la lista de usuarios cuyos estados sigue uid."""
    query = f"<query xmlns='td:status:following' user_jid='{uid}' limit='{limit}' offset='{offset}'/>"
    return build_iq("get", STATUS_JID, query)

def get_follower_info(uid: str) -> str:
    """Obtiene información sobre la relación de seguimiento con un usuario."""
    query = f"<query xmlns='td:status:follower:info' user_jid='{uid}'/>"
    return build_iq("get", STATUS_JID, query)


# ---------------------------------------------------------------------------
# Contenido de estados con el formato oficial (StatusContent + Gson)
# ---------------------------------------------------------------------------

STATUS_TEXT_TYPE = "text_type"
STATUS_IMAGE_TYPE = "img_type"
STATUS_VIDEO_TYPE = "video_type"

# Content.type de los contenidos de estado en la app oficial
CONTENT_TYPE_STATUS_TEXT = 26
CONTENT_TYPE_STATUS_IMAGE = 27
CONTENT_TYPE_STATUS_VIDEO = 30


def build_status(creator_jid: str, content: dict, content_type: str, is_public: bool = True,
                 can_respond: bool = True, location: str = "", replied_id: str = "",
                 entities: list | None = None, status_id: str = "", created_at: int = 0) -> dict:
    """Construye el JSON ``StatusContent`` exactamente como ``OwnerStatusManager``.

    ``content`` y ``messageEntities`` van serializados en JSON y codificados en
    Base64 URL-safe dentro del JSON externo (que a su vez se vuelve a codificar
    al publicarse con :func:`publish_status`).
    """
    import json
    import time
    import uuid
    from .. import util
    return {
        "id": status_id or uuid.uuid4().hex,
        "creatorId": creator_jid,
        "repliedId": replied_id,
        "createdAt": created_at or int(time.time() * 1000),
        "isPublic": bool(is_public),
        "canRespond": bool(can_respond),
        "contentType": content_type,
        "messageEntities": util.b64_encode_app(json.dumps(entities or [], separators=(",", ":"))),
        "content": util.b64_encode_app(json.dumps(content, ensure_ascii=False, separators=(",", ":"))),
        "location": location,
    }


def text_status_content(text: str, background_color: int = -14575885, font_color: int = -1,
                        font_type: int = 0) -> dict:
    """Contenido de estado de texto (``StatusTextContent``); colores en ARGB entero con signo."""
    return {"backgroundColor": int(background_color), "fontColor": int(font_color), "fontType": int(font_type),
            "textContent": text, "type": CONTENT_TYPE_STATUS_TEXT}


def image_status_content(url: str, size: int, width: int = 0, height: int = 0, thumbnail: str = "",
                         text: str = "", name: str = "", file_hash: str = "") -> dict:
    """Contenido de estado de imagen (``StatusImageContent`` extiende ``FileContent``)."""
    return {"url": url, "name": name, "path": "", "size": int(size), "hash": file_hash,
            "width": int(width), "height": int(height), "thumbnail": thumbnail, "textContent": text,
            "type": CONTENT_TYPE_STATUS_IMAGE}


def video_status_content(url: str, size: int, duration: int = 0, thumbnail: str = "", text: str = "",
                         stream_url: str = "", name: str = "", file_hash: str = "") -> dict:
    """Contenido de estado de video (``StatusVideoContent``)."""
    return {"url": url, "name": name, "path": "", "size": int(size), "hash": file_hash,
            "duration": int(duration), "thumbnail": thumbnail, "textContent": text, "streamUrl": stream_url,
            "wasProcessed": False, "type": CONTENT_TYPE_STATUS_VIDEO}


def decode_status(status_json: dict) -> dict:
    """Decodifica los campos Base64 (``content`` y ``messageEntities``) de un ``StatusContent``."""
    import json
    from .. import util
    out = dict(status_json)
    for key in ("content", "messageEntities"):
        val = out.get(key)
        if isinstance(val, str) and val:
            decoded = util.b64_decode_app(val)
            try:
                out[key] = json.loads(decoded)
            except ValueError:
                pass
    return out
