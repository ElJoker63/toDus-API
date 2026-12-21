"""Elementos de extensión de mensajes ToDus (verificados contra la app oficial).

Cada función devuelve el XML de UNA extensión para insertar dentro de ``<m>``.
Los nombres de elementos, espacios de nombres y atributos coinciden con las
clases ``cu.todus.android.xmpp.extension.*`` de la APK oficial.
"""

import json
import hashlib
from datetime import datetime, timezone
from .. import util


def _gid() -> str:
    return hashlib.md5(util.generate_token(16).encode()).hexdigest()


def _e(value) -> str:
    return util.escape_xml("" if value is None else str(value))


# ---------------------------------------------------------------------------
# Respuestas (reply)
# ---------------------------------------------------------------------------

def _xep82_stamp(ts_ms: int | None = None) -> str:
    """Fecha en formato XEP-0082 (como ``XmppDateTime``)."""
    if ts_ms:
        dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
    else:
        dt = datetime.now(tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def reply_element(to: str, reply_to, msg_type: str = "c") -> str:
    """Construye la cita de una respuesta como lo hace la app oficial.

    ToDus NO usa un elemento ``reply`` propio: incrusta el mensaje original con
    XEP-0297 (``<forwarded xmlns='urn:xmpp:forward:0'>``) más su ``<delay>``.

    Args:
        to: JID destino del mensaje que se está enviando.
        reply_to: ``str`` con el id del mensaje citado, o ``dict`` con las claves
            ``id`` (obligatoria), ``body``, ``from`` (JID/teléfono del autor
            original) y ``ts`` (milisegundos) para una cita completa.
        msg_type: ``c`` o ``gc``.
    """
    if not reply_to:
        return ""
    if isinstance(reply_to, dict):
        rid = str(reply_to.get("id", ""))
        rbody = str(reply_to.get("body", "") or "")
        rfrom = str(reply_to.get("from", "") or "")
        rts = reply_to.get("ts") or reply_to.get("timestamp")
    else:
        rid, rbody, rfrom, rts = str(reply_to), "", "", None
    if not rid:
        return ""

    sender_jid = util.build_jid(rfrom) if rfrom else ""
    if msg_type == "gc":
        from_attr = f" f='{to}/{sender_jid}'" if sender_jid else ""
    else:
        from_attr = f" f='{sender_jid}'" if sender_jid else ""
    inner_to = f" o='{sender_jid}'" if sender_jid else ""
    body = f"<b>{_e(rbody)}</b>" if rbody else "<b/>"
    stamp = _xep82_stamp(int(rts) if rts else None)
    return (
        "<forwarded xmlns='urn:xmpp:forward:0'>"
        f"<delay xmlns='urn:xmpp:delay' stamp='{stamp}'/>"
        f"<m xmlns='jc'{inner_to}{from_attr} t='c' i='{rid}'>"
        f"{body}<k xmlns='x8'/>"
        "</m>"
        "</forwarded>"
    )


# ---------------------------------------------------------------------------
# Extensiones de contenido
# ---------------------------------------------------------------------------

def mention(user_id: str, offset: int, length: int) -> str:
    """Mención a un usuario dentro del texto (``mention:n``).

    Args:
        user_id: JID o teléfono del usuario mencionado.
        offset: posición (en caracteres) del inicio de la mención en el cuerpo.
        length: longitud de la mención en el cuerpo.
    """
    uid = util.build_jid(user_id) if user_id and "@" not in user_id else user_id
    return f"<mention xmlns='mention:n' o='{int(offset)}' l='{int(length)}' ui='{_e(uid)}'/>"


def mentions_xml(mentions: list[dict] | None) -> str:
    """Convierte una lista de dicts ``{user, offset, length}`` en extensiones."""
    if not mentions:
        return ""
    out = []
    for m in mentions:
        out.append(mention(m.get("user") or m.get("user_id") or m.get("ui", ""),
                           m.get("offset", m.get("o", 0)), m.get("length", m.get("l", 0))))
    return "".join(out)


def reaction(message_id: str, entity: str, reaction_content: str, reaction_id: str = "",
             created_at: int = 0) -> str:
    """Reacción a un mensaje (``reaction:n``).

    Args:
        message_id: id del mensaje que contiene la reacción (``mi``).
        entity: id del mensaje al que se reacciona (``mir``).
        reaction_content: emoji (``rc``); vacío para quitar la reacción.
    """
    rid = reaction_id or _gid()
    ca = created_at or util.timestamp_ms()
    return (
        f"<reaction xmlns='reaction:n' i='{rid}' mi='{message_id}' mir='{_e(entity)}' "
        f"rc='{_e(reaction_content)}' ca='{ca}'/>"
    )


def call(message_id: str, state: str, call_id: str, ext_id: str = "") -> str:
    """Registro de llamada en el chat (``tcall:n``)."""
    cid = ext_id or _gid()
    return f"<tcall xmlns='tcall:n' i='{cid}' mi='{message_id}' st='{_e(state)}' cid='{_e(call_id)}'/>"


def link_info(message_id: str, url: str = "", title: str = "", description: str = "", img: str = "",
              site_name: str = "", downloaded: bool = True, ext_id: str = "") -> str:
    """Previsualización de enlace (``linkInfo:n``); ``ent`` es el JSON de ``LinkEntity``."""
    lid = ext_id or _gid()
    entity = json.dumps({
        "url": url, "title": title, "description": description, "img": img, "site_name": site_name,
    }, ensure_ascii=False, separators=(",", ":"))
    down = "true" if downloaded else "false"
    return f"<linkInfo xmlns='linkInfo:n' i='{lid}' mi='{message_id}' down='{down}' ent='{_e(entity)}'/>"


def status_existence(status_id: str, created_at: int = 0, is_deleted: bool = False) -> str:
    """Notificación de existencia/borrado de un estado (``statusexistence:n``)."""
    ca = created_at or util.timestamp_ms()
    return (
        f"<statusexistence xmlns='statusexistence:n' si='{_e(status_id)}' ca='{ca}' "
        f"isdel='{1 if is_deleted else 0}'/>"
    )


def stream_video(get_url: str = "", stream_url: str = "", download_url: str = "", error: str = "") -> str:
    """Información de video en streaming procesado (``streamvideo:n``)."""
    return (
        f"<streamvideo xmlns='streamvideo:n' gu='{_e(get_url)}' su='{_e(stream_url)}' "
        f"du='{_e(download_url)}' ec='{_e(error)}'/>"
    )


def pub_edited(channel_id: str, pub_id: str) -> str:
    """Notificación de publicación de canal editada (``pubedited:n``)."""
    return f"<pubedited xmlns='pubedited:n' pub_id='{_e(pub_id)}' ch_id='{_e(channel_id)}'/>"


def pubs_deleted(channel_id: str, pub_ids: list[str]) -> str:
    """Notificación de publicaciones de canal borradas (``pubsdeleted:n``)."""
    return f"<pubsdeleted xmlns='pubsdeleted:n' ch_id='{_e(channel_id)}' pubs_id='{_e(','.join(pub_ids))}'/>"


def refresh_todus_id(user_id: str, todus_id: str) -> str:
    """Notificación de cambio de ToDus ID (``refresht:n``)."""
    return f"<refresht xmlns='refresht:n' user_id='{_e(user_id)}' todus_id='{_e(todus_id)}'/>"


def chunk(msg_id: str, index: int, total: int) -> str:
    """Fragmento de mensaje largo (``msg:fragment:n``; atributo ``msgId``)."""
    return f"<chunk xmlns='msg:fragment:n' msgId='{_e(msg_id)}' index='{int(index)}' total='{int(total)}'/>"


def button(message_id: str, title: str, command: str = "cmd_type_send", content: str = "",
           size: str = "0.82", description: str = "", button_id: str = "") -> str:
    """Botón interactivo (``button:n``)."""
    bid = button_id or _gid()
    return (
        f"<button xmlns='button:n' i='{bid}' mi='{message_id}' btn_t='{_e(title)}' "
        f"btn_d='{_e(description)}' btn_cmd='{_e(command)}' btn_msg_c='{_e(content)}' "
        f"btn_size='{_e(size)}'/>"
    )


def template_step(step: int, title: str, label: str = "", field_type: str = "text", min_lines: int = 1) -> dict:
    """Un paso del formulario de un botón ``cmd_placeholder_send`` (``TemplateContent``)."""
    return {"step": int(step), "title": title, "label": label, "type": str(field_type), "minLines": int(min_lines)}


def button_template(placeholder: str, steps: list[dict], auto_send: bool = False) -> str:
    """JSON ``ButtonTemplate`` para ``cmd_placeholder_send``.

    Args:
        placeholder: plantilla del mensaje final (la app sustituye los valores de cada paso).
        steps: lista de pasos creados con :func:`template_step`.
        auto_send: si la app envía el mensaje automáticamente al terminar.
    """
    return json.dumps({"msgPlaceholder": placeholder, "msgSteps": steps, "autoSend": bool(auto_send)},
                      ensure_ascii=False, separators=(",", ":"))


def bot_shortcut(room_id: str, label: str, btn_content: str = "", description: str = "", icon: str = "",
                 btn_color: str = "", location: str = "location_attachment_selector", shortcut_id: int = 0,
                 created_at: int = 0) -> str:
    """JSON ``BotShortcut`` para botones ``cmd_add_shortcut`` (atajos de bot)."""
    return json.dumps({
        "id": int(shortcut_id), "roomId": room_id, "label": label, "description": description, "icon": icon,
        "btnColor": btn_color, "btnContent": btn_content, "location": location,
        "createAt": int(created_at or util.timestamp_ms()),
    }, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------------------
# Tipos de contenido de adjuntos (Content.type en la app oficial)
# ---------------------------------------------------------------------------

class ContentType:
    """Valores de ``Content.type`` usados por la app oficial."""
    IMAGE = 1
    VIDEO = 2
    AUDIO = 3
    VOICE = 4
    FILE = 5
    CONTACT = 6
    GIF = 7
    EVENT = 8
    REPLY = 9
    LOCATION = 10
    EMOJI = 11
    STICKER = 13
    FORWARDED = 14
    EDITED = 15
    DELETED = 16
    LINK_INFO = 20
    BUTTON = 21
    STATUS_EXISTENCE = 22
    REACTION = 23
    PUB_EDITED = 24
    PUB_DELETED = 25
    REFRESH_TODUS_ID = 28
    DELETE_OWNER = 29
    STREAM_VIDEO = 31
    CALL = 32
