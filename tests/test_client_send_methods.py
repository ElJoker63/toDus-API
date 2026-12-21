"""Todos los métodos de envío de ToDusClient2 funcionan en privado y en grupo."""

import contextlib
import re

import pytest

from todus import ToDusClient2
from todus.types import FileType


@pytest.fixture
def client(monkeypatch):
    c = ToDusClient2("5351234567", "pw", use_cache=False)
    c.token = "x.y.z"
    sent = []

    class Sock:
        def send(self, data):
            sent.append(data.decode())
        sendall = send

    @contextlib.contextmanager
    def session(token, reuse=True):
        yield Sock()

    monkeypatch.setattr(c, "_xmpp_session", session)
    monkeypatch.setattr(c, "send_stanza", lambda x: sent.append(x) or "id")
    monkeypatch.setattr(c, "send_iq_and_wait", lambda x, timeout=15: sent.append(x) or {"type": "result", "query_attr": {}, "items": []})
    c._sent = sent
    return c


TARGETS = [("5351111111", "c"), ("grupo1", "gc")]


@pytest.mark.parametrize("to,typ", TARGETS)
def test_every_send_method(client, to, typ):
    calls = [
        lambda: client.send_message(to, "hola", reply_to={"id": "o", "body": "b", "from": "5352222222"}),
        lambda: client.send_message(to, "x" * 9000),
        lambda: client.edit_message(to, "nuevo", "m1"),
        lambda: client.delete_message(to, "m1"),
        lambda: client.send_file_message(to, "https://s/f", FileType.FILE, "cap", "a.pdf", 3, reply_to="o"),
        lambda: client.send_image_message(to, "https://s/i", "i.jpg", 3, 1, 2, "T", "cap", reply_to="o"),
        lambda: client.send_image_message_simple(to, "https://s/i", "i.jpg", 3),
        lambda: client.send_video_message(to, "https://s/v", "v", "v.mp4", 3, 4, 5, 6, "T"),
        lambda: client.send_sticker_message(to, "s", "n", "p", "h", sticker_url="https://s/s.webp", sticker_size=4),
        lambda: client.send_location_message(to, 1.0, 2.0, reply_to="o"),
        lambda: client.send_voice_message(to, "https://s/o", "vo", 3, 4, reply_to="o"),
        lambda: client.send_audio_message(to, "https://s/a", "a", "a.mp3", 3, 4, reply_to="o"),
        lambda: client.send_gif_message(to, "https://s/g", "g", "g.gif", 3, reply_to="o"),
        lambda: client.forward_message(to, "5352222222", "orig", reply_to="o"),
        lambda: client.send_button_message(to, "Elige", [{"text": "A", "data": "a"}]),
        lambda: client.send_contact_message(to, "c", "Ana", "5353333333"),
        lambda: client.send_event_message(to, "T", 1, 2, False, "ics"),
        lambda: client.send_reaction(to, "m1", "👍"),
        lambda: client.send_mention_message(to, "@a hola", [{"user": "5352222222", "offset": 0, "length": 2}]),
        lambda: client.send_link_message(to, "mira", "https://x.cu", title="X"),
        lambda: client.delete_own_message(to, "m1"),
        lambda: client.send_typing(to, True),
        lambda: client.mark_as_read(to, ["m1", "m2"]),
        lambda: client.mark_as_delivered(to, "m1"),
    ]
    for i, call in enumerate(calls):
        before = len(client._sent)
        call()
        new = client._sent[before:]
        assert new, f"llamada {i} no envió nada"
        for xml in new:
            if xml.startswith("<m"):
                assert re.search(r"<m [^>]*t='" + typ + "'", xml), f"llamada {i}: tipo incorrecto en {xml[:120]}"
                if typ == "gc":
                    assert "@muclight.im.todus.cu" in xml


def test_every_group_client_method(client):
    g = client.groups
    gid = "grupo1"
    calls = [
        lambda: g.send_message(gid, "hola"),
        lambda: g.send_file(gid, "https://s/f", "a.pdf", 3, "cap"),
        lambda: g.send_image(gid, "https://s/i", "i.jpg", 3, 1, 2, "T", "cap"),
        lambda: g.send_video(gid, "https://s/v", "v", "v.mp4", 3, 4, 5, 6, "T"),
        lambda: g.send_sticker(gid, "s", "n", "p", "h"),
        lambda: g.send_contact(gid, "c", "Ana", "5353333333"),
        lambda: g.send_location(gid, 1.0, 2.0),
        lambda: g.send_event(gid, "T", 1, 2, False, "ics"),
        lambda: g.send_voice(gid, "https://s/o", "vo", 3, 4),
        lambda: g.send_audio(gid, "https://s/a", "a", "a.mp3", 3, 4),
        lambda: g.send_gif(gid, "https://s/g", "g", "g.gif", 3),
        lambda: g.forward_message(gid, "5352222222", "orig"),
        lambda: g.send_buttons(gid, "Elige", [{"text": "A", "data": "a"}]),
        lambda: g.send_link(gid, "mira", "https://x.cu"),
        lambda: g.send_reaction(gid, "m1", "👍"),
        lambda: g.send_mention_message(gid, "@a", [{"user": "5352222222", "offset": 0, "length": 2}]),
        lambda: g.edit_message(gid, "x", "m1"),
        lambda: g.delete_message(gid, "m1"),
        lambda: g.set_name(gid, "Nombre"),
        lambda: g.set_subject(gid, "Desc"),
        lambda: g.set_avatar(gid, "https://s/p.jpg", "https://s/t.jpg"),
        lambda: g.get_invite_link(gid),
        lambda: g.revoke_invite_link(gid),
        lambda: g.get_members(gid),
        lambda: g.set_member_role(gid, "5352222222", "admin"),
        lambda: g.kick_member(gid, "5352222222"),
        lambda: g.promote_admin(gid, "5352222222"),
        lambda: g.demote_admin(gid, "5352222222"),
        lambda: g.join(gid),
        lambda: g.leave(gid),
        lambda: g.create("Nuevo", ["5352222222"], subject="d"),
        lambda: g.join_by_link("https://chat.todus.cu/abc"),
        lambda: g.add_members(gid, ["5352222222"]),
        lambda: g.expel_member(gid, "5352222222"),
        lambda: g.get_members_list(gid),
        lambda: g.get_invite_link_sync(gid),
        lambda: g.update_config(gid, name="N", picture="https://s/p.jpg"),
        lambda: g.get_group_info_by_id(gid),
        lambda: g.get_group_info_by_link("https://chat.todus.cu/abc"),
        lambda: g.get_group_list_paginated(),
        lambda: g.get_all_groups(),
    ]
    for i, call in enumerate(calls):
        before = len(client._sent)
        call()
        assert len(client._sent) > before, f"método {i} no envió nada"
        for xml in client._sent[before:]:
            if xml.startswith("<m"):
                assert "t='gc'" in xml and "grupo1@muclight.im.todus.cu" in xml, f"método {i}: {xml[:120]}"


def test_every_other_xmpp_method(client):
    ch = "micanal@ch"
    calls = [
        lambda: client.get_my_channels(), lambda: client.get_my_channels_paginated(),
        lambda: client.get_channel_info("micanal"), lambda: client.get_channel_info_by_id(ch),
        lambda: client.get_channel_publications(ch), lambda: client.get_channel_publication(ch, "p1"),
        lambda: client.get_channel_subscribers(ch), lambda: client.get_channel_admins(ch),
        lambda: client.promote_channel_admin(ch, "5352222222", ["a"]), lambda: client.demote_channel_admin(ch, "5352222222"),
        lambda: client.set_channel_admin_rights(ch, "5352222222", ["a"]), lambda: client.edit_channel_info(ch, name="N"),
        lambda: client.edit_channel_publication(ch, "p1", {"a": 1}), lambda: client.delete_channel_publications(ch, ["p1"]),
        lambda: client.add_channel_subscribers(ch, ["5352222222"]), lambda: client.remove_channel_subscriber(ch, "5352222222"),
        lambda: client.publish_text_to_channel(ch, "hola"), lambda: client.publish_to_channel(ch, {"a": 1}),
        lambda: client.create_channel("N", "n"), lambda: client.subscribe_channel(ch), lambda: client.leave_channel(ch),
        lambda: client.get_last_seen("5352222222"), lambda: client.block_user("5352222222"),
        lambda: client.unblock_user("5352222222"), lambda: client.get_block_list(), lambda: client.get_block_list_paginated(),
        lambda: client.get_profile_privacy(), lambda: client.set_profile_privacy("all", "contacts", "none"),
        lambda: client.get_group_privacy(), lambda: client.set_group_privacy("contacts", ["5352222222"]),
        lambda: client.get_roster(), lambda: client.get_full_roster(), lambda: client.add_contact("5352222222", "Ana"),
        lambda: client.delete_contact("5352222222"), lambda: client.delete_contacts(["5352222222"]),
        lambda: client.sync_contacts({"5352222222": "Ana"}), lambda: client.get_roster_hash(),
        lambda: client.get_roster_version(), lambda: client.set_roster_version(3),
        lambda: client.get_todus_id("5352222222"), lambda: client.edit_todus_id("nuevo"),
        lambda: client.set_todus_id("nuevo"), lambda: client.get_users_info(["5352222222"]),
        lambda: client.set_online(), lambda: client.set_away(), lambda: client.set_unavailable(),
        lambda: client.register_push_token("tok"), lambda: client.get_update_info(),
        lambda: client.set_location(1.0, 2.0), lambda: client.hide_location(), lambda: client.get_people_near(),
        lambda: client.get_near_status(), lambda: client.publish_status({"a": 1}), lambda: client.publish_text_status("hola"),
        lambda: client.publish_video_status("https://s/v", 3), lambda: client.delete_status("s1"),
        lambda: client.get_status("s1"), lambda: client.follow_user("5352222222"), lambda: client.unfollow_user("5352222222"),
        lambda: client.get_followers(), lambda: client.get_following(), lambda: client.get_follower_info("5352222222"),
        lambda: client.request_turn_credentials(), lambda: client.get_turn_credentials(),
        lambda: client.start_call("5352222222", video=True), lambda: client.pickup_call("5352222222"),
        lambda: client.send_call_offer("5352222222", "sdp"), lambda: client.send_call_answer("5352222222", "sdp"),
        lambda: client.send_ice_candidate("5352222222", "c"), lambda: client.send_call_config("5352222222", "MIC", False),
        lambda: client.end_call("5352222222"), lambda: client.reject_call("5352222222"),
    ]
    for i, call in enumerate(calls):
        before = len(client._sent)
        call()
        assert len(client._sent) > before, f"método {i} no envió nada"


def test_every_rest_method(monkeypatch):
    from todus import proto
    c = ToDusClient2("5351234567", "pw", use_cache=False)
    c.token = "x.y.z"
    reqs = []

    class Resp:
        def __init__(self, url):
            self.status_code = 200
            self.url = url
            if "stickers/packs" in url:
                self.content = proto.encode_message([(1, proto.encode_message([(1, "T"), (2, "n")]))])
                self.headers = {"Content-Type": "application/x-protobuf"}
            elif "stickers/info" in url:
                self.content = proto.encode_message([(1, "T"), (2, "n")])
                self.headers = {"Content-Type": "application/x-protobuf"}
            else:
                self.content = b'{"sessions": [], "ok": true}'
                self.headers = {"Content-Type": "application/json"}
            self.text = self.content.decode("latin-1")

        def raise_for_status(self):
            pass

        def json(self):
            import json
            return json.loads(self.content)

    def request(method, url, **kw):
        reqs.append((method, url, kw.get("json")))
        return Resp(url)

    monkeypatch.setattr(c.session, "request", request)
    assert c.get_sticker_packs()["packs"][0]["name"] == "n"
    assert c.get_sticker_pack_info("n")["title"] == "T"
    assert c.get_certified_info("u") and c.get_certified_info_or_error("u")
    assert c.subscribe_certified("u") and c.unsubscribe_certified("u")
    assert c.get_linked_devices() == [] and c.link_device("https://client.todus.cu/x")
    assert c.logout_linked_device("s1")
    assert c.report_message("m1", "spam", "d", to="5352222222@im.todus.cu")
    assert c.get_link_preview("https://x.cu") and c.check_app_version() and c.check_apklis_version()
    for fn in (lambda: c.get_catalog_version(), lambda: c.get_my_shop(), lambda: c.get_shop("juan"),
               lambda: c.get_product("juan", 1), lambda: c.add_product("P", 1.5), lambda: c.update_product(1, "P", 2),
               lambda: c.delete_product(1), lambda: c.share_product(1), lambda: c.request_product(1),
               lambda: c.search_catalog_tags("juan"), lambda: c.search_products_by_tag("juan", "ropa")):
        assert isinstance(fn(), dict)
    verbs = {(m, u.rsplit("/catalog/", 1)[-1]) for m, u, _ in reqs if "/catalog/" in u}
    assert ("PUT", "product") in verbs and ("PATCH", "product/1") in verbs and ("DELETE", "product/1") in verbs
    report = [j for m, u, j in reqs if u.endswith("/v1/report")][0]
    assert set(report) == {"message", "to", "cause", "description"}
    assert any(u == "https://client.todus.cu/todus/release/rel/latest" for _, u, _ in reqs)
