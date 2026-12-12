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
- Directory = public keys of active nodes. Operator revocation (admin token) removes a node
  for everyone; a visitor can also drop a relay from their OWN paths (signed session cookie),
  so one visitor can never break the demo for the others.
- Chat: users register a mailbox handle and get a secret token. The exit relay delivers to the
  handle named in the innermost layer; the mailbox stores the text only, never the sender.
- Abuse limits (free-tier safe): bounded replay/handle/mailbox stores, per-IP rate limits.
- Threat model: passive observer + up to 1 of 3 honest-but-curious/compromised nodes.
  OUT OF SCOPE: global passive adversary, all nodes colluding (same limit as real Tor).
- Nodes are logical nodes in one process (simplest free-hosting option). Each node only
  touches its own private key and only passes bytes to the next node.
"""
import os, re, sys, time, struct, hashlib, hmac, secrets, random, statistics, threading
from collections import OrderedDict, deque
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidTag
from pathlib import Path
from flask import Flask, Response, jsonify, request, session

ADDR, RID, PAYLOAD = 16, 8, 256        # next-hop field, reply handle, fixed payload size
OVH = 32 + 12 + 16 + ADDR + RID        # per-layer overhead: eph key + nonce + tag + header = 84
MAX_MSG = PAYLOAD - 2
SEEN_CAP, REPLY_CAP = 10000, 1000      # replay window / stored reply handles per relay
MAX_BOXES, BOX_CAP = 200, 50           # registered mailboxes, messages kept per mailbox
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,12}$")


class Drop(Exception):
    pass


class BoundedSet:
    """Insertion-ordered set that forgets its oldest entry past `cap`: memory cannot grow forever."""
    def __init__(self, cap):
        self.cap, self.d = cap, OrderedDict()

    def __contains__(self, x):
        return x in self.d

    def __len__(self):
        return len(self.d)

    def add(self, x):
        self.d[x] = None
        while len(self.d) > self.cap:
            self.d.popitem(last=False)

    def clear(self):
        self.d.clear()


class BoundedMap(OrderedDict):
    def __init__(self, cap):
        super().__init__()
        self.cap = cap

    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        while len(self) > self.cap:
            self.popitem(last=False)


class Mailbox:
    """A recipient. Only the SHA-256 of the secret token is stored; messages carry no sender."""
    def __init__(self, token):
        self.token_hash = hashlib.sha256(token.encode()).hexdigest()
        self.msgs = deque(maxlen=BOX_CAP)

    def owns(self, token):
        return hmac.compare_digest(self.token_hash, hashlib.sha256(token.encode()).hexdigest())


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
        self.replies, self.seen, self.log = BoundedMap(REPLY_CAP), BoundedSet(SEEN_CAP), []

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
            reply = net.receive(nxt, inner)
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
        self.trace, self.inbox = [], deque(maxlen=100)     # inbox = the built-in "Bob" echo receiver
        self.boxes = {}                                    # handle -> Mailbox

    def directory(self, exclude=()):
        return {n: self.nodes[n].pub.hex() for n in self.NAMES if self.active[n] and n not in exclude}

    def path(self, h, exclude=()):
        return [n for n in self.NAMES if self.active[n] and n not in exclude][:h]

    # ---- mailboxes (the chat part) ----
    def register(self, handle):
        if not HANDLE_RE.match(handle or ""):
            raise ValueError("handle must be 1-12 letters, digits or _")
        low = handle.lower()
        if low == "bob" or low in (n.lower() for n in self.NAMES):
            raise ValueError("that name is reserved")
        if handle in self.boxes:
            raise KeyError("handle already taken")
        if len(self.boxes) >= MAX_BOXES:
            raise OverflowError("mailbox limit reached, try again later")
        token = secrets.token_urlsafe(16)
        self.boxes[handle] = Mailbox(token)
        return token

    def receive(self, dest, payload):
        """Called by the exit relay only. Stores the text; the sender is not known here."""
        n = struct.unpack(">H", payload[:2])[0]
        msg = payload[2:2 + n].decode(errors="replace")
        if dest == "Bob":
            self.inbox.append(msg)
            return ("Bob got: " + msg[:80]).encode()
        box = self.boxes.get(dest)
        if box is None:
            return ("No such recipient: " + dest[:12]).encode()
        box.msgs.append({"msg": msg, "t": int(time.time())})
        return ("Delivered to " + dest).encode()

    def send(self, msg, hops=3, dest="Bob", exclude=()):
        path = self.path(hops, exclude)
        hd = [{"name": n, "pub": self.nodes[n].pub} for n in path]
        onion, keys, _ = build_onion(hd, dest, msg.encode(), self.padded)
        self.trace, t0 = [], time.perf_counter()
        try:
            reply = self.nodes[path[0]].handle("Client", b"\0" * RID, onion, len(path))
        except Drop as e:
            return {"error": str(e), "trace": self.trace, "path": path}
        for k in keys:                                    # K1 outermost ... K3 innermost
            reply = AESGCM(k).decrypt(reply[:12], reply[12:], None)
        return {"path": path, "to": dest, "trace": self.trace, "reply": reply.decode(),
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
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)   # signs the per-visitor cookie
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")))
ATTACKS = {"size": atk_size, "tamper": atk_tamper, "replay": atk_replay,
           "compromised": atk_compromised, "timing": atk_timing}

# per-IP rate limits: name -> (max requests, window seconds). Behind Render's proxy we trust X-Forwarded-For.
LIMITS = {"send": (40, 10), "register": (5, 60), "attack": (20, 60), "bench": (3, 60), "inbox": (60, 60)}
BUCKETS = {}


def too_fast(kind):
    ip = (request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "?")
    cap, win = LIMITS[kind]
    q, now = BUCKETS.setdefault((kind, ip), deque()), time.time()
    while q and q[0] < now - win:
        q.popleft()
    if len(q) >= cap:
        return True
    q.append(now)
    if len(BUCKETS) > 5000:                      # forget idle visitors
        for k in [k for k, v in BUCKETS.items() if not v or v[-1] < now - 600]:
            del BUCKETS[k]
    return False


def err(msg, code=400, **extra):
    return jsonify(dict(error=msg, trace=[], **extra)), code


def page(name):
    """Send an HTML file with an explicit type (Windows can mislabel .html as plain text)."""
    html = (Path(__file__).parent / "static" / name).read_text(encoding="utf-8")
    r = Response(html, mimetype="text/html")
    r.headers["Cache-Control"] = "no-store"
    return r


@app.after_request
def secure_headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
                                            "style-src 'self' 'unsafe-inline'; img-src 'self' data:")
    return r


@app.get("/")
def index():
    return page("index.html")


@app.get("/how-it-works")
def how():
    return page("how-it-works.html")


@app.get("/api/directory")
def api_dir():
    return jsonify(net.directory(session.get("excluded", [])))


@app.post("/api/revoke/<name>")
def api_revoke(name):
    """Visitor-level revocation: drop a relay from MY paths only (stored in my signed cookie)."""
    ex = set(session.get("excluded", []))
    if name in net.NAMES and len(net.directory(ex | {name})) >= 3:
        ex.add(name)
        session["excluded"] = sorted(ex)
    return jsonify(net.directory(ex))


@app.post("/api/restore")
def api_restore():
    session.pop("excluded", None)
    return jsonify(net.directory())


def is_admin():
    tok = os.environ.get("ADMIN_TOKEN", "")
    return bool(tok) and hmac.compare_digest(request.headers.get("X-Admin-Token", ""), tok)


@app.post("/api/admin/revoke/<name>")
def api_admin_revoke(name):
    """Operator-level revocation: remove a relay from the directory for EVERYONE (needs ADMIN_TOKEN)."""
    if not is_admin():
        return err("admin token required", 403)
    with lock:
        if name in net.active and sum(net.active.values()) > 3:
            net.active[name] = False
    return jsonify(net.directory())


@app.post("/api/admin/restore")
def api_admin_restore():
    if not is_admin():
        return err("admin token required", 403)
    with lock:
        net.active = {n: True for n in net.NAMES}
    return jsonify(net.directory())


@app.post("/api/send")
def api_send():
    if too_fast("send"):
        return err("too many requests, slow down", 429)
    b = request.get_json(force=True, silent=True)
    if not isinstance(b, dict):
        return err("send a JSON object")
    try:
        hops, delay = max(1, min(int(b.get("hops", 3)), 5)), max(0.0, min(float(b.get("delay", 0)), 300))
    except (TypeError, ValueError):
        return err("hops and delay must be numbers")
    msg, dest = str(b.get("msg", "")), str(b.get("to", "Bob") or "Bob")
    if len(msg.encode()) > MAX_MSG:
        return err("message too long (max %d bytes)" % MAX_MSG)
    if dest != "Bob" and not HANDLE_RE.match(dest):
        return err("bad recipient")
    with lock:
        net.padded, net.replay, net.delay = bool(b.get("padded", True)), bool(b.get("replay", True)), delay
        try:
            return jsonify(net.send(msg, hops, dest, session.get("excluded", [])))
        except ValueError as e:
            return err(str(e))


@app.post("/api/register")
def api_register():
    if too_fast("register"):
        return err("too many requests, slow down", 429)
    b = request.get_json(force=True, silent=True)
    handle = str(b.get("handle", "")) if isinstance(b, dict) else ""
    with lock:
        try:
            token = net.register(handle)
        except ValueError as e:
            return err(str(e))
        except KeyError as e:
            return err(e.args[0], 409)
        except OverflowError as e:
            return err(str(e), 503)
    return jsonify({"handle": handle, "token": token}), 201


@app.get("/api/users")
def api_users():
    return jsonify(sorted(net.boxes))


@app.get("/api/inbox/<handle>")
def api_inbox(handle):
    if too_fast("inbox"):
        return err("too many requests, slow down", 429)
    box = net.boxes.get(handle)
    if box is None or not box.owns(request.headers.get("X-Token", "")):
        return err("unknown handle or wrong token", 403)     # same answer for both: no handle probing
    return jsonify({"handle": handle, "messages": list(box.msgs)})


@app.get("/api/attack/<name>")
def api_attack(name):
    if name not in ATTACKS:
        return jsonify({"error": "unknown attack"}), 404
    if too_fast("attack"):
        return err("too many requests, slow down", 429)
    with lock:
        net.padded, net.replay, net.delay = True, True, 0.0     # attacks start from the secure defaults
        return jsonify(ATTACKS[name](net))


@app.get("/api/bench")
def api_bench():
    if too_fast("bench"):
        return err("too many requests, slow down", 429)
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