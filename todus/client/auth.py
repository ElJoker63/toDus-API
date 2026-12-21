import string
import re
from ..errors import AuthenticationError
from .. import util, proto


class ToDusAuthMixin:
    """Mixin que contiene los métodos de autenticación HTTP de ToDus."""

    def request_code(self, phone_number: str) -> None:
        phone = util.normalize_phone(phone_number)
        headers = {
            "Host": "auth.todus.cu",
            "User-Agent": "ToDus " + self.version_name + " Auth",
            "Content-Type": "application/x-protobuf",
        }
        data = (
            bytes([0x0A, 0x0A])
            + phone.encode()
            + bytes([0x12, 0x96, 0x01])
            + util.generate_token(150).encode()
        )
        resp = self.session.post(
            "https://auth.todus.cu/v2/auth/users.reserve",
            data=data,
            headers=headers,
            timeout=30,
        )
        resp.raise_for_status()

    def validate_code(self, phone_number: str, code: str) -> str:
        phone = util.normalize_phone(phone_number)
        code = code.strip()
        headers = {
            "Host": "auth.todus.cu",
            "User-Agent": "ToDus " + self.version_name + " Auth",
            "Content-Type": "application/x-protobuf",
        }
        code_bytes = code.encode()
        data = (
            bytes([0x0A, 0x0A])
            + phone.encode()
            + bytes([0x12, 0x96, 0x01])
            + util.generate_token(150).encode()
            + bytes([0x1A, len(code_bytes)])
            + code_bytes
        )
        resp = self.session.post(
            "https://auth.todus.cu/v2/auth/users.register",
            data=data,
            headers=headers,
            timeout=30,
        )
        resp.raise_for_status()
        content = resp.content
        # Decodificación protobuf real (ProtoUserRegisterResponse: 1 passwd, 2 perfil)
        try:
            parsed = proto.parse_register_response(content)
            if parsed.get("password") and len(parsed["password"]) >= 32:
                self.last_register_profile = parsed.get("profile", {})
                return parsed["password"]
        except Exception:
            pass
        try:
            if b"`" in content:
                idx = content.index(b"`") + 1
                return content[idx : idx + 96].decode("utf-8")
            return content[5:166].decode("utf-8")
        except UnicodeDecodeError:
            raw = content.decode("latin-1", errors="ignore")
            match = re.search(r"[a-f0-9]{96}", raw)
            if match:
                return match.group(0)
            return "".join(c for c in raw if c in string.printable and c not in "\r\n")[:96]

    def login(self, phone_number: str, password: str) -> str:
        phone = util.normalize_phone(phone_number)
        password = password.strip()
        headers = {
            "Host": "auth.todus.cu",
            "user-agent": "ToDus " + self.version_name + " Auth",
            "content-type": "application/x-protobuf",
        }
        password_bytes = password.encode()
        version_bytes = self.version_code.encode()
        data = (
            bytes([0x0A, len(phone.encode())])
            + phone.encode()
            + bytes([0x12, len(password_bytes)])
            + password_bytes
            + bytes([0x1A, len(version_bytes)])
            + version_bytes
        )
        resp = self.session.post(
            "https://auth.todus.cu/v2/auth/token",
            data=data,
            headers=headers,
            timeout=30,
        )
        if resp.status_code == 403:
            raise AuthenticationError("Credenciales invalidas")
        resp.raise_for_status()
        # Decodificación protobuf real (ProtoUserAuthTokenResponse: 1 success, 2 token, 3 expireTime)
        try:
            parsed = proto.parse_token_response(resp.content)
            if parsed.get("token", "").startswith("eyJ"):
                self.token_expire_time = parsed.get("expire_time", 0)
                return parsed["token"]
        except Exception:
            pass
        raw = resp.text
        match = re.search(r"eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+", raw)
        if match:
            return match.group(0)
        valid_chars = string.ascii_letters + string.digits + ".-_~+/"
        clean_token = "".join(c for c in raw if c in valid_chars)
        return clean_token.strip()

    def check_credentials(self, phone_number: str, password: str) -> bool:
        """Verifica teléfono/contraseña sin emitir token (``v2/auth/check``, ``ProtoAuthCheckRequest``)."""
        phone = util.normalize_phone(phone_number)
        headers = {
            "Host": "auth.todus.cu",
            "User-Agent": "ToDus " + self.version_name + " Auth",
            "Content-Type": "application/x-protobuf",
        }
        resp = self.session.post(
            "https://auth.todus.cu/v2/auth/check",
            data=proto.auth_check_request(phone, password.strip()),
            headers=headers,
            timeout=30,
        )
        return resp.status_code == 200
