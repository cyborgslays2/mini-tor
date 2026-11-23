"""
mini_tor.py - Mini-Tor: onion routing with layered X25519 + HKDF + AES-256-GCM.

Run web app :  python mini_tor.py            (http://localhost:5000)
Terminal demo:  python mini_tor.py --demo
Deploy      :  gunicorn -w 1 --threads 4 mini_tor:app   (1 worker: state is in memory)
Needs       :  pip install flask cryptography gunicorn

Design
- Every hop gets a fresh ephemeral X25519 key per message -> HKDF -> AES-256-GCM key.
  (hybrid encryption: no raw RSA, tamper detection from the GCM tag, forward secrecy)
- Layer plaintext = next_hop(16) | reply_handle(8) | inner_onion
- Reply path: each node remembers its key under a random handle and wraps the reply;
  the client strips all layers.
- Directory = public keys of active nodes. Revoke a node = remove it from the directory.
- Threat model: passive observer + up to 1 of 3 honest-but-curious/compromised nodes.
  OUT OF SCOPE: global passive adversary, all nodes colluding (same limit as real Tor).
- Nodes are logical nodes in one process (simplest free-hosting option). Each node only
  touches its own private key and only passes bytes to the next node.
"""
import os, sys, time, struct, hashlib, random, statistics, threading
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidTag
from pathlib import Path
from flask import Flask, Response, jsonify, request

ADDR, RID, PAYLOAD = 16, 8, 256        # next-hop field, reply handle, fixed payload size
OVH = 32 + 12 + 16 + ADDR + RID        # per-layer overhead: eph key + nonce + tag + header = 84
MAX_MSG = PAYLOAD - 2


class Drop(Exception):
    pass


def pub_bytes(priv):
    return priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def derive(priv, peer_pub):
    shared = priv.exchange(X25519PublicKey.from_public_bytes(peer_pub))
    return HKDF(hashes.SHA256(), 32, None, b"mini-tor-v1").derive(shared)


def build_onion(hops, dest, msg, padded=True):
    """hops: [{'name','pub'}]. Returns (onion, per-hop keys, reply handles)."""
    if len(msg) > MAX_MSG:
        raise ValueError("message too long (max %d bytes)" % MAX_MSG)
    inner = struct.pack(">H", len(msg)) + msg
    if padded:
        inner += os.urandom(PAYLOAD - len(inner))
    keys, rids = [None] * len(hops), [os.urandom(RID) for _ in hops]
    for i in reversed(range(len(hops))):
        nxt = (hops[i + 1]["name"] if i + 1 < len(hops) else dest).encode().ljust(ADDR, b"\0")
        eph = X25519PrivateKey.generate()
        keys[i] = derive(eph, hops[i]["pub"])
        nonce = os.urandom(12)
        inner = pub_bytes(eph) + nonce + AESGCM(keys[i]).encrypt(nonce, nxt + rids[i] + inner, None)
    return inner, keys, rids


class Node:
    def __init__(self, name, net):
        self.name, self.net = name, net
        self.priv = X25519PrivateKey.generate()
        self.pub = pub_bytes(self.priv)
        self.replies, self.seen, self.log = {}, set(), []

    def handle(self, frm, header, cell, m):
        """Peel one layer. m = layers left including mine. Returns the wrapped reply."""
        net = self.net
        onion = cell[:PAYLOAD + OVH * m] if net.padded else cell
        ev = {"node": self.name, "from": frm, "to": None, "in_size": len(cell),
              "in_hex": cell[:12].hex(), "out_size": None, "out_hex": None}
        net.trace.append(ev)
        self.log.append(ev)
        del self.log[:-50]
        try:
            tag = hashlib.sha256(onion[:44]).digest()
            if net.replay and tag in self.seen:
                raise Drop("replay detected")
            k = derive(self.priv, onion[:32])
            try:
                pt = AESGCM(k).decrypt(onion[32:44], onion[44:], None)
            except InvalidTag:
                raise Drop("GCM tag check failed (tampering)")
            self.seen.add(tag)
        except Drop as e:
            ev["dropped"] = str(e)
            raise
        nxt, rid, inner = pt[:ADDR].rstrip(b"\0").decode(), pt[ADDR:ADDR + RID], pt[ADDR + RID:]
        self.replies[rid] = (k, frm, header)
        ev["to"] = nxt
        if m == 1:                                       # exit: hand payload to receiver
            ev["out_size"], ev["out_hex"] = len(inner), inner[:12].hex()
            reply = net.receive(inner)
        else:
            if net.padded:
                inner += os.urandom(len(cell) - len(inner))  # restore fixed cell size
            ev["out_size"], ev["out_hex"] = len(inner), inner[:12].hex()
            if net.delay:
                time.sleep(random.uniform(0, net.delay) / 1000)
            reply = net.nodes[nxt].handle(self.name, rid, inner, m - 1)
        nonce = os.urandom(12)                           # wrap the reply on the way back
        return nonce + AESGCM(k).encrypt(nonce, reply, None)


class Net:
    NAMES = ["Entry", "Middle", "Exit", "Relay4", "Relay5"]

    def __init__(self):
        self.nodes = {n: Node(n, self) for n in self.NAMES}
        self.active = {n: True for n in self.NAMES}
        self.padded, self.replay, self.delay = True, True, 0.0
        self.trace, self.inbox = [], []

    def directory(self):
        return {n: self.nodes[n].pub.hex() for n in self.NAMES if self.active[n]}

    def path(self, h):
        return [n for n in self.NAMES if self.active[n]][:h]

    def receive(self, payload):
        n = struct.unpack(">H", payload[:2])[0]
        msg = payload[2:2 + n].decode(errors="replace")
        self.inbox.append(msg)
        return ("Bob got: " + msg[:80]).encode()

    def send(self, msg, hops=3):
        path = self.path(hops)
        hd = [{"name": n, "pub": self.nodes[n].pub} for n in path]
        onion, keys, _ = build_onion(hd, "Bob", msg.encode(), self.padded)
        self.trace, t0 = [], time.perf_counter()
        try:
            reply = self.nodes[path[0]].handle("Client", b"\0" * RID, onion, len(path))
        except Drop as e:
            return {"error": str(e), "trace": self.trace, "path": path}
        for k in keys:                                    # K1 outermost ... K3 innermost
            reply = AESGCM(k).decrypt(reply[:12], reply[12:], None)
        return {"path": path, "trace": self.trace, "reply": reply.decode(),
                "ms": round((time.perf_counter() - t0) * 1000, 2),
                "wire_bytes": sum(e["in_size"] for e in self.trace)}

    def raw(self, onion, path):
        try:
            self.nodes[path[0]].handle("Client", b"\0" * RID, onion, len(path))
            return "delivered"
        except Drop as e:
            return "dropped: " + str(e)


# ---------------- attacks & evaluation ----------------
def _keep(net, fn):
    saved = (net.padded, net.replay, net.delay)
    try:
        return fn()
    finally:
        net.padded, net.replay, net.delay = saved


def atk_size(net):
    def go():
        out = {}
        for pad in (False, True):
            net.padded = pad
            out["with_padding" if pad else "no_padding"] = [e["in_size"] for e in net.send("hello bob")["trace"]]
        return {"bytes_seen_per_hop": out,
                "note": "Without padding the size shrinks by 84 B per hop, so an observer can tell which hop it watches and link flows. Fixed-size cells make every hop look identical."}
    return _keep(net, go)


def atk_tamper(net):
    def go():
        path = net.path(3)
        onion, _, _ = build_onion([{"name": n, "pub": net.nodes[n].pub} for n in path], "Bob", b"pay Eve $100")
        bad = bytearray(onion)
        bad[60] ^= 1
        return {"flipped_one_bit": net.raw(bytes(bad), path), "untouched_packet": net.raw(onion, path)}
    return _keep(net, go)


def atk_replay(net):
    def go():
        path, out = net.path(3), {}
        for prot in (False, True):
            net.replay = prot
            for n in net.nodes.values():
                n.seen.clear()
            onion, _, _ = build_onion([{"name": n, "pub": net.nodes[n].pub} for n in path], "Bob", b"transfer #1")
            out["protection_on" if prot else "protection_off"] = [net.raw(onion, path), net.raw(onion, path)]
        return {"first_and_second_send_of_same_captured_packet": out}
    return _keep(net, go)


def atk_compromised(net):
    r = net.send("secret hello", 3)
    ev = next(e for e in r["trace"] if e["node"] == "Middle")
    txt = str(ev)
    return {"what_the_middle_node_saw": ev,
            "knows_sender": "Client" in txt, "knows_receiver": "Bob" in txt,
            "note": "A compromised middle node learns only previous and next hop. It never sees both endpoints."}


def atk_timing(net, n=40, trials=8):
    """Simulated clock model: adversary sees entry-arrival and exit-departure times only."""
    rows = []
    for D in (0, 10, 50, 200):
        ok = tot = 0
        for _ in range(trials):
            t, entries = 0.0, []
            for _ in range(n):
                t += random.expovariate(1 / 20)           # a message every ~20 ms
                entries.append(t)
            exits = [(e + sum(random.uniform(.5, 1.5) + random.uniform(0, D) for _ in range(3)), i)
                     for i, e in enumerate(entries)]
            expect = 3 + 1.5 * D                           # adversary knows mean latency
            for ex, i in exits:
                guess = min(range(n), key=lambda j: abs(ex - expect - entries[j]))
                ok += guess == i
                tot += 1
        rows.append({"max_delay_per_hop_ms": D, "attacker_accuracy_pct": round(100 * ok / tot, 1)})
    return {"results": rows, "note": "Simulated model (clock-based), not live traffic. Random per-hop delay breaks timing correlation at the cost of latency."}


def bench(net, runs=15):
    def go():
        rows = []
        for h, pad, d in [(1, False, 0), (1, True, 0), (2, False, 0), (2, True, 0), (3, False, 0),
                          (3, True, 0), (5, False, 0), (5, True, 0), (3, True, 20)]:
            net.padded, net.delay = pad, d
            ms, wire = [], 0
            for _ in range(runs):
                r = net.send("benchmark message", h)
                ms.append(r["ms"]); wire = r["wire_bytes"]
            rows.append({"hops": h, "padding": pad, "max_delay_ms": d,
                         "median_ms": round(statistics.median(ms), 2), "wire_bytes": wire})
        return rows
    return _keep(net, go)


# ---------------- web app ----------------
net, lock = Net(), threading.Lock()
app = Flask(__name__)
ATTACKS = {"size": atk_size, "tamper": atk_tamper, "replay": atk_replay,
           "compromised": atk_compromised, "timing": atk_timing}


def page(name):
    """Send an HTML file with an explicit type (Windows can mislabel .html as plain text)."""
    html = (Path(__file__).parent / "static" / name).read_text(encoding="utf-8")
    r = Response(html, mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/")
def index():
    return page("index.html")


@app.get("/how-it-works")
def how():
    return page("how-it-works.html")


@app.get("/api/directory")
def api_dir():
    return jsonify(net.directory())


@app.post("/api/revoke/<name>")
def api_revoke(name):
    if name in net.active and sum(net.active.values()) > 3:
        net.active[name] = False
    return jsonify(net.directory())


@app.post("/api/restore")
def api_restore():
    net.active = {n: True for n in net.NAMES}
    return jsonify(net.directory())


@app.post("/api/send")
def api_send():
    b = request.get_json(force=True)
    with lock:
        net.padded, net.replay = bool(b.get("padded", True)), bool(b.get("replay", True))
        net.delay = max(0.0, min(float(b.get("delay", 0)), 300))
        try:
            return jsonify(net.send(str(b.get("msg", ""))[:MAX_MSG], max(1, min(int(b.get("hops", 3)), 5))))
        except ValueError as e:
            return jsonify({"error": str(e), "trace": []})


@app.get("/api/attack/<name>")
def api_attack(name):
    if name not in ATTACKS:
        return jsonify({"error": "unknown attack"}), 404
    with lock:
        return jsonify(ATTACKS[name](net))


@app.get("/api/bench")
def api_bench():
    with lock:
        return jsonify(bench(net))


def demo():
    n = Net()
    print("Directory:", {k: v[:12] + "..." for k, v in n.directory().items()})
    while True:
        m = input("\nmessage for Bob (empty to quit)> ").strip()
        if not m:
            break
        r = n.send(m[:MAX_MSG])
        for e in r["trace"]:
            print(f"  {e['node']:7} got {e['in_size']}B from {e['from']:7} -> sends {e['out_size']}B to {e['to']}")
        print("  reply:", r.get("reply") or r.get("error"))


if __name__ == "__main__":
    demo() if "--demo" in sys.argv else app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))