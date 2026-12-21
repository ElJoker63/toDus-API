"""Tipos y enumeraciones de ToDus."""

from enum import IntEnum, StrEnum


class FileType(IntEnum):
    """Tipos de archivo soportados por ToDus."""
    FILE = 0
    VOICE = 1
    AUDIO = 2
    VIDEO = 3
    PICTURE = 4
    PROFILE = 5
    PROFILE_THUMBNAIL = 6
    PRODUCT = 7
    BACKUP = 8
    NEWS = 9
    STREAM_VIDEO = 10
    STATUS_IMAGE = 11


class ChatState(StrEnum):
    """Estados de chat XEP-0085."""
    COMPOSING = "composing"
    PAUSED = "paused"
    ACTIVE = "active"
    GONE = "gone"
    INACTIVE = "inactive"


class MessageType(StrEnum):
    """Tipos de mensaje XMPP."""
    CHAT = "chat"
    GROUPCHAT = "groupchat"
    ERROR = "error"
    HEADLINE = "headline"
    NORMAL = "normal"


class PresenceShow(StrEnum):
    """Estados de presencia XMPP."""
    CHAT = "chat"
    AWAY = "away"
    XA = "xa"
    DND = "dnd"


class ButtonSize(StrEnum):
    """Tamaños de botón interactivo."""
    FULL = "0.82"
    HALF = "0.5"


class ButtonCommand(StrEnum):
    """Comandos de botón reconocidos por la app oficial (``ChatButtonsFunctionality``).

    Contenido (``data`` / ``btn_msg_c``) esperado por cada comando:
      * ``SEND``: texto que el usuario enviará al pulsar.
      * ``OPEN_WEB``: URL a abrir.
      * ``COPY_TO_CLIPBOARD``: texto a copiar.
      * ``OPEN_APP_SCREEN``: ruta/pantalla de la app a abrir.
      * ``PLACEHOLDER``: texto que se coloca en la caja de escritura.
      * ``PLACEHOLDER_SEND``: JSON ``ButtonTemplate`` (formulario por pasos).
      * ``PLACEHOLDER_CONTACT_SEND``: solicita al usuario enviar un contacto.
      * ``ADD_SHORTCUT``: JSON ``BotShortcut`` (atajo del bot).
    """
    SEND = "cmd_type_send"
    OPEN_WEB = "cmd_open_web"
    COPY_TO_CLIPBOARD = "cmd_copy_to_clipboard"
    OPEN_APP_SCREEN = "cmd_open_app_screen"
    PLACEHOLDER = "cmd_placeholder"
    PLACEHOLDER_SEND = "cmd_placeholder_send"
    PLACEHOLDER_CONTACT_SEND = "cmd_placeholder_contact_send"
    ADD_SHORTCUT = "cmd_add_shortcut"
    # Alias de compatibilidad (los valores antiguos cmd_type_url / cmd_type_copy no
    # existen en la app oficial y se redirigen a sus equivalentes reales)
    URL = "cmd_open_web"
    COPY = "cmd_copy_to_clipboard"
    # La app oficial no tiene un comando de llamada; se conserva por compatibilidad,
    # pero la app ignora los botones con este comando.
    CALL = "cmd_type_call"


class TemplateFieldType(StrEnum):
    """Tipos de campo de un paso de ``ButtonTemplate`` (``TemplateContent``)."""
    TEXT = "text"
    NUMBER = "number"
    CONTACT = "contact"


class ShortcutLocation(StrEnum):
    """Ubicaciones de un atajo de bot (``BotShortcut.location``)."""
    ATTACHMENT_SELECTOR = "location_attachment_selector"
    HOME_FLOATING = "location_home_floating"
