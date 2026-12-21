"""Utilidades para ToDus."""

import json
import re
import secrets
import string
import hashlib
import os
from base64 import b64decode, urlsafe_b64encode, urlsafe_b64decode
from datetime import datetime


def generate_token(length: int = 8) -> str:
    """Genera un token alfanumérico aleatorio criptográficamente seguro."""
    chars = string.ascii_letters + string.digits
    return "".join(secrets.choice(chars) for _ in range(length))


def normalize_phone(phone_number: str) -> str:
    """Normaliza número cubano a formato 53XXXXXXXX."""
    if not phone_number:
        return ""
    phone_number = "".join(filter(str.isdigit, str(phone_number)))
    if phone_number.startswith("00"):
        phone_number = phone_number[2:]
    
    match = re.search(r"(53)?(\d{8})$", phone_number)
    if not match:
        raise ValueError(f"Número cubano inválido: {phone_number}")
    return "53" + match.group(2)


def build_jid(phone_number: str) -> str:
    """Construye JID ToDus desde número de teléfono."""
    if not phone_number:
        return ""
    if "@" in phone_number:
        return phone_number
    return normalize_phone(phone_number) + "@im.todus.cu"


def parse_jid(jid: str) -> tuple[str, str]:
    """Extrae (phone, resource) de un JID."""
    if not jid:
        return "", ""
    parts = jid.split("/", 1)
    phone = parts[0].split("@")[0]
    resource = parts[1] if len(parts) > 1 else ""
    return phone, resource


def escape_xml(text: str) -> str:
    """Escapa caracteres XML especiales."""
    if not text:
        return ""
    return (
        str(text).replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("'", "&apos;")
        .replace('"', "&quot;")
    )


def unescape_xml(text: str) -> str:
    """Revierte escape XML."""
    if not text:
        return ""
    return (
        str(text).replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("&apos;", "'")
        .replace("&quot;", '"')
    )


def jwt_decode_payload(token: str) -> dict:
    """Decodifica payload de JWT sin verificar firma."""
    if not token or not isinstance(token, str):
        return {}
    parts = token.split(".")
    if len(parts) < 2:
        return {}
    payload = parts[1]
    padding = 4 - len(payload) % 4
    if padding != 4:
        payload += "=" * padding
    try:
        decoded = b64decode(payload).decode("utf-8", errors="ignore")
        return json.loads(decoded)
    except Exception:
        return {}


def timestamp_ms() -> int:
    """Timestamp actual en milisegundos."""
    return int(datetime.now().timestamp() * 1000)


def format_size(size_bytes: int) -> str:
    """Formatea tamaño en bytes a human readable."""
    size_bytes = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def get_image_dimensions(data: bytes) -> tuple[int, int]:
    """Extrae dimensiones de imagen JPEG/PNG sin decodificar completamente."""
    width = height = 0
    if not data or not isinstance(data, (bytes, bytearray)):
        return 0, 0

    # PNG
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        for i in range(0, len(data) - 8, 8):
            if data[i:i+4] == b'IHDR':
                width = int.from_bytes(data[i+4:i+8], 'big')
                height = int.from_bytes(data[i+8:i+12], 'big')
                break

    # JPEG
    elif data.startswith(b'\xff\xd8'):
        i = 2
        while i < len(data) - 8:
            if data[i] != 0xff:
                i += 1
                continue
            marker = data[i+1]
            if marker == 0xc0 or marker == 0xc2:
                height = int.from_bytes(data[i+5:i+7], 'big')
                width = int.from_bytes(data[i+7:i+9], 'big')
                break
            i += 2 + int.from_bytes(data[i+2:i+4], 'big')

    return width, height


def generate_blurhash(width: int, height: int, image_bytes: bytes | None = None) -> str:
    """Genera un BlurHash dinámico para ToDus."""
    if image_bytes:
        try:
            import blurhash
            from PIL import Image
            import io
            img = Image.open(io.BytesIO(image_bytes))
            img.thumbnail((100, 100))
            return blurhash.encode(img, x_components=4, y_components=3)
        except Exception:
            pass

    # Generar un hash visual dinámico a partir de las dimensiones y semilla
    seed = f"{width}x{height}"
    digest = hashlib.md5(seed.encode()).hexdigest()[:10]
    base_chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz#$_"
    blur_body = "".join(base_chars[int(digest[i:i+2], 16) % len(base_chars)] for i in range(0, 10, 2))
    return f"L{digest[:3]}@w{blur_body}00ay"


def sanitize_filename(filename: str, file_type: int = 0) -> str:
    """Limpia caracteres problemáticos en el nombre del archivo."""
    from .types import FileType
    
    default_exts = {
        FileType.PICTURE: ".jpg",
        FileType.VIDEO: ".mp4",
        FileType.AUDIO: ".mp3",
        FileType.VOICE: ".opus",
        FileType.FILE: ".bin",
        FileType.PROFILE: ".jpg",
        FileType.PROFILE_THUMBNAIL: ".jpg",
    }
    
    default_ext = default_exts.get(file_type, ".bin")
    
    if not filename:
        default_names = {
            FileType.PICTURE: "photo",
            FileType.VIDEO: "video",
            FileType.AUDIO: "audio",
            FileType.VOICE: "voice",
            FileType.FILE: "file",
        }
        stem = default_names.get(file_type, "file")
        ext = default_ext
    else:
        filename = os.path.basename(str(filename))
        parts = filename.rsplit(".", 1)
        stem = parts[0]
        ext = "." + parts[1] if len(parts) > 1 else default_ext
            
    stem_clean = re.sub(r'[\\/*?:"<>|\s]', "_", stem)
    if len(stem_clean) > 50:
        stem_clean = stem_clean[:47] + "..."
        
    return f"{stem_clean}{ext}"


def md5(text: str) -> str:
    """Calcula el hash MD5 de un texto."""
    return hashlib.md5(str(text).encode("utf-8")).hexdigest()


def b64_encode_app(data: str | bytes) -> str:
    """Base64 tal como lo genera ``Base64Util.encodedMessage`` de la app oficial.

    La app usa ``android.util.Base64`` con el flag ``URL_SAFE`` (``-`` y ``_``
    en lugar de ``+`` y ``/``, con relleno ``=``). Los clientes oficiales
    decodifican con el mismo flag, por lo que el Base64 estándar puede fallar.
    """
    if isinstance(data, str):
        data = data.encode("utf-8")
    return urlsafe_b64encode(data).decode("ascii")


def b64_decode_app(data: str | bytes, as_text: bool = True):
    """Decodifica Base64 tolerante (URL-safe o estándar, con o sin relleno/saltos)."""
    if data is None:
        return "" if as_text else b""
    if isinstance(data, bytes):
        data = data.decode("ascii", errors="ignore")
    clean = "".join(str(data).split()).replace("+", "-").replace("/", "_")
    clean += "=" * (-len(clean) % 4)
    try:
        raw = urlsafe_b64decode(clean)
    except Exception:
        return "" if as_text else b""
    return raw.decode("utf-8", errors="replace") if as_text else raw


def channel_jid(channel: str) -> str:
    """Normaliza un id de canal al JID que usa la app oficial (``id@ch``)."""
    if not channel:
        return ""
    channel = str(channel).strip()
    for legacy in ("@ch.todus.cu", "@ch.im.todus.cu"):
        if channel.endswith(legacy):
            return channel[: -len(legacy)] + "@ch"
    return channel if "@" in channel else f"{channel}@ch"


def muc_jid(group: str) -> str:
    """Normaliza un id de grupo a ``id@muclight.im.todus.cu``."""
    if not group:
        return ""
    return group if "@" in group else f"{group}@muclight.im.todus.cu"
