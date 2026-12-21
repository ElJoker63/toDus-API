"""Stanzas de Bloqueos de ToDus (``xmpp.iq.block`` de la app oficial; destino ``im.todus.cu``)."""

from .utils import build_iq

BLOCK_JID = "im.todus.cu"


def block_user(jid: str) -> str:
    """Bloquea a un usuario (``todus:block:set``, atributo ``jid`` con el JID completo)."""
    query = f"<query xmlns='todus:block:set' jid='{jid}'/>"
    return build_iq("set", BLOCK_JID, query)


def unblock_user(contact_jid: str) -> str:
    """Desbloquea a un usuario (``todus:block:unset:2``, atributo ``contact`` = usuario sin dominio)."""
    contact = str(contact_jid).split("@", 1)[0]
    query = f"<query xmlns='todus:block:unset:2' contact='{contact}'/>"
    return build_iq("set", BLOCK_JID, query)


def get_block_list() -> str:
    """Lista completa de bloqueados (``todus:block:get:2``). Respuesta: atributo ``blist`` separado por comas."""
    query = "<query xmlns='todus:block:get:2'/>"
    return build_iq("get", BLOCK_JID, query)


def get_block_list_paginated(limit: int = 20, offset: int = 0) -> str:
    """Lista paginada de bloqueados (``todus:block:get:3``)."""
    query = f"<query xmlns='todus:block:get:3' limit='{limit}' offset='{offset}'/>"
    return build_iq("get", BLOCK_JID, query)
