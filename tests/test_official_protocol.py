"""Tests de formatos verificados contra la APK oficial de ToDus (v30102)."""

import base64
import json

from todus import stanza, parser, util, cbor
from todus.parser import IncrementalParser
from todus.stanzas import (
    block, privacy, push, version, roster, location, last, channels, channel_admin, extensions,
)


def test_ack_official_format():
    assert stanza.ack("m1", "5351111111@im.todus.cu") == "<tdack mi='m1' o='5351111111@im.todus.cu'/>"
    assert "xmlns" not in stanza.ack("m1")


def test_markers_multiple_and_group_type():
    xml = stanza.markers("g1@muclight.im.todus.cu", [("received", "a"), ("read", "b"), ("acknowledged", "c")], msg_id="x")
    assert "t='gc'" in xml
    assert "<rd xmlns='x8' i='a'/>" in xml
    assert "<dd xmlns='x8' i='b'/>" in xml
    assert "<ak xmlns='x8' i='c'/>" in xml


def test_offline_queries():
    assert "xmlns='t:offline'" in stanza.offline_query("q")
    xml = stanza.offline_delete(["a", "b"], "q2")
    assert "<query xmlns='t:offline:del'><id>a</id><id>b</id></query>" in xml


def test_reply_uses_forwarded_xep0297():
    xml = stanza.message("5352222222@im.todus.cu", "hola", msg_id="m1",
                         reply_to={"id": "orig", "body": "texto", "from": "5353333333"})
    assert "<forwarded xmlns='urn:xmpp:forward:0'>" in xml
    assert "<delay xmlns='urn:xmpp:delay' stamp='" in xml
    assert "i='orig'" in xml and "reply:n" not in xml
    parsed = parser.parse_todus_message(xml)
    assert parsed["body"] == "hola"
    assert parsed["reply_to"] == "orig"
    assert parsed["reply"]["body"] == "texto"


def test_incremental_parser_handles_nested_messages():
    xml = stanza.message("5352222222@im.todus.cu", "uno", msg_id="m1", reply_to={"id": "o1", "body": "x"})
    xml += "<m o='a@im.todus.cu' i='m2' t='c'><b>dos</b></m>"
    p = IncrementalParser()
    out = p.feed(xml[:40])
    out += p.feed(xml[40:])
    assert [m["id"] for m in out] == ["m1", "m2"]
    assert out[0]["body"] == "uno"


def test_chunk_and_button_attrs():
    assert "msgId='big1'" in stanza.chunk_message("a@im.todus.cu", "x", "big1", 0, 2)
    xml = stanza.button_message("a@im.todus.cu", "t", [{"text": "Ok", "description": "d"}])
    assert "btn_d='d'" in xml
    parsed = parser.parse_todus_message(xml)
    assert parsed["buttons"][0]["text"] == "Ok"
    assert parsed["buttons"][0]["description"] == "d"


def test_new_extensions_roundtrip():
    xml = stanza.reaction_message("a@im.todus.cu", "target1", "👍", msg_id="r1")
    p = parser.parse_todus_message(xml)
    assert p["reaction"]["target_id"] == "target1" and p["reaction"]["emoji"] == "👍"

    xml = stanza.mention_message("g@muclight.im.todus.cu", "@juan hola", [{"user": "5351111111", "offset": 0, "length": 5}])
    p = parser.parse_todus_message(xml)
    assert p["mentions"][0]["user"] == "5351111111@im.todus.cu"
    assert p["type"] == "gc"

    xml = stanza.link_message("a@im.todus.cu", "mira", "https://x.cu", title="X")
    p = parser.parse_todus_message(xml)
    assert p["link_info"]["entity"]["url"] == "https://x.cu"

    xml = stanza.call_message("a@im.todus.cu", "MISSED", "c1")
    assert parser.parse_todus_message(xml)["call"]["call_id"] == "c1"


def test_chat_state_parse():
    assert parser.parse_todus_message(stanza.chat_state("a@im.todus.cu", "composing"))["chat_state"] == "composing"
    assert parser.parse_todus_message(stanza.chat_state("a@im.todus.cu", "paused"))["chat_state"] == "paused"


def test_receipt_parse_semantics():
    p = parser.parse_todus_message(stanza.receipt("a@im.todus.cu", "m9"))
    assert p["receipt_type"] == "delivered" and p["receipt"] == "m9"
    p = parser.parse_todus_message(stanza.read_receipt("a@im.todus.cu", "m9"))
    assert p["receipt_type"] == "read"


def test_block_privacy_push_version_namespaces():
    assert "o='im.todus.cu'" in block.block_user("5351111111@im.todus.cu")
    assert "contact='5351111111'" in block.unblock_user("5351111111@im.todus.cu")
    xml = privacy.set_profile_privacy("everyone", "contacts", "nobody")
    assert "profile_photo='all'" in xml and "last='contacts'" in xml and "info='none'" in xml
    assert "o='im.todus.cu'" in xml
    assert "exceptions='a,b'" in privacy.set_group_privacy("contacts", ["a", "b"])
    assert "<query xmlns='todus:fb:push'><push_id>tok</push_id></query>" in push.register_push("tok")
    assert "todus:version:getupdateinfo" in version.get_update_info()
    assert " o=" not in location.set_location(1.0, 2.0)
    assert "todus:last:2" in last.get_last_seen("5351111111@im.todus.cu")


def test_roster_official():
    assert "todus:roster:list:2" in roster.get_roster_paginated(10, 0)
    assert "todus:roster:hash" in roster.get_roster_hash()
    assert "user='5351111111'" in roster.get_todus_id("5351111111")
    assert "users='5351111111,5352222222'" in roster.get_users_info(["5351111111@im.todus.cu", "52222222"])
    assert "contacts='5351111111'" in roster.delete_roster_entry("5351111111@im.todus.cu")
    xml = roster.update_roster([("5351111111", "Juan")])
    payload = xml.split("<query xmlns='todus:roster:update'>")[1].split("</query>")[0]
    assert cbor.loads(base64.urlsafe_b64decode(payload)) == [{"a": "Juan", "u": "5351111111"}]


def test_channels_official():
    assert util.channel_jid("abc") == "abc@ch"
    assert util.channel_jid("abc@ch.todus.cu") == "abc@ch"
    xml = channels.subscribe_channel_iq("canal@ch")
    assert "o='ch'" in xml and "link='canal'" in xml
    xml = channels.publish_to_channel_iq("canal", {"k": "v+/"})
    publ = xml.split("publ='")[1].split("'")[0]
    assert "+" not in publ and "/" not in publ
    assert json.loads(util.b64_decode_app(publ)) == {"k": "v+/"}
    assert "todus:ch:delpub" in channel_admin.delete_channel_publication_iq("c", ["1", "2"])
    assert "pub_ids='1,2'" in channel_admin.delete_channel_publication_iq("c", ["1", "2"])
    assert "todus:ch:promote" in channel_admin.add_channel_admin_iq("c", "5351111111", rights=["a", "b"])
    assert "todus:ch:edit:pub" in channel_admin.edit_channel_publication_iq("c", "p1", "{}")


def test_groups_official():
    assert "td:g:info_by_id" in stanza.group_info_by_id_iq("g1")
    assert "todus:muclight:my_mucs:2" in stanza.group_list_paginated_iq(5, 0)
    assert "occupant='5351111111@im.todus.cu'" in stanza.group_promote_admin_iq("g1", "5351111111")
    assert "admin='5351111111@im.todus.cu'" in stanza.group_demote_admin_iq("g1", "5351111111")
    xml = stanza.group_create_iq("Mi grupo", ["5351111111"], subject="desc")
    assert "<query xmlns='x16'><configuration><roomname>Mi grupo</roomname><subject>desc</subject>" in xml
    assert "<user affiliation='member'>5351111111@im.todus.cu</user>" in xml
    assert "td:g:add_occupant" in stanza.group_add_members_iq("g1", ["5351111111", "5352222222"])
    assert "<link>abc</link>" in stanza.group_join_by_link_iq("https://chat.todus.cu/g/abc")


def test_parse_iq_query_attrs_and_items():
    raw = ("<iq i='x' t='result' f='im.todus.cu'><query xmlns='todus:block:get:2' blist='a,b'/></iq>")
    res = parser.parse_iq(raw)
    assert res["query_ns"] == "todus:block:get:2"
    assert parser.decode_attr_list(res, "blist") == ["a", "b"]
    raw = ("<iq i='y' t='result'><query xmlns='tnearp:find'>"
           "<user dist='3' alias='Ana'>5351111111@im.todus.cu</user></query></iq>")
    res = parser.parse_iq(raw)
    assert res["items"][0]["attrs"]["dist"] == "3"
    assert res["items"][0]["text"] == "5351111111@im.todus.cu"


def test_group_info_decode():
    info = {"config": json.dumps({"roomname": "G"}), "muc_luser": "abc", "aff_count": 3}
    b64 = util.b64_encode_app(json.dumps(info))
    res = parser.parse_iq(f"<iq i='z' t='result'><query xmlns='td:g:info_by_id' info='{b64}'/></iq>")
    data = parser.decode_group_info(res)
    assert data["config"]["roomname"] == "G" and data["jid"] == "abc@muclight.im.todus.cu"


def test_cbor_roundtrip():
    obj = [{"a": "x", "u": "1"}, 5, -3, True, None, b"\x00", 1.5, "ñ"]
    assert cbor.loads(cbor.dumps(obj)) == obj


def test_protobuf_codec():
    from todus import proto
    tok = proto.encode_message([(1, True), (2, "eyJabc.def.ghi"), (3, 1700000000)])
    assert proto.parse_token_response(tok) == {"success": True, "token": "eyJabc.def.ghi", "expire_time": 1700000000}
    roster = proto.encode_message([(1, "5351111111"), (6, "juan"), (5, 4)])
    reg = proto.encode_message([(1, "a" * 96), (2, roster)])
    parsed = proto.parse_register_response(reg)
    assert parsed["password"] == "a" * 96 and parsed["profile"]["todus_id"] == "juan"
    pack = proto.encode_message([(1, "Gatos"), (2, "cats"), (6, 12), (5, True)])
    packs = proto.encode_message([(1, pack), (1, pack)])
    out = proto.parse_packs_response(packs)
    assert len(out) == 2 and out[0]["name"] == "cats" and out[0]["count"] == 12 and out[0]["animated"]
    me = proto.users_me_request({"alias": "Yo"})
    assert proto.decode_message(proto.decode_message(me)[1][0]) == {1: [b"alias"], 2: [b"Yo"]}


def test_map_url_official_format():
    from todus.client.rest import ToDusRestMixin
    url = ToDusRestMixin.get_map_image_url(23.1, -82.3, 15.7)
    assert url.endswith("/static/-82.3,23.1,15/500x500.png")


def test_offline_end_channel_push_and_added():
    p = parser.parse_todus_message("<m f='im.todus.cu' i='e1'><todus_end_offline xmlns='jc'/></m>")
    assert p["offline_end"] is True
    publ = util.b64_encode_app(json.dumps({"first": {"content": "hola"}, "second": []}))
    p = parser.parse_todus_message(f"<m f='canal@ch' i='pub9'><x xmlns='todus:ch:pub' publ='{publ}' id='pub9'/></m>")
    assert p["channel_publication"]["channel"] == "canal@ch"
    assert p["channel_publication"]["data"]["first"]["content"] == "hola"
    p = parser.parse_todus_message("<m f='canal@ch' i='a1'><x xmlns='todus:ch:added' name='Canal'/></m>")
    assert p["channel_added"]["channel"] == "canal@ch" and p["channel_added"]["name"] == "Canal"


def test_official_status_json():
    from todus.stanzas import status
    data = status.build_status("5351111111@im.todus.cu", status.text_status_content("Hola"), status.STATUS_TEXT_TYPE)
    assert data["contentType"] == "text_type"
    decoded = status.decode_status(data)
    assert decoded["content"]["textContent"] == "Hola" and decoded["content"]["type"] == 26
    assert decoded["messageEntities"] == []


def test_sticker_full_attrs_and_group_reply():
    xml = stanza.sticker_message("a@im.todus.cu", "s1", "gato", "cats", "h", sticker_url="https://x/s.webp", sticker_size=10, sticker_json="{}")
    p = parser.parse_todus_message(xml)
    assert p["sticker_url"] == "https://x/s.webp" and "s='10'" in xml
    xml = stanza.group_message("g@muclight.im.todus.cu", "ok", reply_to={"id": "o1", "from": "5351111111"})
    assert "f='g@muclight.im.todus.cu/5351111111@im.todus.cu'" in xml


def test_call_content_roundtrip():
    from todus.stanzas import call
    content = call.call_content("5351111111@im.todus.cu", "call_x", data="v=0 sdp", msg_id="m1")
    decoded = call.decode_call_content(content)
    assert decoded["callId"] == "call_x" and decoded["userId"] == "5351111111@im.todus.cu"
    assert decoded["data"] == "v=0 sdp"
    assert call.SignalingCommand.REJECT == "REJECT"
