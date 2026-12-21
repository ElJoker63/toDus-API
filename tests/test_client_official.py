"""Tests de la capa de cliente con respuestas IQ simuladas (formatos de los *Provider oficiales)."""

import json

import pytest

from todus import ToDusClient2, parser, util


@pytest.fixture
def client(tmp_path, monkeypatch):
    c = ToDusClient2("5351234567", "pw", db_path=str(tmp_path / "c.db"), use_cache=False)
    c.token = "x.y.z"
    sent = []
    responses = {}

    def fake_send_stanza(xml):
        sent.append(xml)
        return "id"

    def fake_send_iq_and_wait(xml, timeout=15):
        sent.append(xml)
        for key, raw in responses.items():
            if key in xml:
                return parser.parse_iq(raw)
        return parser.parse_iq("<iq i='x' t='result'/>")

    monkeypatch.setattr(c, "send_stanza", fake_send_stanza)
    monkeypatch.setattr(c, "send_iq_and_wait", fake_send_iq_and_wait)
    c._sent = sent
    c._responses = responses
    return c


def test_block_list(client):
    client._responses["todus:block:get:2"] = "<iq t='result' i='1'><query xmlns='todus:block:get:2' blist='5351111111@im.todus.cu,5352222222'/></iq>"
    assert client.get_block_list() == ["5351111111", "5352222222"]


def test_roster_and_todus_id(client):
    alias = util.b64_encode_app("Juan Pérez")
    client._responses["todus:roster:list:2"] = (
        f"<iq t='result' i='1'><query xmlns='todus:roster:list:2'><c phone='5351111111' alias='{alias}'/></query></iq>")
    roster = client.get_roster()
    assert roster == [{"jid": "5351111111@im.todus.cu", "phone": "5351111111", "name": "Juan Pérez"}]
    client._responses["gettodusid"] = "<iq t='result' i='2'><query xmlns='todus:users:gettodusid' todus_id='juan' version='3'/></iq>"
    assert client.get_todus_id("5351111111") == "juan"


def test_privacy_and_last(client):
    client._responses["todus:privacy"] = "<iq t='result' i='1'><query xmlns='todus:privacy' info='all' last='contacts' profile_photo='none'/></iq>"
    assert client.get_profile_privacy() == {"profile_photo": "none", "last": "contacts", "info": "all"}
    client._responses["todus:last:2"] = "<iq t='result' i='2'><query xmlns='todus:last:2' last='1700000000000'/></iq>"
    assert client.get_last_seen("5351111111")["last"] == 1700000000000
    client._responses["todus:group:privacy"] = "<iq t='result' i='3'><query xmlns='todus:group:privacy' who_can='contacts' exceptions='a,b'/></iq>"
    assert client.get_group_privacy() == {"who_can": "contacts", "exceptions": ["a", "b"]}


def test_channels(client):
    client._responses["my_channels:2"] = "<iq t='result' i='1'><query xmlns='todus:ch:my_channels:2' channels='a@ch,b@ch'/></iq>"
    assert client.get_my_channels() == ["a@ch", "b@ch"]
    publ = util.b64_encode_app(json.dumps({"first": {"content": "hola"}, "second": []}))
    client._responses["todus:ch:getpub'"] = (
        f"<iq t='result' i='2'><query xmlns='todus:ch:getpub'><i id='p1' ts='1' publ='{publ}' pub_by='x'/></query></iq>")
    pubs = client.get_channel_publications("a")["publications"]
    assert pubs[0]["id"] == "p1" and pubs[0]["data"]["first"]["content"] == "hola"
    client._responses["todus:ch:create"] = "<iq t='result' i='3'><query xmlns='todus:ch:create' ch_id='nuevo'/></iq>"
    assert client.create_channel("N", "n") == "nuevo"


def test_groups(client):
    info = util.b64_encode_app(json.dumps({"config": json.dumps({"roomname": "Grupo"}), "muc_luser": "g1"}))
    client._responses["td:g:info_by_id"] = f"<iq t='result' i='1'><query xmlns='td:g:info_by_id' info='{info}'/></iq>"
    assert client.groups.get_group_info_by_id("g1")["info"]["config"]["roomname"] == "Grupo"
    client._responses["my_mucs:2"] = (
        "<iq t='result' i='2'><query xmlns='todus:muclight:my_mucs:2'>"
        "<muc v='3'>g1@muclight.im.todus.cu</muc><muc v='1'>g2@muclight.im.todus.cu</muc></query></iq>")
    assert client.groups.get_group_list_paginated() == ["g1", "g2"]
    client._responses["xmlns='x14'"] = "<iq t='result' i='3'><query xmlns='x14' share-id='abc'/></iq>"
    assert client.groups.get_invite_link_sync("g1") == "https://chat.todus.cu/abc"


def test_near_and_update(client):
    client._responses["tnearp:find"] = (
        "<iq t='result' i='1'><query xmlns='tnearp:find'><user dist='2.5' alias='Ana' pic='' desc=''>5351111111@im.todus.cu</user></query></iq>")
    people = client.get_people_near()
    assert people[0]["phone"] == "5351111111" and people[0]["distance"] == 2.5
    client._responses["getupdateinfo"] = "<iq t='result' i='2'><query xmlns='todus:version:getupdateinfo' vn='2.1.3' vc='30103'/></iq>"
    assert client.get_update_info()["version_name"] == "2.1.3"


def test_turn_credentials(client):
    creds = {"uris": [{"uri": "turn:x", "proto": "udp"}], "username": "u", "password": "p"}
    client._responses["todus:turn:cred"] = (
        f"<iq t='result' i='1'><query xmlns='todus:turn:cred'>{util.b64_encode_app(json.dumps(creds))}</query></iq>")
    assert client.get_turn_credentials() == creds


def test_typing_uses_official_tags(client, monkeypatch):
    out = []
    monkeypatch.setattr(type(client).__mro__[1], "send_chat_state",
                        lambda self, token, to, state: out.append(__import__("todus").stanza.chat_state(to, state)))
    client.send_typing("5351111111", True)
    client.send_typing("5351111111", False)
    assert "<csc xmlns='uc1'/>" in out[0] and "<csp xmlns='uc1'/>" in out[1]


def test_listener_replies_incoming_iq_and_acks(client):
    from todus.client.message import ToDusMessageMixin

    class FakeSock:
        def __init__(self, chunks):
            self.chunks = list(chunks)
            self.sent = []

        def send(self, data):
            self.sent.append(data.decode())
            return len(data)

    incoming = (
        "<iq i='call1' t='set' f='5351111111@im.todus.cu/x'><query xmlns='todus:call:status' "
        "to_user='5351234567@im.todus.cu' from_user='5351111111@im.todus.cu' status='CALL' content='{}'/></iq>"
        "<m f='5351111111@im.todus.cu/r' o='5351234567@im.todus.cu' t='c' i='m1'><b>hola</b>"
        "<todus_offline xmlns='jc' ts='1'/></m>"
    )
    sock = FakeSock([incoming])
    import threading
    stop = threading.Event()
    got = []

    def recv(_sock):
        if sock.chunks:
            return sock.chunks.pop(0)
        stop.set()
        return ""

    client._recv_all = recv
    client._keepalive_worker = lambda *a, **k: None
    ToDusMessageMixin._listen_loop(client, sock, got.append, stop_event=stop, token="", fetch_offline=True)
    sent = "".join(sock.sent)
    assert "xmlns='t:offline'" in sent
    assert "<iq i='call1' t='result' o='5351111111@im.todus.cu/x'/>" in sent
    assert "<tdack mi='m1' o='5351234567@im.todus.cu'/>" in sent
    assert "<rd xmlns='x8' i='m1'/>" in sent
    assert "<query xmlns='t:offline:del'><id>m1</id></query>" in sent
    assert got[0]["call_status"]["status"] == "CALL"
    assert got[1]["body"] == "hola"
