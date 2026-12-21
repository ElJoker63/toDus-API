"""Codificación/decodificación Protobuf mínima para la API REST de ToDus.

Esquemas extraídos de ``cu.todus.proto.ApiProto`` (app oficial v30102):

* ``ProtoUserReserveRequest``   1: username, 2: clientToken
* ``ProtoUserRegisterRequest``  1: username, 2: clientToken, 3: code
* ``ProtoUserRegisterResponse`` 1: passwd, 2: ProtoUserRoster
  (1 username, 2 alias, 3 pictureUrl, 4 description, 5 version, 6 toDusId)
* ``ProtoUserAuthTokenRequest`` 1: username, 2: password, 3: version
* ``ProtoUserAuthTokenResponse`` 1: success (bool), 2: tokenString, 3: expireTime
* ``ProtoAuthCheckRequest``     1: username, 2: password
* ``ProtoUsersMeRequest``       1: map<string,string> userInfo
* ``ProtoUsersMeResponse``      1: success (bool)
* ``GetPacksResp``              1: repeated Pack
* ``Pack`` / ``GetPackInfoResp`` 1 title, 2 name, 3 thumb, 4 createdAt, 5 animated, 6 count
"""

from __future__ import annotations


def encode_varint(value: int) -> bytes:
    out = bytearray()
    value &= (1 << 64) - 1
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def decode_varint(data: bytes, pos: int) -> tuple[int, int]:
    shift = 0
    result = 0
    while True:
        if pos >= len(data):
            raise ValueError("varint truncado")
        b = data[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def field_bytes(num: int, value: bytes | str) -> bytes:
    if isinstance(value, str):
        value = value.encode("utf-8")
    return encode_varint((num << 3) | 2) + encode_varint(len(value)) + value


def field_varint(num: int, value: int) -> bytes:
    return encode_varint(num << 3) + encode_varint(int(value))


def encode_message(fields: list[tuple[int, object]]) -> bytes:
    """Codifica ``[(numero, valor)]``; ``str``/``bytes`` = length-delimited, ``int``/``bool`` = varint."""
    out = bytearray()
    for num, value in fields:
        if value is None:
            continue
        if isinstance(value, bool):
            out += field_varint(num, int(value))
        elif isinstance(value, int):
            out += field_varint(num, value)
        else:
            out += field_bytes(num, value)
    return bytes(out)


def encode_string_map(num: int, mapping: dict[str, str]) -> bytes:
    """Codifica un ``map<string,string>`` (cada entrada es un submensaje 1:key 2:value)."""
    out = bytearray()
    for key, value in mapping.items():
        entry = field_bytes(1, str(key)) + field_bytes(2, str(value))
        out += field_bytes(num, entry)
    return bytes(out)


def decode_message(data: bytes) -> dict[int, list]:
    """Decodifica un mensaje en ``{numero: [valores]}`` (bytes crudos para length-delimited)."""
    result: dict[int, list] = {}
    pos = 0
    while pos < len(data):
        key, pos = decode_varint(data, pos)
        num, wire = key >> 3, key & 7
        if wire == 0:
            value, pos = decode_varint(data, pos)
        elif wire == 1:
            value = int.from_bytes(data[pos:pos + 8], "little")
            pos += 8
        elif wire == 2:
            length, pos = decode_varint(data, pos)
            value = bytes(data[pos:pos + length])
            pos += length
        elif wire == 5:
            value = int.from_bytes(data[pos:pos + 4], "little")
            pos += 4
        else:
            raise ValueError(f"wire type no soportado: {wire}")
        result.setdefault(num, []).append(value)
    return result


def _s(fields: dict, num: int) -> str:
    vals = fields.get(num)
    if not vals or not isinstance(vals[0], (bytes, bytearray)):
        return ""
    return vals[0].decode("utf-8", errors="replace")


def _i(fields: dict, num: int) -> int:
    vals = fields.get(num)
    return int(vals[0]) if vals and isinstance(vals[0], int) else 0


# --- Mensajes concretos --------------------------------------------------

def reserve_request(username: str, client_token: str) -> bytes:
    return encode_message([(1, username), (2, client_token)])


def register_request(username: str, client_token: str, code: str) -> bytes:
    return encode_message([(1, username), (2, client_token), (3, code)])


def token_request(username: str, password: str, version: str) -> bytes:
    return encode_message([(1, username), (2, password), (3, version)])


def auth_check_request(username: str, password: str) -> bytes:
    return encode_message([(1, username), (2, password)])


def users_me_request(user_info: dict[str, str]) -> bytes:
    return encode_string_map(1, user_info)


def parse_register_response(data: bytes) -> dict:
    f = decode_message(data)
    roster = {}
    if f.get(2):
        r = decode_message(f[2][0])
        roster = {
            "username": _s(r, 1), "alias": _s(r, 2), "picture_url": _s(r, 3),
            "description": _s(r, 4), "version": _i(r, 5), "todus_id": _s(r, 6),
        }
    return {"password": _s(f, 1), "profile": roster}


def parse_token_response(data: bytes) -> dict:
    f = decode_message(data)
    return {"success": bool(_i(f, 1)), "token": _s(f, 2), "expire_time": _i(f, 3)}


def parse_users_me_response(data: bytes) -> dict:
    f = decode_message(data)
    return {"success": bool(_i(f, 1))}


def _pack(f: dict) -> dict:
    return {
        "title": _s(f, 1), "name": _s(f, 2), "thumb": _s(f, 3),
        "created_at": _i(f, 4), "animated": bool(_i(f, 5)), "count": _i(f, 6),
    }


def parse_packs_response(data: bytes) -> list[dict]:
    f = decode_message(data)
    return [_pack(decode_message(p)) for p in f.get(1, [])]


def parse_pack_info_response(data: bytes) -> dict:
    return _pack(decode_message(data))
