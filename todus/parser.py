"""Parser de stanzas XMPP/ToDus compatible con shorthands oficiales.

Formatos verificados contra la app oficial (cu.todus.android v30102):
  * Atributos abreviados: ``o``=to, ``f``=from, ``i``=id, ``t``=type.
  * Marcadores (``x8``): ``rd``=recibido, ``dd``=mostrado/leído, ``ak``=acknowledged, ``k``=markable.
  * Estados de chat (``uc1``): ``csa`` activo, ``csc`` escribiendo, ``csp`` pausa, ``csi`` inactivo, ``csg`` se fue.
  * Respuestas: XEP-0297 ``<forwarded xmlns='urn:xmpp:forward:0'>`` con el ``<m>`` original dentro.
"""

import json
import re
import xml.etree.ElementTree as ET
from . import util


def _attr(stanza: str, name: str) -> str:
    """Extrae atributo de stanza. Soporta comillas simples y dobles."""
    for quote in ("'", '"'):
        pattern = rf"(?<![\w:-]){re.escape(name)}={quote}([^{quote}]*){quote}"
        match = re.search(pattern, stanza)
        if match:
            return match.group(1)
    return ""


def _int(value, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _tag(stanza: str, name: str) -> str:
    """Devuelve el tag de apertura ``<name ...>`` (o auto-cerrado) o ``""``."""
    match = re.search(rf"<{re.escape(name)}\b[^>]*>", stanza)
    return match.group(0) if match else ""


def _all_tags(stanza: str, name: str) -> list[str]:
    return re.findall(rf"<{re.escape(name)}\b[^>]*>", stanza)


_TAG_RE = re.compile(r"<(/?)([A-Za-z_][\w:.\-]*)((?:[^>'\"]|'[^']*'|\"[^\"]*\")*?)(/?)>")


def _split_forwarded(stanza: str) -> tuple[str, str]:
    """Separa el bloque ``<forwarded>`` (cita/respuesta) del resto del mensaje."""
    start = stanza.find("<forwarded")
    if start < 0:
        return stanza, ""
    depth = 0
    for match in _TAG_RE.finditer(stanza, start):
        closing, name, _, selfclose = match.groups()
        if name != "forwarded":
            continue
        if selfclose:
            if depth == 0:
                end = match.end()
                return stanza[:start] + stanza[end:], stanza[start:end]
            continue
        if closing:
            depth -= 1
            if depth == 0:
                end = match.end()
                return stanza[:start] + stanza[end:], stanza[start:end]
        else:
            depth += 1
    return stanza, ""


def element_to_dict(xml_str: str) -> dict:
    """Convierte un fragmento XML en ``{"tag", "attrs", "text", "children"}`` (sin namespaces)."""
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError:
        try:
            root = ET.fromstring(re.sub(r"\s+xmlns:\w+='[^']*'|\s+xmlns:\w+=\"[^\"]*\"", "", xml_str)
                                 .replace("stream:", ""))
        except ET.ParseError:
            return {}

    def conv(el) -> dict:
        tag = el.tag.split("}", 1)[-1]
        return {
            "tag": tag,
            "ns": el.tag[1:].split("}", 1)[0] if el.tag.startswith("{") else "",
            "attrs": {k.split("}", 1)[-1]: v for k, v in el.attrib.items()},
            "text": (el.text or "").strip(),
            "children": [conv(c) for c in el],
        }

    return conv(root)


def _parse_reply(forwarded_xml: str) -> dict:
    """Parsea el mensaje citado dentro de ``<forwarded>``."""
    if not forwarded_xml:
        return {}
    inner = re.search(r"<m\b.*</m>", forwarded_xml, re.DOTALL)
    delay = _tag(forwarded_xml, "delay")
    if not inner:
        return {"stamp": _attr(delay, "stamp")} if delay else {}
    inner_parsed = parse_todus_message(inner.group(0))
    m_tag = _tag(inner.group(0), "m")
    return {
        "id": _attr(m_tag, "i") or _attr(m_tag, "id"),
        "from": _attr(m_tag, "f") or _attr(m_tag, "from"),
        "to": _attr(m_tag, "o") or _attr(m_tag, "to"),
        "body": inner_parsed.get("body", ""),
        "stamp": _attr(delay, "stamp"),
        "message": inner_parsed,
    }


def _parse_group_config(stanza: str) -> dict:
    """Cambios de configuración de grupo (``<x xmlns='x10'>``) con nombres oficiales."""
    match = re.search(r"<x\s+xmlns=['\"]x10['\"]\s*>(.*?)</x>", stanza, re.DOTALL)
    if not match:
        return {}
    names = {"g4": "roomname", "g3": "picture", "g2": "pinned_msg", "g1": "display_lines", "v": "version"}
    result = {}
    for child in re.finditer(r"<([\w\-]+)>(.*?)</\1>", match.group(1), re.DOTALL):
        key = names.get(child.group(1), child.group(1))
        result[key.replace("-", "_")] = util.unescape_xml(child.group(2))
    return result


def _parse_group_affiliations(stanza: str) -> dict:
    """Cambios de afiliación de grupo (``<x xmlns='x11'>``)."""
    match = re.search(r"<x\s+xmlns=['\"]x11['\"]\s*>(.*?)</x>", stanza, re.DOTALL)
    if not match:
        return {}
    body = match.group(1)
    users = {}
    for user in re.finditer(r"<user\s+affiliation=['\"]([^'\"]*)['\"]\s*>([^<]*)</user>", body):
        users[user.group(2).strip()] = user.group(1)
    version = re.search(r"<version>([^<]*)</version>", body)
    prev = re.search(r"<prev-version>([^<]*)</prev-version>", body)
    return {
        "affiliations": users,
        "version": version.group(1) if version else "",
        "prev_version": prev.group(1) if prev else "",
    }


def parse_todus_message(stanza: str) -> dict:
    """Parsea stanza <m> de ToDus soportando shorthands (f, o, i, t)."""
    # Extraer tag de apertura <m ...> para leer atributos propios del mensaje
    m_open_match = re.search(r"<m\b[^>]*>", stanza)
    m_tag = m_open_match.group(0) if m_open_match else ""

    # Separar la cita (respuesta) para que su contenido no se mezcle con el mensaje
    full_stanza = stanza
    stanza, forwarded_xml = _split_forwarded(stanza)

    result = {
        "from": _attr(m_tag, "f") or _attr(m_tag, "from"),
        "to": _attr(m_tag, "o") or _attr(m_tag, "to"),
        "id": _attr(m_tag, "i") or _attr(m_tag, "id"),
        "type": _attr(m_tag, "t") or _attr(m_tag, "type"),
        "original_id": _attr(m_tag, "mi"),
        "body": "",
        "url": "",
        "file_name": "",
        "file_size": 0,
        "file_id": "",
        "file_hash": "",
        "message_file_id": "",
        "contact_id": "",
        "contact_name": "",
        "contact_phone": "",
        "sticker_id": "",
        "sticker_name": "",
        "sticker_pack": "",
        "sticker_hash": "",
        "sticker_url": "",
        "sticker_json": "",
        "video_id": "",
        "video_url": "",
        "video_name": "",
        "video_size": 0,
        "video_duration": 0,
        "video_width": 0,
        "video_height": 0,
        "video_thumbnail": "",
        "audio_id": "",
        "audio_url": "",
        "audio_name": "",
        "audio_size": 0,
        "audio_duration": 0,
        "voice_id": "",
        "voice_url": "",
        "voice_size": 0,
        "voice_duration": 0,
        "voice_wave_sample": "",
        "gif_id": "",
        "gif_url": "",
        "gif_name": "",
        "gif_size": 0,
        "gif_width": 0,
        "gif_height": 0,
        "gif_thumbnail": "",
        "image_width": 0,
        "image_height": 0,
        "image_thumbnail": "",
        "has_key": "<k" in stanza,
        "offline_ts": "",
        "delay_stamp": "",
        "edited": "",
        "edited_message_id": "",
        "deleted": "",
        "deleted_owner": "",
        "forward_from": "",
        "forward_id": "",
        "chunk_msg": "",
        "chunk_index": 0,
        "chunk_total": 0,
        "refresh_todus_id": "",
        "refresh_user_id": "",
        "chat_state": "",
        "receipt": "",
        "receipt_type": "",
        "markers": [],
        "location_id": "",
        "location_lat": 0.0,
        "location_lon": 0.0,
        "location_zoom": 0.0,
        "location_text": "",
        "event_id": "",
        "event_title": "",
        "event_start": 0,
        "event_end": 0,
        "event_all_day": False,
        "event_ics": "",
        "has_format": False,
        "buttons": [],
        "mentions": [],
        "reaction": {},
        "call": {},
        "link_info": {},
        "stream_video": {},
        "status_existence": {},
        "pub_edited": {},
        "pubs_deleted": {},
        "group_config": {},
        "group_affiliations": {},
        "reply": {},
        "reply_to": "",
        "offline_end": False,
        "channel_publication": {},
        "channel_added": {},
        "raw": full_stanza,
        "is_group": False,
        "group_id": "",
        "sender_phone": "",
    }

    # Detectar si es mensaje de grupo
    msg_type = result["type"]
    result["is_group"] = msg_type == "gc"

    if result["is_group"]:
        # Extraer ID del grupo del JID 'from' o 'to'
        from_jid = result.get("from", "")
        if "@muclight.im.todus.cu" in from_jid:
            parts = from_jid.split("/", 1)
            result["group_id"] = parts[0].split("@")[0] if parts else ""
            if len(parts) > 1:
                result["sender_phone"] = parts[1].split("@")[0]

    # Respuesta / cita (XEP-0297)
    if forwarded_xml:
        result["reply"] = _parse_reply(forwarded_xml)
        result["reply_to"] = result["reply"].get("id", "")
    else:
        # Compatibilidad con el formato antiguo de esta librería
        legacy = _tag(stanza, "reply")
        if legacy:
            result["reply_to"] = _attr(legacy, "mi")
            result["reply"] = {"id": result["reply_to"]}

    # Body
    match = re.search(r"<b>(.*?)</b>", stanza, re.DOTALL)
    if match:
        result["body"] = util.unescape_xml(match.group(1)).strip()
        if "<linkInfo" in stanza:
            result["has_format"] = True

    # Botones interactivos (atributos en cualquier orden)
    for btn_tag in _all_tags(stanza, "button"):
        result["buttons"].append({
            "id": _attr(btn_tag, "i"),
            "text": util.unescape_xml(_attr(btn_tag, "btn_t")),
            "description": util.unescape_xml(_attr(btn_tag, "btn_d")),
            "command": _attr(btn_tag, "btn_cmd"),
            "data": util.unescape_xml(_attr(btn_tag, "btn_msg_c")),
            "size": _attr(btn_tag, "btn_size"),
        })

    # Menciones
    for mention_tag in _all_tags(stanza, "mention"):
        result["mentions"].append({
            "user": _attr(mention_tag, "ui"),
            "offset": _int(_attr(mention_tag, "o")),
            "length": _int(_attr(mention_tag, "l")),
        })

    # URL de archivo (formato antiguo <u>)
    match = re.search(r"<u>(.*?)</u>", stanza, re.DOTALL)
    if match:
        result["url"] = util.unescape_xml(match.group(1)).strip()

    # Archivo adjunto (formato nuevo <file>)
    file_tag = _tag(stanza, "file")
    if file_tag:
        result["file_id"] = _attr(file_tag, "i") or _attr(file_tag, "id")
        result["message_file_id"] = _attr(file_tag, "mi")
        result["file_name"] = util.unescape_xml(_attr(file_tag, "n"))
        result["url"] = util.unescape_xml(_attr(file_tag, "url"))
        result["file_size"] = _int(_attr(file_tag, "s"))
        result["file_hash"] = _attr(file_tag, "h")

    # Imagen adjunta
    image_tag = _tag(stanza, "image")
    if image_tag:
        result["file_id"] = _attr(image_tag, "i") or _attr(image_tag, "id")
        result["message_file_id"] = _attr(image_tag, "mi")
        result["file_name"] = util.unescape_xml(_attr(image_tag, "n")) or "image.jpg"
        result["url"] = util.unescape_xml(_attr(image_tag, "url"))
        result["file_size"] = _int(_attr(image_tag, "s"))
        result["file_hash"] = _attr(image_tag, "h")
        result["image_width"] = _int(_attr(image_tag, "w"))
        result["image_height"] = _int(_attr(image_tag, "he"))
        result["image_thumbnail"] = _attr(image_tag, "tnail")

    # Contacto adjunto
    contact_tag = _tag(stanza, "contact")
    if contact_tag:
        result["contact_id"] = _attr(contact_tag, "i") or _attr(contact_tag, "id")
        result["contact_name"] = util.unescape_xml(_attr(contact_tag, "n"))
        result["contact_phone"] = _attr(contact_tag, "num")
        result["message_file_id"] = _attr(contact_tag, "mi")

    # Sticker adjunto
    sticker_tag = _tag(stanza, "sticker")
    if sticker_tag:
        result["sticker_id"] = _attr(sticker_tag, "i") or _attr(sticker_tag, "id")
        result["sticker_name"] = util.unescape_xml(_attr(sticker_tag, "n"))
        result["sticker_pack"] = util.unescape_xml(_attr(sticker_tag, "f"))
        result["sticker_hash"] = _attr(sticker_tag, "h")
        result["sticker_url"] = util.unescape_xml(_attr(sticker_tag, "url"))
        result["sticker_json"] = util.unescape_xml(_attr(sticker_tag, "json"))
        result["message_file_id"] = _attr(sticker_tag, "mi")

    # Video adjunto
    video_tag = _tag(stanza, "video")
    if video_tag:
        result["video_id"] = _attr(video_tag, "i") or _attr(video_tag, "id")
        result["message_file_id"] = _attr(video_tag, "mi")
        result["video_name"] = util.unescape_xml(_attr(video_tag, "n"))
        result["video_url"] = util.unescape_xml(_attr(video_tag, "url"))
        result["video_size"] = _int(_attr(video_tag, "s"))
        result["video_duration"] = _int(_attr(video_tag, "d"))
        result["video_width"] = _int(_attr(video_tag, "w"))
        result["video_height"] = _int(_attr(video_tag, "he"))
        result["video_thumbnail"] = _attr(video_tag, "tnail")
        result["file_hash"] = _attr(video_tag, "h")

    # Offline timestamp (<todus_offline xmlns='jc' ts='ms'/>)
    offline_tag = _tag(stanza, "todus_offline")
    if offline_tag:
        result["offline_ts"] = _attr(offline_tag, "ts")

    # Delay (XEP-0203) en el propio mensaje
    delay_tag = _tag(stanza, "delay")
    if delay_tag:
        result["delay_stamp"] = _attr(delay_tag, "stamp")

    # Edited
    edited_tag = _tag(stanza, "edited")
    if edited_tag:
        result["edited"] = _attr(edited_tag, "i") or _attr(edited_tag, "id")
        result["edited_message_id"] = _attr(edited_tag, "mi")

    # Deleted
    deleted_tag = _tag(stanza, "deleted")
    if deleted_tag:
        result["deleted"] = _attr(deleted_tag, "mi") or _attr(deleted_tag, "i") or _attr(deleted_tag, "id")

    # Ubicación adjunta
    loc_tag = _tag(stanza, "location")
    if loc_tag:
        result["location_id"] = _attr(loc_tag, "i") or _attr(loc_tag, "id")
        result["message_file_id"] = _attr(loc_tag, "mi")
        result["location_lat"] = _float(_attr(loc_tag, "lat"))
        result["location_lon"] = _float(_attr(loc_tag, "lon"))
        result["location_zoom"] = _float(_attr(loc_tag, "z"))
        result["location_text"] = util.unescape_xml(_attr(loc_tag, "t"))

    # Evento adjunto
    event_tag = _tag(stanza, "event")
    if event_tag:
        result["event_id"] = _attr(event_tag, "i") or _attr(event_tag, "id")
        result["message_file_id"] = _attr(event_tag, "mi")
        result["event_title"] = util.unescape_xml(_attr(event_tag, "ti"))
        result["event_start"] = _int(_attr(event_tag, "s"))
        result["event_end"] = _int(_attr(event_tag, "e"))
        result["event_all_day"] = _attr(event_tag, "ad").lower() == "true"
        ics_match = re.search(r"<ics>(.*?)</ics>", stanza, re.DOTALL)
        if ics_match:
            result["event_ics"] = util.unescape_xml(ics_match.group(1).strip())

    # Estado de chat (namespace uc1)
    cs_match = re.search(r"<(csa|csc|csp|csi|csg)\b[^>]*>", stanza)
    if cs_match:
        result["chat_state"] = {
            "csa": "active", "csc": "composing", "csp": "paused", "csi": "inactive", "csg": "gone",
        }[cs_match.group(1)]

    # Marcadores (rd=recibido, dd=leído, ak=acknowledged)
    marker_names = {"rd": "delivered", "dd": "read", "ak": "acknowledged"}
    for marker in re.finditer(r"<(rd|dd|ak)\b[^>]*>", stanza):
        kind = marker_names[marker.group(1)]
        target = _attr(marker.group(0), "i") or _attr(marker.group(0), "id")
        result["markers"].append({"type": kind, "id": target})
    if result["markers"]:
        # Prioriza 'read' sobre 'delivered' para la clave de compatibilidad
        best = next((m for m in result["markers"] if m["type"] == "read"), result["markers"][0])
        result["receipt"] = best["id"]
        result["receipt_type"] = best["type"]

    # Audio adjunto
    audio_tag = _tag(stanza, "audio")
    if audio_tag:
        result["audio_id"] = _attr(audio_tag, "i") or _attr(audio_tag, "id")
        result["message_file_id"] = _attr(audio_tag, "mi")
        result["audio_url"] = util.unescape_xml(_attr(audio_tag, "url"))
        result["audio_name"] = util.unescape_xml(_attr(audio_tag, "n"))
        result["audio_size"] = _int(_attr(audio_tag, "s"))
        result["audio_duration"] = _int(_attr(audio_tag, "d"))
        result["file_hash"] = _attr(audio_tag, "h")

    # Voice adjunto
    voice_tag = _tag(stanza, "voice")
    if voice_tag:
        result["voice_id"] = _attr(voice_tag, "i") or _attr(voice_tag, "id")
        result["message_file_id"] = _attr(voice_tag, "mi")
        result["voice_url"] = util.unescape_xml(_attr(voice_tag, "url"))
        result["voice_size"] = _int(_attr(voice_tag, "s"))
        result["voice_duration"] = _int(_attr(voice_tag, "d"))
        result["voice_wave_sample"] = _attr(voice_tag, "ws")
        result["file_hash"] = _attr(voice_tag, "h")

    # GIF adjunto
    gif_tag = _tag(stanza, "gif")
    if gif_tag:
        result["gif_id"] = _attr(gif_tag, "i") or _attr(gif_tag, "id")
        result["message_file_id"] = _attr(gif_tag, "mi")
        result["gif_url"] = util.unescape_xml(_attr(gif_tag, "url"))
        result["gif_name"] = util.unescape_xml(_attr(gif_tag, "n"))
        result["gif_size"] = _int(_attr(gif_tag, "s"))
        result["gif_width"] = _int(_attr(gif_tag, "w"))
        result["gif_height"] = _int(_attr(gif_tag, "he"))
        result["gif_thumbnail"] = _attr(gif_tag, "tnail")
        result["file_hash"] = _attr(gif_tag, "h")

    # Resend/Forward (reenvío)
    resend_tag = _tag(stanza, "resend")
    if resend_tag:
        result["forward_id"] = _attr(resend_tag, "mi") or _attr(resend_tag, "i") or _attr(resend_tag, "id")
        result["forward_from"] = _attr(resend_tag, "uowner")
        result["message_file_id"] = _attr(resend_tag, "mi")

    # Deleted owner
    deletedowner_tag = _tag(stanza, "deletedowner")
    if deletedowner_tag:
        result["deleted_owner"] = _attr(deletedowner_tag, "mi")

    # Chunk (fragmento de mensaje largo); el atributo oficial es msgId
    chunk_tag = _tag(stanza, "chunk")
    if chunk_tag:
        result["chunk_msg"] = _attr(chunk_tag, "msgId") or _attr(chunk_tag, "msg")
        result["chunk_index"] = _int(_attr(chunk_tag, "index"))
        result["chunk_total"] = _int(_attr(chunk_tag, "total"))

    # Refresh ToDus ID
    refresh_tag = _tag(stanza, "refresht")
    if refresh_tag:
        result["refresh_todus_id"] = _attr(refresh_tag, "todus_id")
        result["refresh_user_id"] = _attr(refresh_tag, "user_id")

    # Reacción
    reaction_tag = _tag(stanza, "reaction")
    if reaction_tag:
        result["reaction"] = {
            "id": _attr(reaction_tag, "i"),
            "message_id": _attr(reaction_tag, "mi"),
            "target_id": _attr(reaction_tag, "mir"),
            "emoji": util.unescape_xml(_attr(reaction_tag, "rc")),
            "created_at": _int(_attr(reaction_tag, "ca")),
        }

    # Registro de llamada
    call_tag = _tag(stanza, "tcall")
    if call_tag:
        result["call"] = {
            "id": _attr(call_tag, "i"),
            "message_id": _attr(call_tag, "mi"),
            "state": _attr(call_tag, "st"),
            "call_id": _attr(call_tag, "cid"),
        }

    # Previsualización de enlace
    link_tag = _tag(stanza, "linkInfo")
    if link_tag:
        entity_raw = util.unescape_xml(_attr(link_tag, "ent"))
        try:
            entity = json.loads(entity_raw) if entity_raw else {}
        except ValueError:
            entity = {"raw": entity_raw}
        result["link_info"] = {
            "id": _attr(link_tag, "i"),
            "message_id": _attr(link_tag, "mi"),
            "downloaded": _attr(link_tag, "down").lower() == "true",
            "entity": entity,
        }

    # Video en streaming procesado
    sv_tag = _tag(stanza, "streamvideo")
    if sv_tag:
        result["stream_video"] = {
            "get_url": util.unescape_xml(_attr(sv_tag, "gu")),
            "stream_url": util.unescape_xml(_attr(sv_tag, "su")),
            "download_url": util.unescape_xml(_attr(sv_tag, "du")),
            "error": _attr(sv_tag, "ec"),
        }

    # Existencia de estado (stories)
    se_tag = _tag(stanza, "statusexistence")
    if se_tag:
        result["status_existence"] = {
            "status_id": _attr(se_tag, "si"),
            "created_at": _int(_attr(se_tag, "ca")),
            "deleted": _attr(se_tag, "isdel") in ("1", "true"),
        }

    # Publicaciones de canal editadas / borradas
    pe_tag = _tag(stanza, "pubedited")
    if pe_tag:
        result["pub_edited"] = {"pub_id": _attr(pe_tag, "pub_id"), "channel_id": _attr(pe_tag, "ch_id")}
    pd_tag = _tag(stanza, "pubsdeleted")
    if pd_tag:
        ids = _attr(pd_tag, "pubs_id")
        result["pubs_deleted"] = {
            "channel_id": _attr(pd_tag, "ch_id"),
            "pub_ids": [x for x in ids.split(",") if x],
        }

    # Fin de la entrega de mensajes offline (<todus_end_offline xmlns='jc'/>)
    if "<todus_end_offline" in stanza:
        result["offline_end"] = True

    # Notificación "te añadieron a un canal" (extensión con xmlns='todus:ch:added')
    added = re.search(r"<([\w:-]+)\b[^>]*xmlns=['\"]todus:ch:added['\"][^>]*>", stanza)
    if added:
        tag = added.group(0)
        attrs = {k: util.unescape_xml(v) for k, _, v in re.findall(r"([\w:\-]+)=(['\"])(.*?)\2", tag) if k != "xmlns"}
        result["channel_added"] = dict(attrs, channel=result["from"].split("/")[0])

    # Publicación de canal en tiempo real (mensaje sin cuerpo cuya extensión trae 'publ')
    if not result["body"]:
        publ_tag = re.search(r"<[\w:-]+\b[^>]*\bpubl=['\"]([^'\"]+)['\"][^>]*>", stanza)
        if publ_tag:
            publ = publ_tag.group(1)
            decoded = util.b64_decode_app(publ)
            try:
                data = json.loads(decoded)
            except ValueError:
                data = decoded
            result["channel_publication"] = {
                "id": result["id"],
                "channel": result["from"].split("/")[0],
                "publ": publ,
                "data": data,
            }

    # Eventos de grupo (MUC Light): configuración y afiliaciones
    if "xmlns='x10'" in stanza or 'xmlns="x10"' in stanza:
        result["group_config"] = _parse_group_config(stanza)
    if "xmlns='x11'" in stanza or 'xmlns="x11"' in stanza:
        result["group_affiliations"] = _parse_group_affiliations(stanza)

    return result


def parse_presence(stanza: str) -> dict:
    """Parsea stanza <p> de presencia."""
    p_tag = _tag(stanza, "p")
    result = {
        "from": _attr(p_tag, "f") or _attr(p_tag, "from"),
        "to": _attr(p_tag, "o") or _attr(p_tag, "to"),
        "id": _attr(p_tag, "i") or _attr(p_tag, "id"),
        "type": _attr(p_tag, "type") or _attr(p_tag, "t") or "available",
        "status": "",
        "show": "",
        "priority": "",
        "raw": stanza,
    }

    match = re.search(r"<status>(.*?)</status>", stanza, re.DOTALL)
    if match:
        result["status"] = util.unescape_xml(match.group(1))

    match = re.search(r"<show>(.*?)</show>", stanza, re.DOTALL)
    if match:
        result["show"] = match.group(1)

    match = re.search(r"<priority>(-?\d+)</priority>", stanza)
    if match:
        result["priority"] = int(match.group(1))

    return result


def parse_iq(stanza: str) -> dict:
    """Parsea stanza IQ.

    Además de las claves de siempre, devuelve:
      * ``query_ns``: namespace del ``<query>``.
      * ``query_attr``: dict con los atributos del ``<query>``.
      * ``items``: lista de hijos del ``<query>`` (``{"tag", "attrs", "text", "children"}``).
      * ``error_code`` / ``error_text`` para errores ToDus (``todus:error``).
    """
    iq_tag = _tag(stanza, "iq")
    result = {
        "from": _attr(iq_tag, "f") or _attr(iq_tag, "from"),
        "to": _attr(iq_tag, "o") or _attr(iq_tag, "to"),
        "id": _attr(iq_tag, "i") or _attr(iq_tag, "id"),
        "type": _attr(iq_tag, "t") or _attr(iq_tag, "type"),
        "error": "",
        "error_code": "",
        "error_text": "",
        "query_ns": "",
        "query_attr": {},
        "items": [],
        "raw": stanza,
    }

    if "<error" in stanza:
        match = re.search(r"<error[^>]*>(.*?)</error>", stanza, re.DOTALL)
        if match:
            result["error"] = match.group(1)
        err_tag = _tag(stanza, "error")
        result["error_code"] = _attr(err_tag, "cn") or _attr(err_tag, "code")
        result["error_text"] = util.unescape_xml(_attr(err_tag, "m"))
        if not result["error_text"]:
            text_match = re.search(r"<text[^>]*>(.*?)</text>", stanza, re.DOTALL)
            if text_match:
                result["error_text"] = util.unescape_xml(text_match.group(1))

    # Extraer query interno si existe (útil para canales)
    query_tag = _tag(stanza, "query")
    if query_tag:
        attrs_raw = re.sub(r"^<query", "", query_tag)
        attrs_raw = attrs_raw[:-2] if attrs_raw.endswith("/>") else attrs_raw[:-1]
        result["query_attrs"] = attrs_raw
        result["query_ns"] = _attr(query_tag, "xmlns")
        result["query_attr"] = {
            key: util.unescape_xml(value)
            for key, _, value in re.findall(r"([\w:\-]+)=(['\"])(.*?)\2", attrs_raw)
            if key != "xmlns"
        }
        start = stanza.find(query_tag)
        end = stanza.rfind("</query>")
        if not query_tag.endswith("/>") and start >= 0 and end > start:
            result["query"] = stanza[start + len(query_tag):end]
            tree = element_to_dict(stanza[start:end + len("</query>")])
            result["items"] = tree.get("children", [])
            result["query_text"] = tree.get("text", "")

    # Upload URLs
    if _attr(stanza, "put"):
        result["upload_url"] = util.unescape_xml(_attr(stanza, "put"))
        result["download_url"] = util.unescape_xml(_attr(stanza, "get"))

    # Download URL
    if _attr(stanza, "du"):
        result["real_url"] = util.unescape_xml(_attr(stanza, "du"))

    return result


def parse_tdack(stanza: str) -> dict:
    """Parsea stanza <tdack> de ToDus (acknowledgment)."""
    return {
        "type": "tdack",
        "message_id": _attr(stanza, "mi"),
        "owner": _attr(stanza, "o"),
        "raw": stanza,
    }


def parse_sm(stanza: str) -> dict:
    """Parsea elementos de Stream Management (``r``/``a`` en namespace ``x7``)."""
    name = re.match(r"<(\w+)", stanza)
    kind = name.group(1) if name else ""
    return {"type": "sm_request" if kind == "r" else "sm_ack", "h": _attr(stanza, "h"), "raw": stanza}


_TOP_LEVEL = {"m": parse_todus_message, "p": parse_presence, "iq": parse_iq, "tdack": parse_tdack}


def _iter_top_level(buffer: str):
    """Recorre el buffer devolviendo ``(start, end, name, xml)`` de elementos completos de nivel superior.

    Respeta el anidamiento (p. ej. ``<m>`` dentro de ``<forwarded>``) y omite el
    encabezado ``<stream:stream>``, que nunca se cierra hasta el final.
    """
    depth = 0
    start = -1
    top_name = ""
    for match in _TAG_RE.finditer(buffer):
        closing, name, _, selfclose = match.groups()
        if name.startswith("stream:stream") or name == "stream:stream":
            continue
        if depth == 0:
            if closing:
                continue
            if selfclose:
                yield match.start(), match.end(), name, match.group(0)
                continue
            depth = 1
            start = match.start()
            top_name = name
            continue
        if selfclose:
            continue
        if closing:
            depth -= 1
            if depth == 0:
                yield start, match.end(), top_name, buffer[start:match.end()]
        else:
            depth += 1


def extract_all_stanzas(xml: str) -> dict:
    """Extrae todas las stanzas de un chunk XML."""
    result = {"messages": [], "presences": [], "iqs": [], "tdacks": [], "streams": [], "unknown": []}
    result["streams"] = re.findall(r"<\?xml[^?]*\?><stream:stream[^>]*/?>", xml)
    for _, _, name, piece in _iter_top_level(xml):
        key = {"m": "messages", "p": "presences", "iq": "iqs", "tdack": "tdacks"}.get(name)
        if key:
            result[key].append(piece)
        elif not name.startswith("?"):
            result["unknown"].append(piece)
    return result


class IncrementalParser:
    """Parser incremental que maneja stanzas fragmentadas por TCP y anidadas."""

    def __init__(self):
        self._buffer = ""

    def feed(self, chunk: str) -> list[dict]:
        """Alimenta con nuevo chunk y retorna stanzas completas parseadas."""
        if not chunk:
            return []

        self._buffer += chunk
        stanzas = []
        last_end = 0
        for start, end, name, piece in _iter_top_level(self._buffer):
            last_end = end
            if name in _TOP_LEVEL:
                try:
                    stanzas.append(_TOP_LEVEL[name](piece))
                except Exception:
                    pass
            elif name in ("r", "a") and "x7" in piece:
                stanzas.append(parse_sm(piece))

        if last_end > 0:
            self._buffer = self._buffer[last_end:]

        # Evitar crecimiento infinito de basura no-XML
        if len(self._buffer) > 2_000_000 or (len(self._buffer) > 20000 and "<" not in self._buffer):
            if "<" not in self._buffer:
                self._buffer = ""
            else:
                last_tag = self._buffer.rfind("<")
                if last_tag > 0:
                    self._buffer = self._buffer[last_tag:]

        return stanzas

    def reset(self):
        """Limpia el buffer."""
        self._buffer = ""


# ---------------------------------------------------------------------------
# Decodificadores de respuestas IQ (formatos de los *Provider de la app oficial)
# ---------------------------------------------------------------------------

def decode_group_info(iq: dict) -> dict:
    """Decodifica la respuesta de ``td:g:info_by_id`` / ``td:g:info_by_link``.

    El servidor responde ``<query info='BASE64(JSON)'/>``; el JSON contiene ``config``
    (a su vez JSON con ``roomname``, ``subject``, ``picture``, ...), ``muc_luser``,
    ``aff_count``, ``admin``, ``aff``.
    """
    info_b64 = iq.get("query_attr", {}).get("info", "")
    if not info_b64:
        return {}
    try:
        data = json.loads(util.b64_decode_app(info_b64) or "{}")
    except ValueError:
        return {"raw": info_b64}
    config = data.get("config", {})
    if isinstance(config, str):
        try:
            config = json.loads(config or "{}")
        except ValueError:
            config = {"raw": config}
    data["config"] = config
    aff = data.get("aff")
    if isinstance(aff, str):
        try:
            data["aff"] = json.loads(aff)
        except ValueError:
            pass
    muc = data.get("muc_luser", "")
    if muc and "@" not in muc:
        data["jid"] = f"{muc}@muclight.im.todus.cu"
    elif muc:
        data["jid"] = muc
    return data


def decode_attr_list(iq: dict, attr: str) -> list[str]:
    """Devuelve la lista separada por comas almacenada en un atributo del ``<query>``."""
    value = iq.get("query_attr", {}).get(attr, "")
    return [v for v in value.split(",") if v]
