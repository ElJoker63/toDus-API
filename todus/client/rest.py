"""Mixin para la API REST de ToDus (stickers, certificados, dispositivos, reportes, enlaces, catálogo).

Endpoints y bases verificados contra ``cu.todus.android.rest`` / ``constants.Service`` (v30102):

* AuthService / UserService / StickerService / ReportService -> ``https://auth.todus.cu/``
* CertifiedInfoService -> ``https://chat.todus.cu/``
* ClientService (releases) -> ``https://client.todus.cu/``
* CatalogueService -> ``https://todus.cu/catalog/``
* LinkedDeviceService -> ``https://client.todus.cu/``

Cuando la librería ya usaba otra base, se conserva como respaldo automático.
"""

import json
import logging
from .. import constants, proto

logger = logging.getLogger("todus")


class ToDusRestMixin:
    """Mixin que añade capacidades REST API a los clientes ToDus."""

    # --- Utilidades internas ---

    def _rest_headers(self, json_body: bool = False, auth: bool = True, proto_body: bool = False) -> dict:
        headers = {"User-Agent": f"ToDus {self.version_name} Auth"}
        token = getattr(self, "_token", "") or getattr(self, "token", "")
        if auth and token:
            headers["Authorization"] = f"Bearer {token}"
        if json_body:
            headers["Content-Type"] = "application/json"
        if proto_body:
            headers["Content-Type"] = "application/x-protobuf"
        return headers

    def _rest_call(self, method: str, urls: list[str], **kwargs):
        """Ejecuta la petición probando cada URL (oficial primero) y devuelve la respuesta válida."""
        kwargs.setdefault("timeout", 30)
        last_exc = None
        for url in urls:
            try:
                resp = self.session.request(method, url, **kwargs)
                if resp.status_code in (404, 405, 502, 503) and url != urls[-1]:
                    continue
                resp.raise_for_status()
                return resp
            except Exception as e:  # noqa: BLE001
                last_exc = e
        if last_exc:
            raise last_exc
        raise RuntimeError("Sin URLs para la petición REST")

    @staticmethod
    def _json_or_empty(resp) -> dict:
        if not resp.content:
            return {}
        try:
            return resp.json()
        except ValueError:
            return {"raw": resp.text}

    # --- Stickers ---

    def get_sticker_packs(self, limit: int = 20, offset: int = 0, title: str = "") -> dict:
        """Obtiene la lista de packs de stickers disponibles.

        La respuesta oficial es protobuf (``GetPacksResp``); se devuelve
        ``{"packs": [{"title", "name", "thumb", "created_at", "animated", "count"}]}``.
        """
        params = {"title": title} if title else None
        path = f"v1/stickers/packs/{limit}/{offset}"
        try:
            resp = self._rest_call(
                "GET",
                [f"{constants.AUTH_URL}/{path}", f"{constants.STICKERS_URL}/{path}"],
                params=params,
                headers=self._rest_headers(),
            )
            ctype = resp.headers.get("Content-Type", "")
            if "json" in ctype:
                return resp.json()
            return {"packs": proto.parse_packs_response(resp.content)} if resp.content else {"packs": []}
        except Exception as e:
            logger.error(f"Error getting sticker packs: {e}")
            return {}

    def get_sticker_pack_info(self, pack_name: str) -> dict:
        """Obtiene la información de un pack de stickers específico (``GetPackInfoResp``)."""
        path = f"v1/stickers/info/{pack_name}"
        try:
            resp = self._rest_call(
                "GET",
                [f"{constants.AUTH_URL}/{path}", f"{constants.STICKERS_URL}/{path}"],
                headers=self._rest_headers(),
            )
            ctype = resp.headers.get("Content-Type", "")
            if "json" in ctype:
                return resp.json()
            return proto.parse_pack_info_response(resp.content) if resp.content else {}
        except Exception as e:
            logger.error(f"Error getting sticker pack info: {e}")
            return {}

    # --- Certified / Cards ---

    def get_certified_info(self, uid: str) -> dict:
        """Obtiene la información de usuario certificado (card): ``uid, username, entity, profile, info, subscribed``."""
        try:
            resp = self._rest_call("GET", [f"{constants.CHAT_URL}/card/info/{uid}"], headers=self._rest_headers())
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error getting certified info: {e}")
            return {}

    def get_certified_info_or_error(self, uid: str) -> dict:
        """Variante ``info/{uid}`` de la app oficial (devuelve error si no es certificado)."""
        try:
            resp = self._rest_call("GET", [f"{constants.CHAT_URL}/info/{uid}"], headers=self._rest_headers())
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error getting certified info: {e}")
            return {}

    def subscribe_certified(self, uid: str) -> bool:
        """Se suscribe a las actualizaciones de un usuario certificado."""
        try:
            self._rest_call("GET", [f"{constants.CHAT_URL}/card/subscribe/{uid}"], headers=self._rest_headers())
            return True
        except Exception as e:
            logger.error(f"Error subscribing to certified: {e}")
            return False

    def unsubscribe_certified(self, uid: str) -> bool:
        """Se desuscribe de las actualizaciones de un usuario certificado."""
        try:
            self._rest_call("GET", [f"{constants.CHAT_URL}/card/unsubscribe/{uid}"], headers=self._rest_headers())
            return True
        except Exception as e:
            logger.error(f"Error unsubscribing from certified: {e}")
            return False

    # --- Linked Devices ---

    def get_linked_devices(self) -> list[dict]:
        """Obtiene la lista de dispositivos vinculados (``sessions``)."""
        try:
            resp = self._rest_call("GET", [f"{constants.CLIENT_URL}/list"], headers=self._rest_headers())
            data = resp.json()
            return data.get("sessions", [])
        except Exception as e:
            logger.error(f"Error getting linked devices: {e}")
            return []

    def link_device(self, url: str) -> dict:
        """Vincula un nuevo dispositivo (ToDus Web/Desktop) a partir de la URL del QR.

        Equivale a ``LinkedDeviceService.linkDevice(@Url)``; devuelve ``{"session_id": ...}``.
        """
        try:
            resp = self._rest_call("GET", [url], headers=self._rest_headers())
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error linking device: {e}")
            return {}

    def logout_linked_device(self, session_id: str) -> bool:
        """Cierra la sesión de un dispositivo vinculado (cuerpo oficial ``{"session_id": ...}``)."""
        try:
            self._rest_call(
                "POST",
                [f"{constants.CLIENT_URL}/logout"],
                json={"session_id": session_id, "sessionId": session_id},
                headers=self._rest_headers(json_body=True),
            )
            return True
        except Exception as e:
            logger.error(f"Error logging out linked device: {e}")
            return False

    # --- Report ---

    def report_message(self, message_id: str, reason: str = "", description: str = "", to: str = "") -> bool:
        """Reporta un mensaje/usuario.

        Cuerpo oficial (``ReportMessageRequest``): ``{"message", "to", "cause", "description"}``.

        Args:
            message_id: id (o contenido) del mensaje reportado.
            reason: causa del reporte (``cause``).
            description: descripción libre.
            to: JID del usuario/canal/grupo reportado.
        """
        body = {"message": message_id, "to": to, "cause": reason, "description": description}
        try:
            self._rest_call(
                "POST",
                [f"{constants.AUTH_URL}/v1/report", f"{constants.CHAT_URL}/v1/report"],
                json=body,
                headers=self._rest_headers(json_body=True),
            )
            return True
        except Exception as e:
            logger.error(f"Error reporting message: {e}")
            return False

    # --- Link Preview ---

    def get_link_preview(self, url: str) -> dict:
        """Previsualización de una URL (``v3/preview``): ``url, title, description, img, site_name``."""
        try:
            resp = self._rest_call(
                "POST",
                [f"{constants.AUTH_URL}/v3/preview"],
                json={"url": url},
                headers=self._rest_headers(json_body=True),
            )
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error getting link preview: {e}")
            return {}

    # --- App Version ---

    def check_app_version(self, beta: bool = False) -> dict:
        """Última versión publicada (``todus/release/rel|bet/latest`` en client.todus.cu).

        Respuesta: ``{"id", "last_release": {"version_code", "version_name", "apk_file", "changelog", ...}}``.
        """
        path = "todus/release/bet/latest" if beta else "todus/release/rel/latest"
        try:
            resp = self._rest_call(
                "GET",
                [f"{constants.CLIENT_URL}/{path}", f"{constants.CHAT_URL}/{path}"],
                headers=self._rest_headers(auth=False),
            )
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error checking app version: {e}")
            return {}

    def check_apklis_version(self) -> dict:
        """Versión publicada en Apklis (``https://api.apklis.cu/v1/application/338/``)."""
        try:
            resp = self._rest_call("GET", ["https://api.apklis.cu/v1/application/338/"],
                                   headers=self._rest_headers(auth=False))
            return self._json_or_empty(resp)
        except Exception as e:
            logger.error(f"Error checking Apklis version: {e}")
            return {}

    # --- Catálogo / Tienda (CatalogueService) ---

    def _catalog(self, method: str, path: str, **kwargs):
        base = constants.CATALOGUE_URL.rstrip("/")
        resp = self._rest_call(method, [f"{base}/{path}"], headers=self._rest_headers(json_body="json" in kwargs),
                               **kwargs)
        return self._json_or_empty(resp)

    def get_catalog_version(self) -> dict:
        """Versión del catálogo propio (``version``)."""
        return self._catalog("GET", "version")

    def get_my_shop(self, limit: int = 20, offset: int = 0) -> dict:
        """Productos del catálogo propio (``shop/{limit}/{offset}``)."""
        return self._catalog("GET", f"shop/{limit}/{offset}")

    def get_shop(self, todus_id: str, limit: int = 20, offset: int = 0) -> dict:
        """Catálogo público de otro usuario (``{todus_id}/{limit}/{offset}``)."""
        return self._catalog("GET", f"{todus_id}/{limit}/{offset}")

    def get_product(self, todus_id: str, product_id: int) -> dict:
        """Detalle de un producto (``product/{todus_id}/{id}``)."""
        return self._catalog("GET", f"product/{todus_id}/{product_id}")

    def add_product(self, name: str, price: float, description: str = "", picture_url: str = "",
                    is_public: bool = True, info: dict | None = None) -> dict:
        """Añade un producto al catálogo (``PUT product``). Devuelve ``{"id", "version"}``."""
        body = {"name": name, "price": float(price), "description": description, "picture_url": picture_url,
                "is_public": bool(is_public), "info": info or {}}
        return self._catalog("PUT", "product", json=body)

    def update_product(self, product_id: int, name: str, price: float, description: str = "",
                       picture_url: str = "", is_public: bool = True, info: dict | None = None) -> dict:
        """Actualiza un producto (``PATCH product/{id}``)."""
        body = {"name": name, "price": float(price), "description": description, "picture_url": picture_url,
                "is_public": bool(is_public), "info": info or {}}
        return self._catalog("PATCH", f"product/{product_id}", json=body)

    def delete_product(self, product_id: int) -> dict:
        """Elimina un producto (``DELETE product/{id}``)."""
        return self._catalog("DELETE", f"product/{product_id}")

    def share_product(self, product_id: int) -> dict:
        """Obtiene el enlace para compartir un producto (``share/product/{id}``)."""
        return self._catalog("GET", f"share/product/{product_id}")

    def request_product(self, product_id: int) -> dict:
        """Solicita un producto al vendedor (``request/product/{id}``)."""
        return self._catalog("GET", f"request/product/{product_id}")

    def search_catalog_tags(self, todus_id: str) -> dict:
        """Etiquetas del catálogo de un usuario (``search/tags/{todus_id}``)."""
        return self._catalog("GET", f"search/tags/{todus_id}")

    def search_products_by_tag(self, todus_id: str, tag: str, limit: int = 20, offset: int = 0) -> dict:
        """Productos por etiqueta (``search/products/tag/{todus_id}/{tag}/{limit}/{offset}``)."""
        return self._catalog("GET", f"search/products/tag/{todus_id}/{tag}/{limit}/{offset}")

    # --- Utilidades ---

    @staticmethod
    def get_map_image_url(lat: float, lon: float, zoom: float = 15.0, width: int = 500, height: int = 500) -> str:
        """URL de la imagen estática del mapa como ``TokenAuthenticator.getMapUrl`` de la app.

        Formato oficial: ``.../static/{lon},{lat},{int(zoom)}/500x500.png``.
        """
        return (f"https://map.todus.cu/styles/basic-preview/static/"
                f"{lon},{lat},{int(zoom)}/{width}x{height}.png")

    def dump_json(self, data) -> str:  # pragma: no cover - ayuda de depuración
        return json.dumps(data, ensure_ascii=False, indent=2)
