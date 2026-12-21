"""Generadores de stanzas XML para chat privado en ToDus siguiendo shorthands oficiales."""

import hashlib
from .. import util
from .extensions import reply_element, mentions_xml
from . import extensions as _ext


def _generate_msg_id() -> str:
    """Genera msg_id en formato hex 32 chars como usa ToDus oficial."""
    return hashlib.md5(util.generate_token(16).encode()).hexdigest()


def message(to: str, body: str, msg_id: str = "", reply_to: str = "", msg_type: str = "c",
            mentions: list[dict] | None = None, extra_xml: str = "") -> str:
    """Stanza <m> de ToDus para chat privado.

    Args:
        mentions: lista opcional de ``{"user": jid_o_tel, "offset": int, "length": int}``.
        extra_xml: extensiones adicionales ya serializadas (p.ej. ``link_info``).
    """
    mid = msg_id or _generate_msg_id()
    body_esc = util.escape_xml(body)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{body_esc}</b>"
        f"{mentions_xml(mentions)}"
        f"{extra_xml}"
        f"</m>"
    )


def edit_message(to: str, new_body: str, original_msg_id: str, edit_id: str = "", reply_to: str = "") -> str:
    """Edita un mensaje existente en chat privado."""
    eid = edit_id or _generate_msg_id()
    body_esc = util.escape_xml(new_body)
    reply_xml = reply_element(to, reply_to, 'c')
    return (
        f"<m o='{to}' t='c' i='{original_msg_id}' xmlns='jc'>"
        f"<edited xmlns='edited:n' i='{eid}' mi='{original_msg_id}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{body_esc}</b>"
        f"</m>"
    )


def file_message(to: str, url: str, file_type: int, caption: str = "", msg_id: str = "", reply_to: str = "", msg_type: str = "c", file_name: str = "", file_size: int = 0) -> str:
    """Stanza con archivo adjunto para chat privado."""
    mid = msg_id or _generate_msg_id()
    fid = _generate_msg_id()
    cap_esc = util.escape_xml(caption)
    name_esc = util.escape_xml(file_name)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{cap_esc}</b>"
        f"<file xmlns='file:n' i='{fid}' mi='{mid}' n='{name_esc}' url='{util.escape_xml(url)}' s='{file_size}' h=''/>"
        f"</m>"
    )


def image_message(to: str, url: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", caption: str = "", msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con imagen adjunta para chat privado."""
    mid = msg_id or _generate_msg_id()
    fid = _generate_msg_id()
    cap_esc = util.escape_xml(caption)
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)

    tnail = thumbnail if thumbnail else "U6688O?Hr=xu^-w2sp-;,^VZnm-;_3xHMyt5"

    wh_attrs = ""
    if width > 0:
        wh_attrs += f" w='{width}'"
    if height > 0:
        wh_attrs += f" he='{height}'"

    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<image xmlns='image:n' i='{fid}' mi='{mid}' url='{url_esc}' n='{name_esc}' s='{file_size}' h=''{wh_attrs} tnail='{tnail}'/>"
        f"<b>{cap_esc}</b>"
        f"</m>"
    )


def image_message_simple(to: str, url: str, file_name: str, file_size: int, msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Versión simple sin metadata para chat privado."""
    mid = msg_id or _generate_msg_id()
    fid = _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)

    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<image xmlns='image:n' i='{fid}' mi='{mid}' url='{url_esc}' n='{name_esc}' s='{file_size}' h=''/>"
        f"<b/>"
        f"</m>"
    )


def button_message(to: str, text: str, buttons: list[dict], msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con botones interactivos."""
    mid = msg_id or _generate_msg_id()
    text_esc = util.escape_xml(text)

    buttons_xml = ""
    for btn in buttons:
        btn_text = util.escape_xml(btn.get("text", btn.get("title", "")))
        btn_cmd = str(btn.get("command", "cmd_type_send"))
        data = btn.get("data", btn.get("content", ""))
        if btn.get("template") is not None:
            tpl = btn["template"]
            data = tpl if isinstance(tpl, str) else _ext.button_template(
                tpl.get("placeholder", tpl.get("msgPlaceholder", "")),
                tpl.get("steps", tpl.get("msgSteps", [])), tpl.get("auto_send", tpl.get("autoSend", False)))
            btn_cmd = btn.get("command", "cmd_placeholder_send")
        if btn.get("shortcut") is not None:
            sc = btn["shortcut"]
            data = sc if isinstance(sc, str) else _ext.bot_shortcut(**sc)
            btn_cmd = btn.get("command", "cmd_add_shortcut")
        if isinstance(data, (dict, list)):
            import json as _json
            data = _json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        btn_msg = util.escape_xml(data)
        btn_size = str(btn.get("size", "0.82"))
        btn_id = btn.get("id", _generate_msg_id())
        btn_desc = util.escape_xml(btn.get("description", btn.get("desc", "")))
        buttons_xml += f"<button xmlns='button:n' i='{btn_id}' mi='{mid}' btn_t='{btn_text}' btn_d='{btn_desc}' btn_cmd='{btn_cmd}' btn_msg_c='{btn_msg}' btn_size='{btn_size}'/>"

    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{text_esc}</b>"
        f"{buttons_xml}"
        f"</m>"
    )


def contact_message(to: str, contact_id: str, contact_name: str, contact_phone: str, msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con contacto adjunto."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(contact_name)
    phone_esc = util.escape_xml(contact_phone)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<contact xmlns='contact:n' i='{contact_id}' mi='{mid}' n='{name_esc}' num='{phone_esc}'/>"
        f"<b/>"
        f"</m>"
    )


def sticker_message(to: str, sticker_id: str, sticker_name: str, sticker_pack: str, sticker_hash: str, msg_id: str = "", reply_to: str = "", msg_type: str = "c",
                    sticker_url: str = "", sticker_size: int = 0, sticker_json: str = "") -> str:
    """Stanza con sticker adjunto."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(sticker_name)
    pack_esc = util.escape_xml(sticker_pack)
    hash_esc = util.escape_xml(sticker_hash)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<sticker xmlns='sticker:n' i='{sticker_id}' mi='{mid}' n='{name_esc}' f='{pack_esc}' url='{util.escape_xml(sticker_url)}' s='{int(sticker_size)}' h='{hash_esc}' json='{util.escape_xml(sticker_json)}'/>"
        f"<b/>"
        f"</m>"
    )


def video_message(to: str, url: str, video_id: str, file_name: str, file_size: int, duration: int, width: int, height: int, thumbnail: str, msg_id: str = "", reply_to: str = "", msg_type: str = "c", info_text: str = "") -> str:
    """Stanza con video adjunto."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)

    body_tag = "<b/>" if not info_text else f"<b>{util.escape_xml(info_text)}</b>"

    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<video xmlns='video:n' i='{video_id}' mi='{mid}' url='{url_esc}' s='{file_size}' h='' d='{duration}' n='{name_esc}' w='{width}' he='{height}' tnail='{thumbnail}'/>"
        f"{body_tag}"
        f"</m>"
    )


def delete_message(to: str, message_id: str, msg_id: str = "", msg_type: str = "c", body: str = "", media_xml: str = "", reply_to: str = "") -> str:
    """Eliminar mensaje."""
    mid = msg_id or message_id
    did = _generate_msg_id()
    body_xml = f"<b>{util.escape_xml(body)}</b>" if body or not media_xml else "<b/>"
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"{media_xml}"
        f"<deleted xmlns='deleted:n' i='{did}' mi='{message_id}'/>"
        f"{body_xml}"
        f"</m>"
    )


def location_message(to: str, lat: float, lon: float, zoom: float = 11.0, text: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con ubicación adjunta para chat privado."""
    mid = msg_id or _generate_msg_id()
    lid = _generate_msg_id()
    text_esc = util.escape_xml(text)
    reply_xml = reply_element(to, reply_to, 'c')
    return (
        f"<m o='{to}' t='c' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<location xmlns='location:n' i='{lid}' mi='{mid}' lat='{lat}' lon='{lon}' z='{zoom}' t='{text_esc}'/>"
        f"<b/>"
        f"</m>"
    )


def event_message(to: str, event_id: str, title: str, start: int, end: int, all_day: bool, ics_data: str, msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con evento/calendario adjunto para chat privado."""
    mid = msg_id or _generate_msg_id()
    eid = event_id or _generate_msg_id()
    ad_str = "true" if all_day else "false"
    title_esc = util.escape_xml(title)
    ics_esc = util.escape_xml(ics_data)
    reply_xml = reply_element(to, reply_to, 'c')
    return (
        f"<m o='{to}' t='c' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<event xmlns='event:n' i='{eid}' mi='{mid}' ti='{title_esc}' s='{start}' e='{end}' ad='{ad_str}'>"
        f"<ics>{ics_esc}</ics>"
        f"</event>"
        f"<b/>"
        f"</m>"
    )


def voice_message(to: str, url: str, voice_id: str, file_size: int, duration: int, wave_sample: str = "", msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con nota de voz adjunta para chat privado."""
    mid = msg_id or _generate_msg_id()
    vid = voice_id or _generate_msg_id()
    url_esc = util.escape_xml(url)
    ws_esc = util.escape_xml(wave_sample)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<voice xmlns='voice:n' i='{vid}' mi='{mid}' url='{url_esc}' s='{file_size}' h='' d='{duration}' ws='{ws_esc}'/>"
        f"<b/>"
        f"</m>"
    )


def audio_message(to: str, url: str, audio_id: str, file_name: str, file_size: int, duration: int, msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con audio adjunto para chat privado."""
    mid = msg_id or _generate_msg_id()
    aid = audio_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<audio xmlns='audio:n' i='{aid}' mi='{mid}' url='{url_esc}' s='{file_size}' h='' d='{duration}' n='{name_esc}'/>"
        f"<b/>"
        f"</m>"
    )


def gif_message(to: str, url: str, gif_id: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con GIF adjunto para chat privado."""
    mid = msg_id or _generate_msg_id()
    gid = gif_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    tnail = util.escape_xml(thumbnail) if thumbnail else ""
    reply_xml = reply_element(to, reply_to, msg_type)
    wh_attrs = ""
    if width > 0:
        wh_attrs += f" w='{width}'"
    if height > 0:
        wh_attrs += f" he='{height}'"
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<gif xmlns='gif:n' i='{gid}' mi='{mid}' url='{url_esc}' n='{name_esc}' s='{file_size}' h='' tnail='{tnail}'{wh_attrs}/>"
        f"<b/>"
        f"</m>"
    )


def forward_message(to: str, original_from: str, original_id: str, msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza para reenviar un mensaje existente."""
    mid = msg_id or _generate_msg_id()
    rid = _generate_msg_id()
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<resend xmlns='resend:n' i='{rid}' mi='{original_id}' uowner='{original_from}'/>"
        f"<b/>"
        f"</m>"
    )


def deleted_owner_message(to: str, message_id: str, msg_id: str = "", msg_type: str = "c") -> str:
    """Stanza para eliminar un mensaje propio (deletedowner)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"<deletedowner xmlns='deletedowner:n' mi='{message_id}'/>"
        f"<b/>"
        f"</m>"
    )


def chunk_message(to: str, body: str, chunk_msg: str, chunk_index: int, chunk_total: int, msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Stanza con fragmento de mensaje grande (chunk)."""
    mid = msg_id or _generate_msg_id()
    body_esc = util.escape_xml(body)
    reply_xml = reply_element(to, reply_to, msg_type)
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<chunk xmlns='msg:fragment:n' msgId='{util.escape_xml(chunk_msg)}' index='{chunk_index}' total='{chunk_total}'/>"
        f"<b>{body_esc}</b>"
        f"</m>"
    )


def refresh_todus_id(new_todus_id: str, msg_id: str = "", user_id: str = "", to: str = "") -> str:
    """Stanza para refrescar/cambiar el ID de ToDus (``refresht:n``)."""
    mid = msg_id or _generate_msg_id()
    to_attr = f" o='{to}'" if to else ""
    user_attr = f" user_id='{util.escape_xml(user_id)}'" if user_id else ""
    return (
        f"<m{to_attr} t='c' i='{mid}' xmlns='jc'>"
        f"<refresht xmlns='refresht:n'{user_attr} todus_id='{util.escape_xml(new_todus_id)}'/>"
        f"<b/>"
        f"</m>"
    )


def reaction_message(to: str, entity_msg_id: str, emoji: str, msg_id: str = "", msg_type: str = "",
                     reaction_id: str = "", created_at: int = 0) -> str:
    """Reacción (emoji) a un mensaje existente (``reaction:n``).

    Pasar ``emoji=""`` elimina la reacción previa.
    """
    mid = msg_id or _generate_msg_id()
    mtype = msg_type or ("gc" if "muclight" in to else "c")
    return (
        f"<m o='{to}' t='{mtype}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{_ext.reaction(mid, entity_msg_id, emoji, reaction_id=reaction_id, created_at=created_at)}"
        f"<b/>"
        f"</m>"
    )


def call_message(to: str, state: str, call_id: str, msg_id: str = "", msg_type: str = "c", body: str = "") -> str:
    """Mensaje de registro de llamada (``tcall:n``) como el que inserta ``CallManager``."""
    mid = msg_id or _generate_msg_id()
    body_tag = f"<b>{util.escape_xml(body)}</b>" if body else "<b/>"
    return (
        f"<m o='{to}' t='{msg_type}' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{_ext.call(mid, state, call_id)}"
        f"{body_tag}"
        f"</m>"
    )


def link_message(to: str, body: str, url: str, title: str = "", description: str = "", img: str = "",
                 site_name: str = "", msg_id: str = "", reply_to: str = "", msg_type: str = "c") -> str:
    """Mensaje de texto con previsualización de enlace (``linkInfo:n``)."""
    mid = msg_id or _generate_msg_id()
    extra = _ext.link_info(mid, url=url, title=title, description=description, img=img, site_name=site_name)
    return message(to, body, msg_id=mid, reply_to=reply_to, msg_type=msg_type, extra_xml=extra)


def mention_message(to: str, body: str, mentions: list[dict], msg_id: str = "", reply_to: str = "",
                    msg_type: str = "") -> str:
    """Mensaje de texto con menciones (``mention:n``)."""
    mtype = msg_type or ("gc" if "muclight" in to else "c")
    return message(to, body, msg_id=msg_id, reply_to=reply_to, msg_type=mtype, mentions=mentions)


def status_existence_message(to: str, status_id: str, created_at: int = 0, is_deleted: bool = False,
                             msg_id: str = "") -> str:
    """Notifica la existencia/borrado de un estado (``statusexistence:n``)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<m o='{to}' t='c' i='{mid}' xmlns='jc'>"
        f"{_ext.status_existence(status_id, created_at=created_at, is_deleted=is_deleted)}"
        f"</m>"
    )


def chunked_messages(to: str, body: str, msg_id: str = "", reply_to="", msg_type: str = "",
                     chunk_size: int = 8192) -> list[str]:
    """Divide un texto largo como ``OwnerMessageManager`` (MAX_MSG_TEXT_SIZE = 8192).

    Si el texto cabe en un mensaje devuelve una sola stanza normal. Si no, cada
    fragmento lleva un id nuevo y ``<chunk msgId='{id_original}' index='1..N' total='N'/>``.
    """
    import uuid
    mtype = msg_type or ("gc" if "muclight" in to else "c")
    mid = msg_id or _generate_msg_id()
    if len(body) <= chunk_size:
        return [message(to, body, msg_id=mid, reply_to=reply_to, msg_type=mtype)]
    parts = [body[i:i + chunk_size] for i in range(0, len(body), chunk_size)]
    total = len(parts)
    return [
        chunk_message(to, part, mid, idx, total, msg_id=uuid.uuid4().hex,
                      reply_to=reply_to if idx == 1 else "", msg_type=mtype)
        for idx, part in enumerate(parts, start=1)
    ]
