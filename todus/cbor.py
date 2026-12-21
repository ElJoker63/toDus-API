"""Codificador/decodificador CBOR mínimo (RFC 8949) usado por ``todus:roster:update``.

La app oficial serializa la lista de contactos con la librería ``cbor-java``
(``CborBuilder().addArray()...``) y la envía en Base64 URL-safe.
"""

import struct


def _head(major: int, value: int) -> bytes:
    if value < 24:
        return bytes([(major << 5) | value])
    if value < 0x100:
        return bytes([(major << 5) | 24, value])
    if value < 0x10000:
        return bytes([(major << 5) | 25]) + struct.pack(">H", value)
    if value < 0x100000000:
        return bytes([(major << 5) | 26]) + struct.pack(">I", value)
    return bytes([(major << 5) | 27]) + struct.pack(">Q", value)


def dumps(obj) -> bytes:
    """Serializa ``None``, ``bool``, ``int``, ``float``, ``str``, ``bytes``, ``list`` y ``dict``."""
    if obj is None:
        return b"\xf6"
    if obj is True:
        return b"\xf5"
    if obj is False:
        return b"\xf4"
    if isinstance(obj, int):
        return _head(0, obj) if obj >= 0 else _head(1, -1 - obj)
    if isinstance(obj, float):
        return b"\xfb" + struct.pack(">d", obj)
    if isinstance(obj, str):
        data = obj.encode("utf-8")
        return _head(3, len(data)) + data
    if isinstance(obj, (bytes, bytearray)):
        return _head(2, len(obj)) + bytes(obj)
    if isinstance(obj, (list, tuple)):
        return _head(4, len(obj)) + b"".join(dumps(x) for x in obj)
    if isinstance(obj, dict):
        return _head(5, len(obj)) + b"".join(dumps(k) + dumps(v) for k, v in obj.items())
    raise TypeError(f"Tipo no soportado en CBOR: {type(obj)!r}")


def loads(data: bytes):
    """Deserializa CBOR (soporta longitudes definidas e indefinidas)."""
    value, _ = _decode(memoryview(bytes(data)), 0)
    return value


def _read_len(buf, pos, info):
    if info < 24:
        return info, pos
    if info == 24:
        return buf[pos], pos + 1
    if info == 25:
        return struct.unpack(">H", buf[pos:pos + 2])[0], pos + 2
    if info == 26:
        return struct.unpack(">I", buf[pos:pos + 4])[0], pos + 4
    if info == 27:
        return struct.unpack(">Q", buf[pos:pos + 8])[0], pos + 8
    if info == 31:
        return None, pos
    raise ValueError("CBOR inválido")


def _decode(buf, pos):
    ib = buf[pos]
    pos += 1
    major, info = ib >> 5, ib & 0x1F
    if major == 7:
        if info == 20:
            return False, pos
        if info == 21:
            return True, pos
        if info in (22, 23):
            return None, pos
        if info == 25:
            import struct as _s
            h = _s.unpack(">H", buf[pos:pos + 2])[0]
            return _half_to_float(h), pos + 2
        if info == 26:
            return struct.unpack(">f", buf[pos:pos + 4])[0], pos + 4
        if info == 27:
            return struct.unpack(">d", buf[pos:pos + 8])[0], pos + 8
        raise ValueError("Simple CBOR no soportado")
    length, pos = _read_len(buf, pos, info)
    if major == 0:
        return length, pos
    if major == 1:
        return -1 - length, pos
    if major in (2, 3):
        if length is None:
            chunks = []
            while buf[pos] != 0xFF:
                chunk, pos = _decode(buf, pos)
                chunks.append(chunk)
            pos += 1
            return ("" if major == 3 else b"").join(chunks), pos
        raw = bytes(buf[pos:pos + length])
        pos += length
        return (raw.decode("utf-8") if major == 3 else raw), pos
    if major == 4:
        items = []
        if length is None:
            while buf[pos] != 0xFF:
                item, pos = _decode(buf, pos)
                items.append(item)
            return items, pos + 1
        for _ in range(length):
            item, pos = _decode(buf, pos)
            items.append(item)
        return items, pos
    if major == 5:
        result = {}
        if length is None:
            while buf[pos] != 0xFF:
                k, pos = _decode(buf, pos)
                v, pos = _decode(buf, pos)
                result[k] = v
            return result, pos + 1
        for _ in range(length):
            k, pos = _decode(buf, pos)
            v, pos = _decode(buf, pos)
            result[k] = v
        return result, pos
    if major == 6:
        return _decode(buf, pos)
    raise ValueError("CBOR inválido")


def _half_to_float(h: int) -> float:
    s = (h >> 15) & 1
    e = (h >> 10) & 0x1F
    f = h & 0x3FF
    if e == 0:
        val = f * 2 ** -24
    elif e == 31:
        val = float("inf") if f == 0 else float("nan")
    else:
        val = (1 + f / 1024) * 2 ** (e - 15)
    return -val if s else val
