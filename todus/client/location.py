"""Mixin para interacciones de Ubicación (Near) de ToDus."""

from ..stanzas import location

class ToDusLocationMixin:
    """Mixin que añade capacidades de Ubicación a los clientes ToDus."""

    def set_location(self, lat: float, lon: float) -> str:
        """Comparte tu ubicación geográfica en el sistema 'Cerca de mí'."""
        stanza = location.set_location(lat, lon)
        return self.send_stanza(stanza)

    def hide_location(self) -> str:
        """Oculta tu ubicación para no aparecer en 'Cerca de mí'."""
        stanza = location.hide_location()
        return self.send_stanza(stanza)

    def get_people_near(self, limit: int = 20, offset: int = 0) -> list[dict]:
        """Busca personas cerca de tu ubicación actual de forma síncrona."""
        stanza = location.get_people_near(limit, offset)
        res = self.send_iq_and_wait(stanza)
        # Respuesta oficial: <user dist='..' pic='..' alias='..' desc='..'>jid</user>
        people = []
        for item in res.get("items", []):
            if item.get("tag") != "user":
                continue
            attrs = item.get("attrs", {})
            jid = item.get("text", "")
            try:
                dist = float(attrs.get("dist", "0") or 0)
            except ValueError:
                dist = 0.0
            people.append({
                "jid": jid,
                "phone": jid.split("@")[0],
                "distance": dist,
                "picture": attrs.get("pic", ""),
                "alias": attrs.get("alias", ""),
                "description": attrs.get("desc", ""),
            })
        return people

    def get_near_status(self) -> dict:
        """Obtiene tu configuración actual de visibilidad de ubicación de forma síncrona."""
        stanza = location.get_near_status()
        res = self.send_iq_and_wait(stanza)
        attrs = res.get("query_attr", {})
        value = attrs.get("is_show_in", "")
        return {"is_show_in": value in ("1", "true"), "status": value}
