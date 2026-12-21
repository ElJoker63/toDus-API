"""Stanzas IQ de Canales de ToDus (verificadas contra ``xmpp.iq.channels`` de la app oficial).

Los canales viven en el servicio ``ch``; el JID de un canal es ``{id}@ch``.
"""

import hashlib
import json
import time
from .utils import iq
from .. import util


def _mid(msg_id: str = "") -> str:
    return msg_id or hashlib.md5(util.generate_token(16).encode()).hexdigest()


def _encode_publ(publ_data: dict | list | str) -> str:
    """Serializa y codifica una publicación como lo hace ``OwnerMessageManager``."""
    if isinstance(publ_data, (dict, list)):
        publ_str = json.dumps(publ_data, ensure_ascii=False, separators=(",", ":"))
    else:
        publ_str = str(publ_data)
    return util.b64_encode_app(publ_str)


def build_publication(text: str = "", sender: str = "", channel: str = "", msg_id: str = "",
                      attachments: list[dict] | None = None, entities: list[dict] | None = None) -> dict:
    """Crea el JSON de publicación que envía la app oficial (``Pair<Message, List<Attachment>>``).

    Args:
        text: texto de la publicación.
        sender: JID del autor (normalmente el propio usuario).
        channel: JID del canal.
        attachments: lista de adjuntos (``{"id", "msg", "type", "content": {...}}``).
        entities: entidades del mensaje (menciones, formato) opcionales.
    """
    mid = _mid(msg_id)
    message = {
        "content": text,
        "createAt": int(time.time() * 1000),
        "id": mid,
        "messageEntities": entities or [],
        "publId": "",
        "roomId": util.channel_jid(channel) if channel else "",
        "state": 0,
        "userSender": util.build_jid(sender) if sender else "",
    }
    return {"first": message, "second": attachments or []}


def create_channel_iq(name: str, link: str, public: int = 1, desc: str = "", picture: str = "",
                      subs: list[str] = None, msg_id: str = "") -> str:
    """Crea un canal (``todus:ch:create``). La respuesta trae ``ch_id``."""
    mid = _mid(msg_id)
    clean_link = (link or "").replace("-", "")
    attrs = [
        f"name='{util.escape_xml(name)}'",
        f"profile_photo='{util.escape_xml(picture)}'",
        f"link='{util.escape_xml(clean_link)}'",
        f"public='{int(public)}'",
        f"subs='{util.escape_xml(','.join(subs or []))}'",
        f"desc='{util.escape_xml(desc)}'",
    ]
    payload = f"<query xmlns='todus:ch:create' {' '.join(attrs)}/>"
    return iq(type_="set", iq_id=mid, payload=payload, to="ch")


def publish_to_channel_iq(channel_jid: str, publ_data: dict | str, msg_id: str = "") -> str:
    """Publica en un canal (``todus:ch:publish``). ``publ`` va en Base64 URL-safe."""
    mid = _mid(msg_id)
    payload = f"<query xmlns='todus:ch:publish' publ='{_encode_publ(publ_data)}'/>"
    return iq(type_="set", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def subscribe_channel_iq(channel_jid: str, msg_id: str = "") -> str:
    """Suscribirse a un canal (``todus:ch:subscribe`` enviado a ``ch``)."""
    mid = _mid(msg_id)
    link = channel_jid.split("@", 1)[0] if channel_jid else ""
    payload = f"<query xmlns='todus:ch:subscribe' link='{util.escape_xml(link)}'/>"
    return iq(type_="set", iq_id=mid, payload=payload, to="ch")


def leave_channel_iq(channel_jid: str, msg_id: str = "") -> str:
    """Salir de un canal (``todus:ch:leave``)."""
    mid = _mid(msg_id)
    payload = "<query xmlns='todus:ch:leave'/>"
    return iq(type_="set", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def get_channel_publications_iq(channel_jid: str, last_id: str = "", limit: int = 25, msg_id: str = "") -> str:
    """Obtiene publicaciones de un canal (``todus:ch:getpub``).

    La app oficial usa ``last_id='9223372036854775807'`` (Long.MAX) para pedir las
    más recientes. La respuesta contiene elementos con ``id``, ``ts``, ``publ`` y ``pub_by``.
    """
    mid = _mid(msg_id)
    lid = last_id or "9223372036854775807"
    payload = f"<query xmlns='todus:ch:getpub' last_id='{util.escape_xml(lid)}' limit='{int(limit)}'/>"
    return iq(type_="get", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def get_publication_by_id_iq(channel_jid: str, pub_id: str, msg_id: str = "") -> str:
    """Obtiene una publicación concreta (``todus:ch:getpub:id``)."""
    mid = _mid(msg_id)
    payload = f"<query xmlns='todus:ch:getpub:id' pub_id='{util.escape_xml(pub_id)}'/>"
    return iq(type_="get", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def get_my_channels_iq(msg_id: str = "", limit: int = 0, offset: int = 0) -> str:
    """Lista los canales del usuario.

    Sin ``limit`` usa ``todus:ch:my_channels:2`` sin paginar (comportamiento previo);
    con ``limit`` envía ``limit``/``offset`` como la app oficial.
    """
    mid = _mid(msg_id)
    pag = f" limit='{int(limit)}' offset='{int(offset)}'" if limit else ""
    payload = f"<query xmlns='todus:ch:my_channels:2'{pag}/>"
    return iq(type_="get", iq_id=mid, payload=payload, to="ch")


def get_my_channels_v1_iq(msg_id: str = "") -> str:
    """Lista de canales (versión 1, ``todus:ch:my_channels``)."""
    mid = _mid(msg_id)
    return iq(type_="get", iq_id=mid, payload="<query xmlns='todus:ch:my_channels'/>", to="ch")


def get_channel_info_iq(channel_link: str, msg_id: str = "") -> str:
    """Información de un canal por su enlace (``todus:ch:info:link:v2``)."""
    mid = _mid(msg_id)
    link = channel_link.rstrip("/").rsplit("/", 1)[-1] if channel_link else ""
    link = link.split("@", 1)[0]
    payload = f"<query xmlns='todus:ch:info:link:v2' link='{util.escape_xml(link)}'/>"
    return iq(type_="get", iq_id=mid, payload=payload, to="ch")


def get_channel_info_by_id_iq(channel_jid: str, msg_id: str = "") -> str:
    """Información de un canal por su id (``todus:ch:info:id``)."""
    mid = _mid(msg_id)
    cj = util.channel_jid(channel_jid)
    payload = f"<query xmlns='todus:ch:info:id' id='{util.escape_xml(cj)}'/>"
    return iq(type_="get", iq_id=mid, payload=payload, to=cj)


def get_channel_subscribers_iq(channel_jid: str, limit: int = 50, offset: int = 0, msg_id: str = "") -> str:
    """Lista paginada de suscriptores (``todus:ch:getsubscribers:2``)."""
    mid = _mid(msg_id)
    payload = f"<query xmlns='todus:ch:getsubscribers:2' limit='{int(limit)}' offset='{int(offset)}'/>"
    return iq(type_="get", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def edit_channel_info_iq(channel_jid: str, name: str = "", link: str = "", public: str | int = "1",
                         profile_photo: str = "", profile_photo_thumb: str = "", desc: str = "",
                         msg_id: str = "") -> str:
    """Edita la información del canal (``todus:ch:edit``)."""
    mid = _mid(msg_id)
    attrs = (
        f"name='{util.escape_xml(name)}' link='{util.escape_xml(link)}' public='{public}' "
        f"profile_photo='{util.escape_xml(profile_photo)}' "
        f"profile_photo_thumb='{util.escape_xml(profile_photo_thumb)}' desc='{util.escape_xml(desc)}'"
    )
    payload = f"<query xmlns='todus:ch:edit' {attrs}/>"
    return iq(type_="set", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def add_subscribers_iq(channel_jid: str, subs: list[str], msg_id: str = "") -> str:
    """Añade suscriptores a un canal (``todus:ch:add_subs``)."""
    mid = _mid(msg_id)
    subs_str = ",".join(util.build_jid(s) for s in subs)
    payload = f"<query xmlns='todus:ch:add_subs' subs='{util.escape_xml(subs_str)}'/>"
    return iq(type_="set", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))


def remove_subscriber_iq(channel_jid: str, subscriber: str, msg_id: str = "") -> str:
    """Expulsa a un suscriptor (``todus:ch:removesubscriber``)."""
    mid = _mid(msg_id)
    payload = f"<query xmlns='todus:ch:removesubscriber' sub='{util.escape_xml(util.build_jid(subscriber))}'/>"
    return iq(type_="set", iq_id=mid, payload=payload, to=util.channel_jid(channel_jid))
