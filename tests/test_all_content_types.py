"""Ida y vuelta de TODOS los tipos de contenido (privado y grupo) contra el parser."""

import json

import pytest

from todus import stanza, parser
from todus.stanzas import extensions as ext
from todus.types import ButtonCommand

U = "5351111111@im.todus.cu"
G = "g1@muclight.im.todus.cu"


def rt(xml):
    p = parser.parse_todus_message(xml)
    assert p["raw"] == xml
    return p


@pytest.mark.parametrize("to,typ", [(U, "c"), (G, "gc")])
def test_text_reply_mentions(to, typ):
    reply = {"id": "o1", "body": "original", "from": "5352222222"}
    xml = stanza.message(to, "hola <&> 'x'", msg_id="m1", reply_to=reply, msg_type=typ,
                         mentions=[{"user": "5352222222", "offset": 0, "length": 4}])
    p = rt(xml)
    assert (p["body"], p["type"], p["reply"]["body"], p["mentions"][0]["length"]) == ("hola <&> 'x'", typ, "original", 4)


def test_private_media_types():
    assert rt(stanza.file_message(U, "https://s/f", 0, "cap", file_name="a.pdf", file_size=9))["file_name"] == "a.pdf"
    p = rt(stanza.image_message(U, "https://s/i", "i.jpg", 5, 10, 20, "TH", "foto"))
    assert (p["url"], p["image_width"], p["image_height"], p["body"]) == ("https://s/i", 10, 20, "foto")
    assert rt(stanza.image_message_simple(U, "https://s/i", "i.jpg", 5))["url"] == "https://s/i"
    p = rt(stanza.video_message(U, "https://s/v", "v1", "v.mp4", 7, 3, 4, 5, "TH", info_text="txt"))
    assert (p["video_url"], p["video_duration"], p["body"]) == ("https://s/v", 3, "txt")
    p = rt(stanza.voice_message(U, "https://s/o", "vo", 8, 2, "ws"))
    assert (p["voice_url"], p["voice_duration"], p["voice_wave_sample"]) == ("https://s/o", 2, "ws")
    assert rt(stanza.audio_message(U, "https://s/a", "a1", "a.mp3", 9, 60))["audio_duration"] == 60
    assert rt(stanza.gif_message(U, "https://s/g", "g1", "g.gif", 3, 1, 2, "T"))["gif_url"] == "https://s/g"
    assert rt(stanza.contact_message(U, "c1", "Ana", "5353333333"))["contact_phone"] == "5353333333"
    assert rt(stanza.sticker_message(U, "s1", "n", "pack", "h"))["sticker_pack"] == "pack"
    p = rt(stanza.location_message(U, 23.1, -82.3, 15, "La Habana"))
    assert (p["location_lat"], p["location_text"]) == (23.1, "La Habana")
    p = rt(stanza.event_message(U, "e1", "Cumple", 1, 2, True, "BEGIN:VCALENDAR"))
    assert (p["event_title"], p["event_all_day"], p["event_ics"]) == ("Cumple", True, "BEGIN:VCALENDAR")
    assert rt(stanza.forward_message(U, "5352222222", "orig"))["forward_from"] == "5352222222"
    assert rt(stanza.edit_message(U, "nuevo", "m1"))["edited_message_id"] == "m1"
    assert rt(stanza.delete_message(U, "m1"))["deleted"] == "m1"
    assert rt(stanza.deleted_owner_message(U, "m1"))["deleted_owner"] == "m1"
    assert rt(stanza.refresh_todus_id("nuevo", user_id="u"))["refresh_todus_id"] == "nuevo"
    assert rt(stanza.status_existence_message(U, "st1"))["status_existence"]["status_id"] == "st1"


def test_group_media_types():
    assert rt(stanza.group_file_message(G, "https://s/f", "a.pdf", 9))["type"] == "gc"
    assert rt(stanza.group_image_message(G, "https://s/i", "i.jpg", 5, 1, 2))["url"] == "https://s/i"
    assert rt(stanza.group_video_message(G, "https://s/v", "v", "v.mp4", 1, 2, 3, 4, "T"))["video_url"] == "https://s/v"
    assert rt(stanza.group_voice_message(G, "https://s/o", "vo", 1, 2))["voice_url"] == "https://s/o"
    assert rt(stanza.group_audio_message(G, "https://s/a", "a", "a.mp3", 1, 2))["audio_url"] == "https://s/a"
    assert rt(stanza.group_gif_message(G, "https://s/g", "g", "g.gif", 1))["gif_url"] == "https://s/g"
    assert rt(stanza.group_contact_message(G, "c", "Ana", "5353333333"))["contact_name"] == "Ana"
    assert rt(stanza.group_sticker_message(G, "s", "n", "p", "h"))["sticker_id"] == "s"
    assert rt(stanza.group_location_message(G, 1.5, 2.5))["location_lon"] == 2.5
    assert rt(stanza.group_event_message(G, "e", "T", 1, 2, False, "ics"))["event_title"] == "T"
    assert rt(stanza.group_forward_message(G, "5352222222", "o"))["forward_id"] == "o"
    assert rt(stanza.group_edit_message(G, "x", "m1"))["body"] == "x"
    assert rt(stanza.group_delete_message(G, "m1"))["deleted"] == "m1"
    assert rt(stanza.group_deleted_owner_message(G, "m1"))["deleted_owner"] == "m1"
    assert rt(stanza.group_link_message(G, "mira", "https://x.cu"))["link_info"]["entity"]["url"] == "https://x.cu"
    assert rt(stanza.group_call_message(G, "MISSED", "c1"))["call"]["state"] == "MISSED"
    assert rt(stanza.group_image_message_simple(G, "https://s/i", "i.jpg", 1))["type"] == "gc"


@pytest.mark.parametrize("to,builder", [(U, stanza.button_message), (G, stanza.group_button_message)])
def test_buttons_all_official_commands(to, builder):
    steps = [ext.template_step(1, "Nombre", "Tu nombre"), ext.template_step(2, "Edad", "", "number")]
    buttons = [
        {"text": "Enviar", "command": ButtonCommand.SEND, "data": "/start"},
        {"text": "Web", "command": ButtonCommand.OPEN_WEB, "data": "https://todus.cu", "size": 0.5},
        {"text": "Copiar", "command": ButtonCommand.COPY_TO_CLIPBOARD, "data": "codigo"},
        {"text": "Pantalla", "command": ButtonCommand.OPEN_APP_SCREEN, "data": "settings"},
        {"text": "Escribir", "command": ButtonCommand.PLACEHOLDER, "data": "Hola bot"},
        {"text": "Form", "template": {"placeholder": "Soy {1}, {2} años", "steps": steps, "auto_send": True}},
        {"text": "Contacto", "command": ButtonCommand.PLACEHOLDER_CONTACT_SEND},
        {"text": "Atajo", "shortcut": {"room_id": "bot@im.todus.cu", "label": "Menú", "btn_content": "/menu"}},
    ]
    xml = builder(to, "Elige", buttons)
    p = rt(xml)
    assert p["type"] == ("gc" if to == G else "c")
    cmds = [b["command"] for b in p["buttons"]]
    assert cmds == ["cmd_type_send", "cmd_open_web", "cmd_copy_to_clipboard", "cmd_open_app_screen",
                    "cmd_placeholder", "cmd_placeholder_send", "cmd_placeholder_contact_send", "cmd_add_shortcut"]
    form = json.loads(p["buttons"][5]["data"])
    assert form["autoSend"] is True and form["msgSteps"][1]["type"] == "number"
    assert json.loads(p["buttons"][7]["data"])["roomId"] == "bot@im.todus.cu"
    assert p["buttons"][1]["size"] == "0.5" and p["body"] == "Elige"


def test_legacy_button_aliases_map_to_official():
    assert ButtonCommand.URL == "cmd_open_web" and ButtonCommand.COPY == "cmd_copy_to_clipboard"


def test_long_text_is_chunked_like_app():
    body = "a" * 8192 + "b" * 10
    pieces = stanza.chunked_messages(U, body, msg_id="orig")
    assert len(pieces) == 2
    parts = [parser.parse_todus_message(x) for x in pieces]
    assert [(p["chunk_msg"], p["chunk_index"], p["chunk_total"]) for p in parts] == [("orig", 1, 2), ("orig", 2, 2)]
    assert parts[0]["id"] != "orig" and "".join(p["body"] for p in parts) == body
    assert len(stanza.chunked_messages(U, "corto")) == 1


def test_listener_reassembles_chunks():
    import threading
    from todus import ToDusClient2
    from todus.client.message import ToDusMessageMixin
    c = ToDusClient2("5351234567", "pw", use_cache=False)
    xml = "".join(x.replace("<m ", "<m f='5351111111@im.todus.cu/r' ", 1)
                  for x in stanza.chunked_messages("5351234567@im.todus.cu", "x" * 9000, msg_id="big"))

    class S:
        sent = []
        def send(self, d):
            self.sent.append(d.decode())

    sock, stop, got, chunks = S(), threading.Event(), [], [xml]
    c._recv_all = lambda s: chunks.pop(0) if chunks else (stop.set() or "")
    c._keepalive_worker = lambda *a, **k: None
    ToDusMessageMixin._listen_loop(c, sock, got.append, stop_event=stop, fetch_offline=False)
    assert len(got) == 1 and got[0]["id"] == "big" and len(got[0]["body"]) == 9000
    assert sum("<tdack" in s for s in sock.sent) == 2
