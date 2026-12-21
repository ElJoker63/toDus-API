# Funciones de la app oficial (v30102)

Esta página documenta las funciones añadidas o corregidas tras comparar la librería con la
APK oficial `cu.todus.android` (versión 30102). Todos los formatos de stanzas, namespaces,
destinos (`o`) y atributos coinciden con las clases `cu.todus.android.xmpp.*` de la app.

## Mensajería

```python
client = ToDusClient2("5350000000", password)
client.login()

# Responder citando el mensaje original (XEP-0297 <forwarded>, igual que la app)
client.send_message("5351111111", "¡De acuerdo!", reply_to={
    "id": "id_del_mensaje_original",
    "body": "texto original",
    "from": "5351111111",
})

# Reacciones (emoji vacío = quitar reacción)
client.send_reaction("5351111111", "id_del_mensaje", "👍")

# Menciones (offset/length sobre el cuerpo)
client.send_mention_message("id_grupo", "@Juan mira esto", [
    {"user": "5351111111", "offset": 0, "length": 5},
])

# Enlace con previsualización (linkInfo); auto_preview usa v3/preview
client.send_link_message("5351111111", "Mira https://todus.cu", "https://todus.cu", auto_preview=True)

# Indicador de escritura (csc = escribiendo, csp = pausa)
client.send_typing("5351111111", True)
client.send_typing("5351111111", False)

# Marcadores: rd = entregado, dd = leído
client.mark_as_delivered("5351111111", "id_msg")
client.mark_as_read("5351111111", ["id1", "id2"])

# Borrar un mensaje solo para mí (deletedowner)
client.delete_own_message("5351111111", "id_msg")
```

### Botones (todos los comandos oficiales)

```python
from todus.types import ButtonCommand
from todus.stanzas import extensions as ext

client.send_button_message("5351111111", "Menú", [
    {"text": "Enviar /start", "command": ButtonCommand.SEND, "data": "/start"},
    {"text": "Abrir web", "command": ButtonCommand.OPEN_WEB, "data": "https://todus.cu", "size": "0.5"},
    {"text": "Copiar código", "command": ButtonCommand.COPY_TO_CLIPBOARD, "data": "ABC123"},
    {"text": "Escribir", "command": ButtonCommand.PLACEHOLDER, "data": "Quiero ..."},
    {"text": "Enviar contacto", "command": ButtonCommand.PLACEHOLDER_CONTACT_SEND},
    {"text": "Abrir pantalla", "command": ButtonCommand.OPEN_APP_SCREEN, "data": "settings"},
    # Formulario por pasos (ButtonTemplate)
    {"text": "Registro", "template": {
        "placeholder": "Me llamo {1} y tengo {2} años",
        "steps": [ext.template_step(1, "Nombre", "Tu nombre"),
                  ext.template_step(2, "Edad", "", "number")],
        "auto_send": True}},
    # Atajo del bot (BotShortcut)
    {"text": "Añadir atajo", "shortcut": {"room_id": "bot@im.todus.cu", "label": "Menú", "btn_content": "/menu"}},
])
client.groups.send_buttons("id_grupo", "Menú", [...])
```

Los textos de más de 8192 caracteres se fragmentan automáticamente como la app, y el
listener reensambla los fragmentos recibidos (`chunk_fragments` en el mensaje final).

### Mensajes offline

La app oficial pide los mensajes pendientes con `t:offline` y confirma su recepción con
`t:offline:del`. `listen_messages()` lo hace automáticamente (`fetch_offline=True`).
También puedes descargarlos manualmente:

```python
pendientes = client.fetch_offline_messages(timeout=8)
```

Cada mensaje recibido se confirma con el ACK oficial `<tdack mi='id' o='tu_jid'/>`.

### Nuevos campos al recibir mensajes

`parse_todus_message()` añade: `reply`, `reply_to`, `mentions`, `reaction`, `call`,
`link_info`, `stream_video`, `status_existence`, `pub_edited`, `pubs_deleted`,
`group_config`, `group_affiliations`, `markers`, `delay_stamp`, `refresh_user_id`,
`sticker_url`, `sticker_json`, `edited_message_id`.

## Presencia

```python
client.set_online()      # <show>chat</show>
client.set_away()        # <show>xa</show>
client.set_unavailable()
```

## Grupos (MUC Light)

```python
g = client.groups
res = g.create("Mi grupo", members=["5351111111", "5352222222"], subject="Descripción")
gid = res["group_id"]

g.add_members(gid, ["5353333333"])          # td:g:add_occupant
g.promote_admin(gid, "5351111111")          # td:g:promote
g.demote_admin(gid, "5351111111")           # td:g:demote
g.expel_member(gid, "5352222222")           # x11 affiliation='none'
g.set_name(gid, "Nuevo nombre")             # x10 (ChangeGroupConfigsIQ)
g.set_avatar(gid, url_foto, url_miniatura)  # x10 picture / picture_thumbnail_url
g.get_members_list(gid)                     # {jid: afiliación}
g.get_invite_link_sync(gid)                 # x14 -> https://chat.todus.cu/<share-id>
g.join_by_link("https://chat.todus.cu/<share-id>")  # td:g:join
g.get_group_info_by_id(gid)["info"]         # td:g:info_by_id (JSON decodificado)
g.get_all_groups()                          # todus:muclight:my_mucs:2 paginado
```

Afiliaciones oficiales: `owner`, `admin`, `member`, `none`.

## Canales

Los JID de canal tienen la forma `<id>@ch`. Las publicaciones se codifican en Base64 URL-safe.

```python
client.subscribe_channel("micanal")
client.publish_text_to_channel("micanal@ch", "Hola suscriptores")
client.get_channel_publications("micanal@ch")["publications"]
client.get_channel_info_by_id("micanal@ch")["info"]
client.get_channel_subscribers("micanal@ch", limit=50)
client.get_channel_admins("micanal@ch")
client.promote_channel_admin("micanal@ch", "5351111111", rights=["publish"])
client.set_channel_admin_rights("micanal@ch", "5351111111", ["publish", "edit"])
client.demote_channel_admin("micanal@ch", "5351111111")
client.edit_channel_info("micanal@ch", name="Nombre", link="micanal", desc="...")
client.edit_channel_publication("micanal@ch", "pub_id", {"first": {...}, "second": []})
client.delete_channel_publications("micanal@ch", ["pub1", "pub2"])
client.add_channel_subscribers("micanal@ch", ["5351111111"])
client.remove_channel_subscriber("micanal@ch", "5351111111")
```

## Contactos (roster)

```python
client.get_full_roster()                       # todus:roster:list:2 paginado
client.sync_contacts({"5351111111": "Juan"})   # todus:roster:update (CBOR + Base64)
client.delete_contacts(["5351111111"])         # todus:roster:delete
client.get_roster_hash()
client.get_roster_version()
client.get_users_info(["5351111111"])["users"]
```

## Privacidad y bloqueos

Valores oficiales: `all`, `contacts`, `none` (se aceptan `everyone`/`nobody` como alias).

```python
client.set_profile_privacy(profile_photo="contacts", last="none", info="all")
client.set_group_privacy("contacts", exceptions=["5351111111"])
client.get_block_list()   # atributo blist
```

## Otros

```python
client.register_push_token(firebase_token)  # todus:fb:push
client.get_update_info()                    # todus:version:getupdateinfo
client.get_turn_credentials()               # todus:turn:cred (JSON decodificado)
client.get_last_seen("5351111111")["last"]  # milisegundos, -1 si no disponible
client.get_people_near()                    # tnearp:find con distancia/alias/foto
client.check_credentials(phone, password)   # v2/auth/check
```

## Estados (historias) con formato oficial

```python
client.publish_text_status("Hola a todos", background_color=-14575885)
client.publish_image_status(open("foto.jpg", "rb").read(), text="Mi foto")
client.publish_video_status(url, size, duration=12, thumbnail=blurhash)
client.get_status(status_id)["content"]  # StatusContent decodificado
```

## Llamadas (señalización WebRTC)

Comandos oficiales: `CALL`, `PICKED`, `OFFER`, `ANSWER`, `ICE`, `CONFIG`, `REJECT`, `END`,
`CHECKING_REQUEST`, `CHECKING_RESPONSE`. El `content` es un `CallContent` en JSON+Base64.

```python
client.start_call("5351111111", video=True)
client.send_call_offer("5351111111", sdp)
client.send_ice_candidate("5351111111", candidate)
client.send_call_config("5351111111", "MIC", False)
client.end_call("5351111111")
```

Las señales entrantes llegan al callback de `listen_messages()` con `msg["call_status"]["decoded"]`.

## Notificaciones entrantes adicionales

- `offline_end`: fin de la entrega de mensajes offline (`<todus_end_offline/>`).
- `channel_publication`: nueva publicación de canal en tiempo real (`publ` decodificado).
- `channel_added`: te añadieron a un canal (`todus:ch:added`).

## REST

| Método | Endpoint oficial |
|---|---|
| `get_sticker_packs()` / `get_sticker_pack_info()` | `auth.todus.cu/v1/stickers/...` (protobuf) |
| `report_message(id, reason, description, to)` | `auth.todus.cu/v1/report` |
| `get_link_preview(url)` | `auth.todus.cu/v3/preview` |
| `check_app_version(beta=False)` | `client.todus.cu/todus/release/{rel,bet}/latest` |
| `get_linked_devices()` / `link_device(url)` / `logout_linked_device(id)` | `client.todus.cu/{list,logout}` |
| `get_certified_info()` / `get_certified_info_or_error()` | `chat.todus.cu/card/info/{uid}`, `info/{uid}` |
| Catálogo: `get_my_shop`, `get_shop`, `get_product`, `add_product`, `update_product`, `delete_product`, `share_product`, `request_product`, `search_catalog_tags`, `search_products_by_tag` | `todus.cu/catalog/...` |
