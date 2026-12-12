import pytest
import mini_tor as m


@pytest.fixture(autouse=True)
def fresh_state():
    m.BUCKETS.clear()                       # rate-limit counters
    m.net.boxes.clear()
    m.net.active = {n: True for n in m.Net.NAMES}
    yield


@pytest.fixture
def client():
    m.app.config["TESTING"] = True
    return m.app.test_client()


def register(c, handle="alice"):
    r = c.post("/api/register", json={"handle": handle})
    return r, (r.get_json() or {}).get("token")


# ---------------- crypto core ----------------
def test_roundtrip_and_reply():
    n = m.Net()
    r = n.send("hello", 3)
    assert r["reply"] == "Bob got: hello" and list(n.inbox) == ["hello"]


@pytest.mark.parametrize("hops", [1, 2, 3, 4, 5])
def test_any_hop_count_roundtrips(hops):
    r = m.Net().send("x" * 100, hops)
    assert len(r["path"]) == hops and r["reply"].startswith("Bob got: xxx")


def test_unicode_message():
    assert "سلام" in m.Net().send("سلام 🌍", 3)["reply"]


def test_padding_hides_hop_position():
    n = m.Net(); n.padded = True
    sizes = [e["in_size"] for e in n.send("x", 3)["trace"]]
    assert len(set(sizes)) == 1
    n.padded = False
    sizes = [e["in_size"] for e in n.send("x", 3)["trace"]]
    assert sizes == sorted(sizes, reverse=True) and len(set(sizes)) == 3


def test_each_hop_uses_a_fresh_ephemeral_key():
    n = m.Net(); path = n.path(3)
    hd = [{"name": p, "pub": n.nodes[p].pub} for p in path]
    a, _, _ = m.build_onion(hd, "Bob", b"same")
    b, _, _ = m.build_onion(hd, "Bob", b"same")
    assert a[:32] != b[:32] and a != b           # forward secrecy: nothing repeats between messages


def test_message_too_long_rejected():
    with pytest.raises(ValueError):
        m.build_onion([{"name": "Entry", "pub": m.Net().nodes["Entry"].pub}], "Bob", b"a" * 300)


# ---------------- attacks ----------------
def test_tamper_detected():
    assert "tampering" in m.atk_tamper(m.Net())["flipped_one_bit"]


def test_replay_blocked():
    out = m.atk_replay(m.Net())["first_and_second_send_of_same_captured_packet"]
    assert out["protection_off"][1] == "delivered" and "replay" in out["protection_on"][1]


def test_middle_node_learns_no_endpoints():
    r = m.atk_compromised(m.Net())
    assert not r["knows_sender"] and not r["knows_receiver"]


def test_timing_defence_works():
    rows = m.atk_timing(m.Net(), trials=4)["results"]
    assert rows[0]["attacker_accuracy_pct"] > 80 > rows[-1]["attacker_accuracy_pct"] + 40


# ---------------- bounded memory ----------------
def test_bounded_set_forgets_oldest():
    s = m.BoundedSet(3)
    for i in range(5):
        s.add(i)
    assert len(s) == 3 and 0 not in s and 4 in s


def test_relay_state_is_bounded(monkeypatch):
    monkeypatch.setattr(m, "REPLY_CAP", 10)
    monkeypatch.setattr(m, "SEEN_CAP", 10)
    n = m.Net()
    for i in range(40):
        n.send("m%d" % i, 3)
    assert all(len(x.replies) <= 10 and len(x.seen) <= 10 for x in n.nodes.values())


# ---------------- chat / mailboxes ----------------
def test_register_deliver_and_read(client):
    r, tok = register(client)
    assert r.status_code == 201 and tok
    s = client.post("/api/send", json={"msg": "hi alice", "to": "alice"}).get_json()
    assert s["reply"] == "Delivered to alice"
    box = client.get("/api/inbox/alice", headers={"X-Token": tok}).get_json()
    assert [x["msg"] for x in box["messages"]] == ["hi alice"]


def test_mailbox_never_stores_sender(client):
    _, tok = register(client)
    client.post("/api/send", json={"msg": "secret", "to": "alice"})
    msg = client.get("/api/inbox/alice", headers={"X-Token": tok}).get_json()["messages"][0]
    assert set(msg) == {"msg", "t"}


def test_inbox_needs_the_right_token(client):
    register(client)
    assert client.get("/api/inbox/alice").status_code == 403
    assert client.get("/api/inbox/alice", headers={"X-Token": "wrong"}).status_code == 403
    assert client.get("/api/inbox/nobody", headers={"X-Token": "x"}).status_code == 403


def test_token_is_stored_hashed_only():
    n = m.Net(); tok = n.register("bob2")
    box = n.boxes["bob2"]
    assert tok not in vars(box).values() and box.owns(tok) and not box.owns("nope")


@pytest.mark.parametrize("bad", ["", "a b", "x" * 13, "Bob", "bob", "Entry", "exit", "<script>"])
def test_bad_or_reserved_handles(client, bad):
    assert client.post("/api/register", json={"handle": bad}).status_code == 400


def test_duplicate_handle_conflict(client):
    register(client)
    assert register(client)[0].status_code == 409


def test_unknown_recipient_reply(client):
    s = client.post("/api/send", json={"msg": "x", "to": "ghost"}).get_json()
    assert s["reply"].startswith("No such recipient")


def test_mailbox_limit(client, monkeypatch):
    monkeypatch.setattr(m, "MAX_BOXES", 2)
    monkeypatch.setitem(m.LIMITS, "register", (100, 60))
    register(client, "a"); register(client, "b")
    assert register(client, "c")[0].status_code == 503


def test_mailbox_keeps_only_latest(client):
    _, tok = register(client)
    for i in range(m.BOX_CAP + 5):
        m.net.receive("alice", m.struct.pack(">H", 1) + b"x")
    box = client.get("/api/inbox/alice", headers={"X-Token": tok}).get_json()
    assert len(box["messages"]) == m.BOX_CAP


# ---------------- revocation ----------------
def test_revocation_changes_path():
    n = m.Net(); n.active["Middle"] = False
    assert "Middle" not in n.path(3)


def test_visitor_revocation_is_private():
    a, b = m.app.test_client(), m.app.test_client()
    a.post("/api/revoke/Middle")
    assert "Middle" not in a.post("/api/send", json={"msg": "x"}).get_json()["path"]
    assert "Middle" in b.post("/api/send", json={"msg": "x"}).get_json()["path"]     # b is unaffected
    a.post("/api/restore")
    assert "Middle" in a.post("/api/send", json={"msg": "x"}).get_json()["path"]


def test_cannot_revoke_below_three_relays(client):
    for n in ["Entry", "Middle", "Exit", "Relay4"]:
        client.post("/api/revoke/" + n)
    assert len(client.get("/api/directory").get_json()) == 3


def test_admin_revoke_is_disabled_without_token(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    assert client.post("/api/admin/revoke/Middle").status_code == 403
    assert client.post("/api/admin/revoke/Middle", headers={"X-Admin-Token": ""}).status_code == 403


def test_admin_revoke_with_token_affects_everyone(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "s3cret")
    assert client.post("/api/admin/revoke/Middle", headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.post("/api/admin/revoke/Middle", headers={"X-Admin-Token": "s3cret"}).status_code == 200
    other = m.app.test_client()
    assert "Middle" not in other.get("/api/directory").get_json()
    client.post("/api/admin/restore", headers={"X-Admin-Token": "s3cret"})


# ---------------- API hardening ----------------
def test_bad_json_and_bad_numbers(client):
    assert client.post("/api/send", data="garbage").status_code == 400
    assert client.post("/api/send", json={"msg": "x", "hops": "abc"}).status_code == 400
    assert client.post("/api/send", json={"msg": "a" * 300}).status_code == 400
    assert client.post("/api/send", json={"msg": "x", "to": "bad name!"}).status_code == 400


def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setitem(m.LIMITS, "send", (3, 60))
    codes = [client.post("/api/send", json={"msg": "x"}).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3:] == [429, 429]


def test_unknown_attack_404(client):
    assert client.get("/api/attack/nope").status_code == 404


def test_security_headers(client):
    r = client.get("/")
    assert r.status_code == 200 and r.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"


def test_browser_style_post_without_json_content_type(client):
    """The UI posts a JSON string with no Content-Type header; the API must still accept it."""
    r = client.post("/api/send", data='{"msg":"from a browser","hops":3}', content_type="text/plain")
    assert r.status_code == 200 and r.get_json()["reply"] == "Bob got: from a browser"
    assert client.post("/api/register", data='{"handle":"carol"}', content_type="text/plain").status_code == 201
