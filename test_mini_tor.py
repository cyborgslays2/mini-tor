import mini_tor as m

def test_roundtrip_and_reply():
    n = m.Net()
    r = n.send("hello", 3)
    assert r["reply"] == "Bob got: hello" and n.inbox == ["hello"]

def test_padding_hides_hop_position():
    n = m.Net(); n.padded = True
    sizes = [e["in_size"] for e in n.send("x", 3)["trace"]]
    assert len(set(sizes)) == 1
    n.padded = False
    sizes = [e["in_size"] for e in n.send("x", 3)["trace"]]
    assert sizes == sorted(sizes, reverse=True) and len(set(sizes)) == 3

def test_tamper_detected():
    assert "tampering" in m.atk_tamper(m.Net())["flipped_one_bit"]

def test_replay_blocked():
    out = m.atk_replay(m.Net())["first_and_second_send_of_same_captured_packet"]
    assert out["protection_off"][1] == "delivered" and "replay" in out["protection_on"][1]

def test_middle_node_learns_no_endpoints():
    r = m.atk_compromised(m.Net())
    assert not r["knows_sender"] and not r["knows_receiver"]

def test_revocation_changes_path():
    n = m.Net(); n.active["Middle"] = False
    assert "Middle" not in n.path(3)

def test_timing_defence_works():
    rows = m.atk_timing(m.Net(), trials=4)["results"]
    assert rows[0]["attacker_accuracy_pct"] > 80 > rows[-1]["attacker_accuracy_pct"] + 40
