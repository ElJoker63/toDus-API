"""Generadores de stanzas XML para chat de grupos en ToDus siguiendo shorthands oficiales."""

import hashlib
from .. import util
from .extensions import reply_element


def _generate_msg_id() -> str:
    """Genera msg_id en formato hex 32 chars como usa ToDus oficial."""
    return hashlib.md5(util.generate_token(16).encode()).hexdigest()


def group_message(to: str, body: str, msg_id: str = "", reply_to: str = "") -> str:
    """Mensaje de texto para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    body_esc = util.escape_xml(body)
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{body_esc}</b>"
        f"</m>"
    )


def group_file_message(to: str, url: str, file_name: str, file_size: int, 
                       caption: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Archivo para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    fid = _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    body_tag = f"<b>{util.escape_xml(caption)}</b>" if caption else "<b/>"
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<file xmlns='file:n' i='{fid}' mi='{mid}' n='{name_esc}' "
        f"url='{url_esc}' s='{file_size}' h=''/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"{body_tag}"
        f"</m>"
    )


def group_image_message(to: str, url: str, file_name: str, file_size: int,
                        width: int, height: int, thumbnail: str = "", 
                        caption: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Imagen para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    fid = _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    tnail = thumbnail if thumbnail else "U6688O?Hr=xu^-w2sp-;,^VZnm-;_3xHMyt5"
    body_tag = f"<b>{util.escape_xml(caption)}</b>" if caption else "<b/>"
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<image xmlns='image:n' i='{fid}' mi='{mid}' url='{url_esc}' "
        f"n='{name_esc}' s='{file_size}' h='' w='{width}' he='{height}' "
        f"tnail='{tnail}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"{body_tag}"
        f"</m>"
    )


def group_video_message(to: str, url: str, video_id: str, file_name: str, 
                        file_size: int, duration: int, width: int, height: int, 
                        thumbnail: str, caption: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Video para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    body_tag = f"<b>{util.escape_xml(caption)}</b>" if caption else "<b/>"
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<video xmlns='video:n' i='{video_id}' mi='{mid}' url='{url_esc}' "
        f"s='{file_size}' h='' d='{duration}' n='{name_esc}' "
        f"w='{width}' he='{height}' tnail='{thumbnail}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"{body_tag}"
        f"</m>"
    )


def group_sticker_message(to: str, sticker_id: str, sticker_name: str, 
                          sticker_pack: str, sticker_hash: str, 
                          msg_id: str = "", reply_to: str = "",
                    sticker_url: str = "", sticker_size: int = 0, sticker_json: str = "") -> str:
    """Sticker para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(sticker_name)
    pack_esc = util.escape_xml(sticker_pack)
    hash_esc = util.escape_xml(sticker_hash)
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<sticker xmlns='sticker:n' i='{sticker_id}' mi='{mid}' "
        f"n='{name_esc}' f='{pack_esc}' url='{util.escape_xml(sticker_url)}' s='{int(sticker_size)}' h='{hash_esc}' json='{util.escape_xml(sticker_json)}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_contact_message(to: str, contact_id: str, contact_name: str, 
                          contact_phone: str, msg_id: str = "", reply_to: str = "") -> str:
    """Contacto para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    name_esc = util.escape_xml(contact_name)
    phone_esc = util.escape_xml(contact_phone)
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<contact xmlns='contact:n' i='{contact_id}' mi='{mid}' "
        f"n='{name_esc}' num='{phone_esc}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_edit_message(to: str, new_body: str, original_msg_id: str, 
                       edit_id: str = "", reply_to: str = "") -> str:
    """Editar mensaje en grupo."""
    eid = edit_id or _generate_msg_id()
    body_esc = util.escape_xml(new_body)
    
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{original_msg_id}' xmlns='jc'>"
        f"<edited xmlns='edited:n' i='{eid}' mi='{original_msg_id}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b>{body_esc}</b>"
        f"</m>"
    )


def group_delete_message(to: str, message_id: str, msg_id: str = "", body: str = "", media_xml: str = "", reply_to: str = "") -> str:
    """Eliminar mensaje en grupo."""
    mid = msg_id or message_id
    did = _generate_msg_id()
    body_xml = f"<b>{util.escape_xml(body)}</b>" if body or not media_xml else "<b/>"
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"{media_xml}"
        f"<deleted xmlns='deleted:n' i='{did}' mi='{message_id}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"{body_xml}"
        f"</m>"
    )


def group_location_message(to: str, lat: float, lon: float, zoom: float = 11.0, text: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con ubicación adjunta para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    lid = _generate_msg_id()
    text_esc = util.escape_xml(text)
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<location xmlns='location:n' i='{lid}' mi='{mid}' lat='{lat}' lon='{lon}' z='{zoom}' t='{text_esc}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_event_message(to: str, event_id: str, title: str, start: int, end: int, all_day: bool, ics_data: str, msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con evento/calendario adjunto para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    eid = event_id or _generate_msg_id()
    ad_str = "true" if all_day else "false"
    title_esc = util.escape_xml(title)
    ics_esc = util.escape_xml(ics_data)
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<event xmlns='event:n' i='{eid}' mi='{mid}' ti='{title_esc}' s='{start}' e='{end}' ad='{ad_str}'>"
        f"<ics>{ics_esc}</ics>"
        f"</event>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_update_name(to: str, name: str, msg_id: str = "") -> str:
    """Stanza para actualizar el nombre del grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    v_hash = _generate_msg_id()
    name_esc = util.escape_xml(name)
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<x xmlns='x10'><v>{v_hash}</v><g4>{name_esc}</g4></x>"
        f"</m>"
    )


def group_update_subject(to: str, subject: str, msg_id: str = "") -> str:
    """Stanza para actualizar el asunto/descripción del grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    v_hash = _generate_msg_id()
    subject_esc = util.escape_xml(subject)
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<x xmlns='x10'><v>{v_hash}</v><subject>{subject_esc}</subject></x>"
        f"</m>"
    )


def group_update_avatar(to: str, avatar_url: str, msg_id: str = "") -> str:
    """Stanza para actualizar el avatar del grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    v_hash = _generate_msg_id()
    url_esc = util.escape_xml(avatar_url)
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<x xmlns='x10'><v>{v_hash}</v><g3>{url_esc}</g3></x>"
        f"</m>"
    )


def group_update_avatar_thumbnail(to: str, thumbnail_url: str, msg_id: str = "") -> str:
    """Stanza para actualizar la miniatura del avatar del grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    v_hash = _generate_msg_id()
    url_esc = util.escape_xml(thumbnail_url)
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<x xmlns='x10'><v>{v_hash}</v><picture_thumbnail_url>{url_esc}</picture_thumbnail_url></x>"
        f"</m>"
    )


def group_leave_iq(to: str, msg_id: str = "") -> str:
    """Stanza IQ para salir formalmente de un grupo (x13)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{to}' t='set' i='{mid}'>"
        f"<query xmlns='x13'/>"
        f"</iq>"
    )


def group_get_link_iq(to: str, msg_id: str = "") -> str:
    """Stanza IQ para solicitar el enlace de invitación de un grupo (x14)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{to}' t='get' i='{mid}'>"
        f"<query xmlns='x14'/>"
        f"</iq>"
    )


def group_set_link_iq(to: str, msg_id: str = "") -> str:
    """Stanza IQ para revocar y generar un nuevo enlace de invitación (x14)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{to}' t='set' i='{mid}'>"
        f"<query xmlns='x14'/>"
        f"</iq>"
    )


def group_get_members_iq(to: str, msg_id: str = "") -> str:
    """Stanza IQ para solicitar la lista de miembros de un grupo (x11)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{to}' t='get' i='{mid}'>"
        f"<query xmlns='x11'/>"
        f"</iq>"
    )


def group_set_members_iq(to: str, affiliations: dict[str, str], msg_id: str = "") -> str:
    """
    Stanza IQ para modificar roles, añadir o expulsar miembros (x11).
    """
    mid = msg_id or _generate_msg_id()
    users_xml = ""
    for phone, role in affiliations.items():
        user_jid = f"{phone}@im.todus.cu"
        users_xml += f"<user affiliation='{role}'>{user_jid}</user>"
    return (
        f"<iq o='{to}' t='set' i='{mid}'>"
        f"<query xmlns='x11'>{users_xml}</query>"
        f"</iq>"
    )


def group_voice_message(to: str, url: str, voice_id: str, file_size: int, duration: int, wave_sample: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con nota de voz para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    vid = voice_id or _generate_msg_id()
    url_esc = util.escape_xml(url)
    ws_esc = util.escape_xml(wave_sample)
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<voice xmlns='voice:n' i='{vid}' mi='{mid}' url='{url_esc}' s='{file_size}' h='' d='{duration}' ws='{ws_esc}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_audio_message(to: str, url: str, audio_id: str, file_name: str, file_size: int, duration: int, msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con audio para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    aid = audio_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<audio xmlns='audio:n' i='{aid}' mi='{mid}' url='{url_esc}' s='{file_size}' h='' d='{duration}' n='{name_esc}'/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_gif_message(to: str, url: str, gif_id: str, file_name: str, file_size: int, width: int = 0, height: int = 0, thumbnail: str = "", msg_id: str = "", reply_to: str = "") -> str:
    """Stanza con GIF para grupo MUC Light."""
    mid = msg_id or _generate_msg_id()
    gid = gif_id or _generate_msg_id()
    name_esc = util.escape_xml(file_name)
    url_esc = util.escape_xml(url)
    tnail = util.escape_xml(thumbnail) if thumbnail else ""
    reply_xml = reply_element(to, reply_to, 'gc')
    wh_attrs = ""
    if width > 0:
        wh_attrs += f" w='{width}'"
    if height > 0:
        wh_attrs += f" he='{height}'"
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<gif xmlns='gif:n' i='{gid}' mi='{mid}' url='{url_esc}' n='{name_esc}' s='{file_size}' h='' tnail='{tnail}'{wh_attrs}/>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<b/>"
        f"</m>"
    )


def group_forward_message(to: str, original_from: str, original_id: str, msg_id: str = "", reply_to: str = "") -> str:
    """Stanza para reenviar un mensaje en grupo."""
    mid = msg_id or _generate_msg_id()
    rid = _generate_msg_id()
    reply_xml = reply_element(to, reply_to, 'gc')
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"{reply_xml}"
        f"<resend xmlns='resend:n' i='{rid}' mi='{original_id}' uowner='{original_from}'/>"
        f"<b/>"
        f"</m>"
    )


def group_deleted_owner_message(to: str, message_id: str, msg_id: str = "") -> str:
    """Stanza para eliminar un mensaje propio en grupo."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<m o='{to}' t='gc' i='{mid}' xmlns='jc'>"
        f"<k xmlns='x8'/>"
        f"<deletedowner xmlns='deletedowner:n' mi='{message_id}'/>"
        f"<b/>"
        f"</m>"
    )


def _muc_jid(group_id: str) -> str:
    """Normaliza un id/JID de grupo a ``id@muclight.im.todus.cu``."""
    if not group_id:
        return ""
    return group_id if "@" in group_id else f"{group_id}@muclight.im.todus.cu"


def _user_jid(user: str) -> str:
    return user if "@" in user else f"{util.normalize_phone(user)}@im.todus.cu"


def group_info_by_id_iq(group_id: str, msg_id: str = "") -> str:
    """IQ para obtener información de un grupo por su ID (``td:g:info_by_id``).

    La respuesta trae ``<query info='BASE64(JSON)'/>``.
    """
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{_muc_jid(group_id)}' t='get' i='{mid}'>"
        f"<query xmlns='td:g:info_by_id'/>"
        f"</iq>"
    )


def group_info_by_link_iq(invite_link: str, msg_id: str = "") -> str:
    """IQ para obtener información de un grupo por su enlace (``td:g:info_by_link``).

    ``invite_link`` puede ser el enlace completo o solo el ``share_id``.
    """
    mid = msg_id or _generate_msg_id()
    share_id = invite_link.rstrip("/").rsplit("/", 1)[-1] if invite_link else ""
    return (
        f"<iq o='muclight.im.todus.cu' t='get' i='{mid}'>"
        f"<query xmlns='td:g:info_by_link' share_id='{util.escape_xml(share_id)}'/>"
        f"</iq>"
    )


def group_list_paginated_iq(limit: int = 20, offset: int = 0, msg_id: str = "") -> str:
    """IQ para obtener la lista paginada de grupos (``todus:muclight:my_mucs:2``)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='muclight.im.todus.cu' t='get' i='{mid}'>"
        f"<query xmlns='todus:muclight:my_mucs:2' limit='{limit}' offset='{offset}'/>"
        f"</iq>"
    )


def group_promote_admin_iq(to: str, user_phone: str, msg_id: str = "") -> str:
    """IQ para promover a un miembro a administrador (``td:g:promote``)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{_muc_jid(to)}' t='set' i='{mid}'>"
        f"<query xmlns='td:g:promote' occupant='{_user_jid(user_phone)}'/>"
        f"</iq>"
    )


def group_demote_admin_iq(to: str, user_phone: str, msg_id: str = "") -> str:
    """IQ para degradar un administrador a miembro (``td:g:demote``)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{_muc_jid(to)}' t='set' i='{mid}'>"
        f"<query xmlns='td:g:demote' admin='{_user_jid(user_phone)}'/>"
        f"</iq>"
    )


def group_create_iq(name: str, members: list[str] | None = None, subject: str = "",
                    custom_configs: dict | None = None, group_id: str = "", msg_id: str = "") -> str:
    """IQ para crear un grupo MUC Light (``x16``, ``CreateGroupIQ``).

    Args:
        name: nombre del grupo (``roomname``).
        members: teléfonos/JIDs de los miembros iniciales (afiliación ``member``).
        subject: descripción del grupo.
        custom_configs: configuraciones extra (``picture``, ``picture_thumbnail_url``, ...).
        group_id: id/JID del grupo a crear; si se omite se genera uno aleatorio.
    """
    import uuid
    mid = msg_id or _generate_msg_id()
    gjid = _muc_jid(group_id or uuid.uuid4().hex)
    conf = f"<roomname>{util.escape_xml(name)}</roomname>"
    if subject:
        conf += f"<subject>{util.escape_xml(subject)}</subject>"
    for key, value in (custom_configs or {}).items():
        conf += f"<{key}>{util.escape_xml(value)}</{key}>"
    occ = ""
    if members:
        occ = "<occupants>" + "".join(
            f"<user affiliation='member'>{_user_jid(m)}</user>" for m in members
        ) + "</occupants>"
    return (
        f"<iq o='{gjid}' t='set' i='{mid}'>"
        f"<query xmlns='x16'><configuration>{conf}</configuration>{occ}</query>"
        f"</iq>"
    )


def group_change_config_iq(to: str, name: str = "", subject: str = "", custom_configs: dict | None = None,
                           msg_id: str = "") -> str:
    """IQ para cambiar nombre, descripción, foto, etc. del grupo (``x10`` set)."""
    mid = msg_id or _generate_msg_id()
    conf = ""
    if name:
        conf += f"<roomname>{util.escape_xml(name)}</roomname>"
    if subject:
        conf += f"<subject>{util.escape_xml(subject)}</subject>"
    for key, value in (custom_configs or {}).items():
        conf += f"<{key}>{util.escape_xml(value)}</{key}>"
    return (
        f"<iq o='{_muc_jid(to)}' t='set' i='{mid}'>"
        f"<query xmlns='x10'>{conf}</query>"
        f"</iq>"
    )


def group_add_members_iq(to: str, members: list[str], msg_id: str = "") -> str:
    """IQ para añadir miembros a un grupo (``td:g:add_occupant``)."""
    mid = msg_id or _generate_msg_id()
    occupants = ",".join(_user_jid(m) for m in members)
    return (
        f"<iq o='{_muc_jid(to)}' t='set' i='{mid}'>"
        f"<query xmlns='td:g:add_occupant' new_occupants='{occupants}'/>"
        f"</iq>"
    )


def group_expel_member_iq(to: str, user_phone: str, msg_id: str = "") -> str:
    """IQ para expulsar a un miembro (``x11`` con afiliación ``none``)."""
    mid = msg_id or _generate_msg_id()
    return (
        f"<iq o='{_muc_jid(to)}' t='set' i='{mid}'>"
        f"<query xmlns='x11'><user affiliation='none'>{_user_jid(user_phone)}</user></query>"
        f"</iq>"
    )


def group_join_by_link_iq(link: str, msg_id: str = "") -> str:
    """IQ para unirse a un grupo mediante enlace (``td:g:join``)."""
    mid = msg_id or _generate_msg_id()
    share_id = link.rstrip("/").rsplit("/", 1)[-1] if link else ""
    return (
        f"<iq o='{share_id}@muclight.im.todus.cu' t='set' i='{mid}'>"
        f"<query xmlns='td:g:join'><link>{util.escape_xml(share_id)}</link></query>"
        f"</iq>"
    )


# --- Tipos adicionales para grupos (mismo formato que en privado, t='gc') ---

def group_button_message(to: str, text: str, buttons: list[dict], msg_id: str = "", reply_to="") -> str:
    """Mensaje con botones interactivos para grupo."""
    from .private import button_message
    return button_message(_muc_jid(to), text, buttons, msg_id=msg_id, reply_to=reply_to, msg_type="gc")


def group_link_message(to: str, body: str, url: str, title: str = "", description: str = "", img: str = "",
                       site_name: str = "", msg_id: str = "", reply_to="") -> str:
    """Texto con previsualización de enlace para grupo."""
    from .private import link_message
    return link_message(_muc_jid(to), body, url, title=title, description=description, img=img,
                        site_name=site_name, msg_id=msg_id, reply_to=reply_to, msg_type="gc")


def group_image_message_simple(to: str, url: str, file_name: str, file_size: int, msg_id: str = "", reply_to="") -> str:
    """Imagen sin metadatos para grupo."""
    from .private import image_message_simple
    return image_message_simple(_muc_jid(to), url, file_name, file_size, msg_id=msg_id, reply_to=reply_to, msg_type="gc")


def group_chunked_messages(to: str, body: str, msg_id: str = "", reply_to="") -> list[str]:
    """Texto largo dividido en fragmentos para grupo."""
    from .private import chunked_messages
    return chunked_messages(_muc_jid(to), body, msg_id=msg_id, reply_to=reply_to, msg_type="gc")


def group_call_message(to: str, state: str, call_id: str, msg_id: str = "", body: str = "") -> str:
    """Registro de llamada (``tcall``) en grupo."""
    from .private import call_message
    return call_message(_muc_jid(to), state, call_id, msg_id=msg_id, msg_type="gc", body=body)
