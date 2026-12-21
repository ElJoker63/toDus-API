"""Mixin para interacciones de Privacidad de ToDus."""

from ..stanzas import privacy

class ToDusPrivacyMixin:
    """Mixin que añade capacidades de Privacidad a los clientes ToDus."""

    def get_profile_privacy(self) -> dict:
        """Obtiene la configuración de privacidad de tu perfil de forma síncrona."""
        stanza = privacy.get_profile_privacy()
        res = self.send_iq_and_wait(stanza)
        attrs = res.get("query_attr", {})
        return {k: attrs[k] for k in ("profile_photo", "last", "info") if k in attrs}

    def set_profile_privacy(self, profile_photo: str = "everyone", last: str = "everyone", info: str = "everyone") -> str:
        """Configura la privacidad de tu perfil."""
        stanza = privacy.set_profile_privacy(profile_photo, last, info)
        return self.send_stanza(stanza)

    def get_group_privacy(self) -> dict:
        """Obtiene la configuración de quién te puede añadir a grupos de forma síncrona."""
        stanza = privacy.get_group_privacy()
        res = self.send_iq_and_wait(stanza)
        attrs = res.get("query_attr", {})
        exceptions = attrs.get("exceptions", "")
        return {"who_can": attrs.get("who_can", ""), "exceptions": [e for e in exceptions.split(",") if e]}

    def set_group_privacy(self, who_can: str = "everyone", exceptions: str | list[str] = "") -> str:
        """Configura quién te puede añadir a grupos."""
        stanza = privacy.set_group_privacy(who_can, exceptions)
        return self.send_stanza(stanza)
