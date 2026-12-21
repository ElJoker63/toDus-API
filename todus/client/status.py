"""Mixin para interacciones con Estados/Historias de ToDus."""

import json
from base64 import b64encode

from ..stanzas import status
from .. import util

class ToDusStatusMixin:
    """Mixin que añade capacidades de Estados (StatusManager) a los clientes ToDus."""

    def publish_status(self, json_content: dict | str) -> str:
        """
        Publica un nuevo estado/historia.
        
        Args:
            json_content: El contenido del estado en formato JSON (dict o string).
                          ToDus espera un JSON que describe el fondo, texto, tipo de estado, etc.
        Returns:
            El msg_id (IQ id) de la petición.
        """
        if isinstance(json_content, dict):
            json_content = json.dumps(json_content)
            
        # Base64 URL-safe, igual que Base64Util.encodedMessage de la app oficial
        json_b64 = util.b64_encode_app(json_content)
        stanza = status.publish_status(json_b64)
        return self.send_stanza(stanza)

    def publish_status_sync(self, json_content: dict | str) -> dict:
        """Publica un estado esperando la respuesta (``result`` / ``error_code``)."""
        if isinstance(json_content, dict):
            json_content = json.dumps(json_content)
        res = self.send_iq_and_wait(status.publish_status(util.b64_encode_app(json_content)))
        a = res.get("query_attr", {})
        res["result"] = a.get("result", "")
        res["error_code"] = a.get("error_code", "")
        return res

    def delete_status(self, status_id: str) -> str:
        """
        Borra un estado previamente publicado.
        
        Args:
            status_id: ID del estado a borrar.
        Returns:
            El msg_id de la petición.
        """
        stanza = status.delete_status(status_id)
        return self.send_stanza(stanza)

    def get_status(self, status_id: str) -> dict:
        """
        Obtiene un estado específico de forma síncrona.
        
        Args:
            status_id: ID del estado a consultar.
        Returns:
            Un diccionario con los datos del estado.
        """
        stanza = status.get_status(status_id)
        res = self.send_iq_and_wait(stanza)
        attrs = res.get("query_attr", {})
        res["error_code"] = attrs.get("error_code", res.get("error_code", ""))
        content = attrs.get("result", "")
        if content:
            decoded = util.b64_decode_app(content)
            try:
                res["content"] = status.decode_status(json.loads(decoded))
            except (ValueError, AttributeError):
                res["content"] = decoded
        return res

    # --- Estados con el formato oficial ---

    def publish_text_status(self, text: str, background_color: int = -14575885, font_color: int = -1,
                            font_type: int = 0, is_public: bool = True, can_respond: bool = True) -> dict:
        """Publica un estado de texto con el formato exacto de la app oficial."""
        content = status.text_status_content(text, background_color, font_color, font_type)
        data = status.build_status(self.jid, content, status.STATUS_TEXT_TYPE, is_public, can_respond)
        res = self.publish_status_sync(data)
        res["status_id"] = data["id"]
        return res

    def publish_image_status(self, image_data: bytes, text: str = "", is_public: bool = True,
                             can_respond: bool = True, file_name: str = "status.jpg") -> dict:
        """Sube una imagen (tipo STATUS_IMAGE) y la publica como estado."""
        from ..types import FileType
        url = self.upload_file(image_data, FileType.STATUS_IMAGE, file_name=file_name)
        width, height = util.get_image_dimensions(image_data)
        thumb = util.generate_blurhash(width, height, image_data)
        content = status.image_status_content(url, len(image_data), width, height, thumb, text, name=file_name)
        data = status.build_status(self.jid, content, status.STATUS_IMAGE_TYPE, is_public, can_respond)
        res = self.publish_status_sync(data)
        res["status_id"] = data["id"]
        return res

    def publish_video_status(self, url: str, size: int, duration: int = 0, thumbnail: str = "", text: str = "",
                             is_public: bool = True, can_respond: bool = True) -> dict:
        """Publica un video ya subido (``FileType.STREAM_VIDEO``) como estado."""
        content = status.video_status_content(url, size, duration, thumbnail, text)
        data = status.build_status(self.jid, content, status.STATUS_VIDEO_TYPE, is_public, can_respond)
        res = self.publish_status_sync(data)
        res["status_id"] = data["id"]
        return res

    def follow_user(self, phone_number: str) -> str:
        """
        Sigue los estados de un usuario.
        
        Args:
            phone_number: Número de teléfono o username a seguir.
        Returns:
            El msg_id de la petición.
        """
        uid = util.build_jid(phone_number)
        stanza = status.follow_user(uid)
        return self.send_stanza(stanza)

    def unfollow_user(self, phone_number: str) -> str:
        """
        Deja de seguir los estados de un usuario.
        
        Args:
            phone_number: Número de teléfono o username a dejar de seguir.
        Returns:
            El msg_id de la petición.
        """
        uid = util.build_jid(phone_number)
        stanza = status.unfollow_user(uid)
        return self.send_stanza(stanza)

    def get_followers(self, phone_number: str = "", limit: int = 20, offset: int = 0) -> list[str]:
        """
        Obtiene de forma síncrona la lista de seguidores de un usuario.
        
        Args:
            phone_number: Número de teléfono (opcional, por defecto el propio).
            limit: Cantidad de resultados por página.
            offset: Desplazamiento para paginación.
        Returns:
            Una lista con los números de teléfono de los seguidores.
        """
        uid = util.build_jid(phone_number) if phone_number else self.jid
        stanza = status.get_followers(uid, limit, offset)
        res = self.send_iq_and_wait(stanza)
        
        result = res.get("query_attr", {}).get("result", "")
        return [j.split("@")[0] for j in result.split(",") if j]

    def get_following(self, phone_number: str = "", limit: int = 20, offset: int = 0) -> list[str]:
        """
        Obtiene de forma síncrona la lista de usuarios a los que sigue un usuario.
        
        Args:
            phone_number: Número de teléfono (opcional, por defecto el propio).
            limit: Cantidad de resultados por página.
            offset: Desplazamiento para paginación.
        Returns:
            Una lista con los números de teléfono a los que sigue.
        """
        uid = util.build_jid(phone_number) if phone_number else self.jid
        stanza = status.get_following(uid, limit, offset)
        res = self.send_iq_and_wait(stanza)
        
        result = res.get("query_attr", {}).get("result", "")
        return [j.split("@")[0] for j in result.split(",") if j]

    def get_follower_info(self, phone_number: str) -> dict:
        """
        Obtiene información de la relación de seguimiento con un usuario de forma síncrona.
        
        Args:
            phone_number: Número del usuario a consultar.
        Returns:
            Un diccionario con la información de seguimiento.
        """
        uid = util.build_jid(phone_number)
        stanza = status.get_follower_info(uid)
        res = self.send_iq_and_wait(stanza)
        a = res.get("query_attr", {})

        def _num(key):
            try:
                return int(a.get(key, "0") or 0)
            except ValueError:
                return 0

        res["following"] = a.get("following", "") in ("1", "true")
        res["follower"] = a.get("follower", "") in ("1", "true")
        res["followers_count"] = _num("followers")
        res["followings_count"] = _num("followings")
        res["error_code"] = a.get("error_code", "")
        return res
