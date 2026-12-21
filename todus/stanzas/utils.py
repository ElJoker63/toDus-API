"""Stanzas XML de utilidad y de protocolo XMPP para ToDus.

Los formatos de este módulo están verificados contra el cliente oficial
(cu.todus.android v30102): Smack modificado con atributos abreviados
(``o``=to, ``f``=from, ``i``=id, ``t``=type) y espacios de nombres cortos.
"""

import hashlib
import uuid
from .. import util


def _generate_msg_id() -> str:
    """Genera msg_id en formato hex 32 chars como usa ToDus oficial."""
    return hashlib.md5(util.generate_token(16).encode()).hexdigest()


def _uuid_hex() -> str:
    """UUID sin guiones (formato usado por la app oficial para typing/markers)."""
    return uuid.uuid4().hex


def _msg_type_for(to: str, msg_type: str = "") -> str:
    """Determina el tipo de mensaje (``c`` chat / ``gc`` groupchat) según el JID."""
    if msg_type:
        return msg_type
    return "gc" if "muclight" in (to or "") else "c"


def iq(type_: str, iq_id: str, payload: str = "", to: str = "") -> str:
    """Stanza IQ genérica siguiendo shorthands de ToDus."""
    to_attr = f" o='{to}'" if to else ""
    return f"<iq i='{iq_id}' t='{type_}'{to_attr}>{payload}</iq>"


def build_iq(type_: str, to: str, query: str, msg_id: str = "") -> str:
    """Helper para construir iq con id autogenerado."""
    iq_id = msg_id or util.generate_token(12)
    return iq(type_, iq_id, query, to)


def ping(ping_id: str) -> str:
    """XMPP ping (urn:xmpp:ping)."""
    return f"<iq i='{ping_id}' t='get'><ping xmlns='urn:xmpp:ping'/></iq>"


# Estados de chat de ToDus (ChatStateToDus, namespace 'uc1').
# El orden del enum oficial es: active, composing, paused, inactive, gone.
CHAT_STATE_TAGS = {
    "active": "csa",
    "composing": "csc",
    "paused": "csp",
    "inactive": "csi",
    "gone": "csg",
}
CHAT_STATE_FROM_TAG = {v: k for k, v in CHAT_STATE_TAGS.items()}


def chat_state(to: str, state: str, msg_id: str = "", msg_type: str = "") -> str:
    """Notificación de estado de chat (escribiendo / pausa / ...) para ToDus.

    La app oficial envía ``csc`` cuando el usuario está escribiendo y ``csp``
    cuando deja de escribir, con un id UUID sin guiones.
    """
    mid = msg_id or _uuid_hex()
    tag = CHAT_STATE_TAGS.get(str(state).lower(), "csc" if state == "composing" else "csp")
    mtype = _msg_type_for(to, msg_type)
    return (
        f"<m o='{to}' t='{mtype}' i='{mid}' xmlns='jc'>"
        f"<{tag} xmlns='uc1'/>"
        f"</m>"
    )


# Marcadores de chat (XEP-0333 renombrado por ToDus, namespace 'x8').
#   rd = received (entregado), dd = displayed (leído), ak = acknowledged, k = markable
MARKER_TAGS = {
    "received": "rd",
    "displayed": "dd",
    "read": "dd",
    "acknowledged": "ak",
}


def markers(to: str, markers_list: list[tuple[str, str]], msg_id: str = "", msg_type: str = "") -> str:
    """Mensaje con uno o varios marcadores (como ``MapperMarkersToStanza`` oficial).

    Args:
        to: JID del chat (usuario o grupo).
        markers_list: lista de tuplas ``(tipo, msg_id)`` donde tipo es
            ``received``, ``displayed``/``read`` o ``acknowledged``.
    """
    mid = msg_id or _uuid_hex()
    mtype = _msg_type_for(to, msg_type)
    body = "".join(
        f"<{MARKER_TAGS.get(kind, kind)} xmlns='x8' i='{target}'/>" for kind, target in markers_list
    )
    return f"<m o='{to}' t='{mtype}' i='{mid}' xmlns='jc'>{body}</m>"


def receipt(to: str, msg_id: str, receipt_id: str = "", msg_type: str = "") -> str:
    """Confirmación de entrega (marker ``rd`` = received)."""
    return markers(to, [("received", msg_id)], msg_id=receipt_id, msg_type=msg_type)


def read_receipt(to: str, msg_id: str, receipt_id: str = "", msg_type: str = "") -> str:
    """Confirmación de lectura (marker ``dd`` = displayed)."""
    return markers(to, [("displayed", msg_id)], msg_id=receipt_id, msg_type=msg_type)


def acknowledged_receipt(to: str, msg_id: str, receipt_id: str = "", msg_type: str = "") -> str:
    """Marcador ``ak`` (acknowledged)."""
    return markers(to, [("acknowledged", msg_id)], msg_id=receipt_id, msg_type=msg_type)


def ack(msg_id: str, to: str = "") -> str:
    """ACK de mensaje recibido (``SMStanza`` oficial).

    Formato oficial: ``<tdack mi='{msg_id}' o='{jid_propio}'/>`` donde ``o`` es
    el JID desnudo del propio usuario (``Owner.getNameWithDomain``).
    """
    o_attr = f" o='{to}'" if to else ""
    return f"<tdack mi='{msg_id}'{o_attr}/>"


def keepalive() -> str:
    """Keepalive: espacio en blanco."""
    return " "


def stream_open(host: str = "im.todus.cu") -> str:
    """Stream header inicial."""
    return f"<stream:stream xmlns='jc' o='{host}' xmlns:stream='x1' v='1.0'>"


def stream_restart(host: str = "im.todus.cu") -> str:
    """Stream header post-auth."""
    return f"<stream:stream xmlns='jc' o='{host}' xmlns:stream='x1' v='1.0'>"


def stream_close() -> str:
    """Cierre graceful del stream."""
    return "</stream:stream>"


def sasl_auth(authstr: bytes | str) -> str:
    """SASL PLAIN auth."""
    if isinstance(authstr, bytes):
        authstr = authstr.decode("utf-8")
    return f"<ah xmlns='ah:ns' e='PLAIN'>{authstr}</ah>"


def bind(iq_id: str, resource: str = "") -> str:
    """Resource bind (``b1``/``x4``; el recurso va en ``<re>``)."""
    res = f"<re>{util.escape_xml(resource)}</re>" if resource else ""
    return f"<iq i='{iq_id}' t='set'><b1 xmlns='x4'>{res}</b1></iq>"


def session(iq_id: str) -> str:
    """Establecimiento de sesión (``s1``/``x5``) tras el bind."""
    return f"<iq i='{iq_id}' t='set'><s1 xmlns='x5'/></iq>"


def sm_enable(resume: bool = False) -> str:
    """Habilita Stream Management (XEP-0198 renombrado: ``en``/``x7``)."""
    res = " u='true'" if resume else ""
    return f"<en xmlns='x7'{res}/>"


def sm_request() -> str:
    """Solicitud de ACK de Stream Management (``<r xmlns='x7'/>``)."""
    return "<r xmlns='x7'/>"


def sm_answer(handled: int) -> str:
    """Respuesta de ACK de Stream Management (``<a xmlns='x7' h='N'/>``)."""
    return f"<a xmlns='x7' h='{int(handled)}'/>"


def mam_query(query_id: str, since: str = "", before: str = "", limit: int = 50) -> str:
    """Query de Message Archive Management (MAM, compatibilidad).

    Nota: la app oficial no usa MAM; recupera los mensajes pendientes con
    :func:`offline_query` (``t:offline``).
    """
    filters = ""
    if since:
        filters += f"<start>{since}</start>"
    if before:
        filters += f"<end>{before}</end>"
    return (
        f"<iq i='{query_id}' t='set'>"
        f"<query xmlns='todus:mam'>{filters}"
        f"<set xmlns='http://jabber.org/protocol/rsm'><max>{limit}</max></set>"
        f"</query></iq>"
    )


def offline_query(iq_id: str = "") -> str:
    """Solicita al servidor los mensajes offline pendientes (``GetOfflineIQ``)."""
    iid = iq_id or util.generate_token(12)
    return f"<iq i='{iid}' t='get'><query xmlns='t:offline'/></iq>"


def offline_delete(ids: list[str], iq_id: str = "") -> str:
    """Confirma la recepción de mensajes offline para que el servidor los borre."""
    iid = iq_id or util.generate_token(12)
    items = "".join(f"<id>{util.escape_xml(i)}</id>" for i in ids)
    return f"<iq i='{iid}' t='set'><query xmlns='t:offline:del'>{items}</query></iq>"


def upload_query(iq_id: str, size: int, file_type: int, persistent: bool = False, file_name: str = "", room: str = "") -> str:
    """Reserva URL de subida (``todus:purl``)."""
    persist = "true" if persistent else "false"
    n_attr = f" n='{util.escape_xml(file_name)}'" if file_name else ""
    room_attr = f" room='{room}'" if room else ""
    return (
        f"<iq i='{iq_id}-3' t='get'>"
        f"<query xmlns='todus:purl' type='{file_type}' "
        f"persistent='{persist}' size='{size}'{room_attr}{n_attr}></query>"
        f"</iq>"
    )


def download_query(iq_id: str, url: str) -> str:
    """Resuelve URL real de descarga (``todus:gurl``)."""
    return (
        f"<iq i='{iq_id}-2' t='get'>"
        f"<query xmlns='todus:gurl' url='{url}'></query>"
        f"</iq>"
    )
