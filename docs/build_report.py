"""Build docs/Mini-Tor_Report.pdf.  From the repo root:
     python docs/gen_results.py && python docs/make_diagrams.py && python docs/build_report.py
   Put screenshots in docs/screens/ (01_tour.png ... 04_attacks.png) and they are included automatically."""
import json, os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether

d = json.load(open("docs/results.json"))
S = getSampleStyleSheet()
DEEP = colors.HexColor("#4c1d95")
H1 = ParagraphStyle("H1", parent=S["Heading1"], textColor=DEEP, fontSize=15, spaceBefore=12, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=S["Heading2"], textColor=DEEP, fontSize=11.5, spaceBefore=8, spaceAfter=3)
P = ParagraphStyle("P", parent=S["BodyText"], fontSize=9.6, leading=13.2, spaceAfter=5)
CAP = ParagraphStyle("CAP", parent=P, fontSize=8.5, textColor=colors.HexColor("#6b5b95"), alignment=1)
CELL = ParagraphStyle("CELL", parent=P, fontSize=8.3, leading=10.6, spaceAfter=0)
BUL = ParagraphStyle("BUL", parent=P, leftIndent=12, bulletIndent=2, spaceAfter=2)
W = A4[0] - 40 * mm
f = []


def para(*ps):
    for p in ps:
        f.append(Paragraph(p, P))


def bullets(*items):
    for i in items:
        f.append(Paragraph(i, BUL, bulletText="\u2022"))
    f.append(Spacer(1, 4))


def tbl(rows, widths=None, head=True):
    rows = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(rows, colWidths=widths, hAlign="LEFT", repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#b9a9e8")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f0ff")])]
    if head:
        st += [("BACKGROUND", (0, 0), (-1, 0), DEEP)]
        rows[0] = [Paragraph("<font color='white'><b>%s</b></font>" % c.text if hasattr(c, "text") else c, CELL) for c in rows[0]]
        t = Table(rows, colWidths=widths, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle(st))
    f.append(t); f.append(Spacer(1, 7))


def img(path, caption, width=W):
    if not os.path.exists(path):
        return
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(path).getSize()
    f.append(KeepTogether([Image(path, width=width, height=width * h / w), Paragraph(caption, CAP), Spacer(1, 6)]))


def footer(c, doc):
    c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(colors.grey)
    c.drawString(20 * mm, 10 * mm, "Mini-Tor: Onion Routing Chat - Cryptography Term Project (Topic 11)")
    c.drawRightString(A4[0] - 20 * mm, 10 * mm, "Page %d" % doc.page); c.restoreState()


b = [r for r in d["bench"] if r["max_delay_ms"] == 0]
w3 = lambda p: next(r for r in b if r["hops"] == 3 and r["padding"] == p)
dl = next(r for r in d["bench"] if r["max_delay_ms"] > 0)
tm = {r["max_delay_per_hop_ms"]: r["attacker_accuracy_pct"] for r in d["timing"]}

# ---------------- title ----------------
f += [Paragraph("Mini-Tor: An Onion Routing Chat System", S["Title"]),
      Paragraph("Cryptography Term Project, Topic 11: Anonymous Communication Systems", ParagraphStyle("s", parent=P, alignment=1, fontSize=11)),
      Paragraph("Team: &lt;names and roll numbers&gt; &nbsp;|&nbsp; Repository: &lt;GitHub URL&gt; &nbsp;|&nbsp; Live app: &lt;Render URL&gt;", ParagraphStyle("t", parent=P, alignment=1, textColor=colors.grey)),
      Spacer(1, 8)]

f.append(Paragraph("Abstract", H1))
para("Encryption hides what is said, not who is talking to whom. Mini-Tor is a working onion-routing network: a sender wraps a message in three layers of authenticated encryption, three relays each remove exactly one layer, and the last relay hands the text to a recipient's mailbox. No single relay learns both the sender and the receiver. The system ships as a live web application with a guided tour, an animated packet journey, anonymous mailboxes so real people can message each other, a REST API, an adversary mode with five reproducible attacks and their mitigations, a benchmark, 42 automated tests and a browser end-to-end check. This report documents the cryptographic design, threat model, architecture, security evaluation and the trade-offs we measured.")

# ---------------- 1 goals ----------------
f.append(Paragraph("1. Goals and scope", H1))
bullets("<b>Hide the path:</b> an observer of any single relay learns only the previous and next hop.",
        "<b>Integrity:</b> any modification of a packet is detected and the packet dropped.",
        "<b>Resist traffic analysis where cheap:</b> constant packet size, replay rejection, optional random delay.",
        "<b>Be usable:</b> a first-time visitor can send a message, watch each layer peel, chat anonymously and run attacks without reading code.",
        "<b>Be honest about limits:</b> Section 9 lists what the design does not protect against.")

# ---------------- 2 crypto ----------------
f.append(Paragraph("2. Cryptographic design", H1))
f.append(Paragraph("2.1 Per-hop hybrid encryption", H2))
para("For every hop and every message the client generates a fresh ephemeral X25519 key pair, performs a Diffie-Hellman exchange with the relay's long-term public key, and derives a 256-bit key with HKDF-SHA256 (info string <i>mini-tor-v1</i>). The layer is encrypted with AES-256-GCM using a random 96-bit nonce. Because the ephemeral private key is discarded immediately, a later compromise of a relay's long-term key does not reveal past traffic (forward secrecy for the data layers). The GCM tag authenticates every layer, so a flipped bit anywhere in the encrypted region makes decryption fail.")
img("docs/img/packet.png", "Figure 1. Layer and packet format. Every layer adds 84 bytes of overhead; relays restore the fixed size with random bytes.")
f.append(Paragraph("2.2 Library choices", H2))
tbl([["Decision", "Chosen", "Alternatives rejected and why"],
     ["Library", "Python <i>cryptography</i> (OpenSSL backed)", "PyCryptodome is a sound alternative but the cryptography package offers X25519 and HKDF directly; writing primitives ourselves is forbidden by the brief and unsafe."],
     ["Key agreement", "Ephemeral X25519", "RSA-OAEP cannot wrap a payload that grows each layer and has no forward secrecy; X25519 keys are 32 B so overhead stays small."],
     ["KDF", "HKDF-SHA256", "Using the raw DH output as a key is unsafe; HKDF gives uniform keys and domain separation."],
     ["Cipher", "AES-256-GCM", "CBC+HMAC needs two primitives and careful ordering; GCM gives confidentiality and integrity in one call and rejects padding-oracle style attacks."],
     ["Randomness", "<i>os.urandom</i>", "Never <i>random</i> for secrets. (<i>random</i> is used only for the simulated delay, which is not a secret.)"]],
    [W * .17, W * .28, W * .55])
f.append(Paragraph("2.3 Replies", H2))
para("Each relay stores its layer key under a random 8-byte <i>reply handle</i> carried in the layer. On the way back every relay wraps the reply with AES-GCM under that key; the client, who derived all three keys, strips three layers. Relays never learn the client's identity because the handle is random and the previous hop is just the previous relay.")
f.append(Paragraph("2.4 Key lifecycle", H2))
tbl([["Stage", "What we do"],
     ["Generation", "Each relay creates an X25519 key pair at start-up. The client creates a fresh ephemeral key per hop per message. Mailbox tokens are 128-bit values from <i>secrets.token_urlsafe(16)</i>."],
     ["Distribution", "Relay public keys are published at <i>/api/directory</i>. The directory is trusted (see Section 9)."],
     ["Storage", "Relay private keys live only in process memory. Mailbox tokens are shown once to the owner; the server stores only their SHA-256, so a memory dump does not reveal tokens. The owner keeps the token in the browser."],
     ["Rotation", "Per-message ephemeral keys rotate automatically. Relay long-term keys rotate on every restart (the free Render instance restarts after idling); a production version would rotate on a timer."],
     ["Revocation", "Two levels. <b>Visitor:</b> a signed session cookie lists relays that visitor no longer wants; only that visitor's paths change. <b>Operator:</b> <i>POST /api/admin/revoke/&lt;relay&gt;</i> with the secret <i>X-Admin-Token</i> removes a relay for everyone. The network never drops below 3 relays."]],
    [W * .16, W * .84])

# ---------------- 3 threat model ----------------
f.append(Paragraph("3. Threat model", H1))
para("<b>Trust boundaries.</b> The network between browser and server is untrusted (TLS is provided by the host). Each relay is trusted only with its own layer. The recipient is trusted with the message text, not with the sender's identity.")
tbl([["Adversary", "Capabilities assumed", "What we guarantee", "Not covered"],
     ["Passive network observer", "Sees all packets on one link", "Cannot read content; with padding cannot tell which hop a packet is on", "Global timing correlation across links"],
     ["Honest-but-curious relay (1 of 3)", "Follows protocol, logs what it sees", "Learns only previous and next hop, never both endpoints", "Exit relay sees recipient handle and plaintext, as in real Tor without end-to-end encryption"],
     ["Malicious relay (1 of 3)", "Modifies, replays or drops packets", "Modification detected by GCM; replays dropped inside the replay window", "Dropping (denial of service)"],
     ["Curious recipient", "Reads own mailbox", "Mailbox record contains only text and a timestamp, no sender", "Sender revealing themselves in the text"],
     ["Abusive visitor", "Floods endpoints, guesses handles and tokens", "Per-IP rate limits, bounded stores, 128-bit tokens, identical error for unknown handle and wrong token", "Distributed floods"],
     ["Web attacker", "Injects script via messages", "All output is HTML-escaped; Content-Security-Policy, nosniff, frame-deny headers", "Browser zero-days"]],
    [W * .18, W * .22, W * .32, W * .28])
para("<b>Demo trust assumption (stated explicitly).</b> To keep the demo deployable on a single free web service, the &quot;client wrapper&quot; (<i>build_onion</i>) runs inside the server process, so the server operator can see the plaintext the browser submits. The cryptographic protocol between wrapper, relays and mailbox is unchanged by this; moving the wrapper into the browser (Web Crypto supports X25519, HKDF and AES-GCM) is the first item of future work.")

# ---------------- 4 architecture ----------------
f.append(Paragraph("4. System architecture and data flow", H1))
img("docs/img/architecture.png", "Figure 2. Components and trust boundaries.")
para("<b>Modules.</b> <i>build_onion</i> (client wrapper); <i>Node</i> (relay: peel, replay check, forward, wrap reply); <i>Net</i> (directory, path selection, mailboxes); <i>Mailbox</i> (token hash + bounded message list); <i>atk_*</i> (adversary simulations); <i>bench</i> (measurements); Flask routes (REST, rate limiting, headers); static UI. Each relay uses only its own private key and passes bytes to the next hop.")
img("docs/img/sequence.png", "Figure 3. Sequence diagram of one message and its reply.")
f.append(Paragraph("REST API", H2))
tbl([["Endpoint", "Purpose", "Protection"],
     ["POST /api/send", "Wrap, relay and deliver a message; returns the per-relay trace", "40 req / 10 s per IP; message at most 254 B; recipient validated"],
     ["POST /api/register", "Create a mailbox, returns handle and secret token", "5 / min per IP; 200 mailboxes max; reserved names refused"],
     ["GET /api/inbox/&lt;handle&gt;", "Read own messages (header <i>X-Token</i>)", "Constant-time token check; same 403 for unknown handle and bad token"],
     ["GET /api/users, /api/directory", "Public handles / relay public keys", "Read-only"],
     ["POST /api/revoke, /api/restore", "Per-visitor relay exclusion (signed cookie)", "Cannot go below 3 relays; affects only the caller"],
     ["POST /api/admin/*", "Operator-wide revoke/restore", "Disabled unless <i>ADMIN_TOKEN</i> is set; constant-time compare"],
     ["GET /api/attack/&lt;name&gt;, /api/bench", "Reproducible attacks and measurements", "20 / min and 3 / min per IP"]],
    [W * .28, W * .38, W * .34])

# ---------------- 5 UI ----------------
f.append(Paragraph("5. User interface and onboarding", H1))
para("The interface makes the abstract protocol visible: when a message is sent the page draws the onion being wrapped in three coloured locks, moves it relay to relay and peels one ring at each stop. Every relay card states exactly what that relay learned (<i>Got it from Entry, sends to Exit</i>) and expands to show packet sizes and the first bytes of ciphertext. A guided tour starts automatically on a visitor's first visit and can be replayed with the <i>Quick tour</i> button; every control has a hover tooltip. The layout is responsive (verified at 390 px width with no horizontal scrolling). A second panel lets a visitor create a mailbox and read anonymous messages sent to it.")
for p, c in [("docs/screens/02_peeled.png", "Figure 4. A message sent to Bob: each relay card shows what it learned; the reply returns through all three layers."),
             ("docs/screens/03_inbox.png", "Figure 5. Mailbox: a message from a different visitor arrives with the sender unknown by design.")]:
    img(p, c, W * .62)

# ---------------- 6 security evaluation ----------------
f.append(Paragraph("6. Security evaluation", H1))
f.append(Paragraph("6.1 Attack surface map", H2))
tbl([["Surface", "Risk", "Mitigation", "Residual risk"],
     ["Packet size", "Size shrinks 84 B per hop and reveals position", "Fixed 508 B cells with random re-padding", "Reply cells are not padded"],
     ["Packet contents", "Bit flipping, tampering", "AES-GCM tag on every layer", "None observed"],
     ["Packet replay", "Same packet delivered twice", "Per-relay set of SHA-256(ephemeral key, nonce), capped at 10,000", "Replays older than the window are accepted"],
     ["Timing", "Match entry and exit times", "Optional random per-hop delay", "Global adversary still wins"],
     ["Relay compromise", "One relay reads its traffic", "Layering: relay sees only neighbours", "Exit sees plaintext and recipient"],
     ["Directory", "Malicious public keys", "Operator controls directory", "Single trusted directory"],
     ["Mailbox tokens", "Guessing, theft from server memory", "128-bit random, stored as hash, constant-time compare, rate limit", "Token stored in browser storage (XSS would expose it; CSP and escaping reduce this)"],
     ["Resource exhaustion", "Memory growth, flooding", "Bounded replay set, reply map, mailboxes and inboxes; per-IP limits", "Distributed floods"],
     ["Web layer", "XSS via message text", "Escaping on output, CSP, nosniff, frame deny, HttpOnly SameSite cookie", "&quot;unsafe-inline&quot; is needed by the single-file UI"]],
    [W * .15, W * .25, W * .33, W * .27])
f.append(Paragraph("6.2 Simulated attacks and countermeasures", H2))
para("All attacks are reproducible from the UI (<i>Try to break it</i>) and from <i>/api/attack/&lt;name&gt;</i>.")
img("docs/img/size.png", "Figure 6. Size correlation: without padding an observer sees %s bytes and can tell which hop it watches; with fixed cells every hop shows %d bytes." % (" -> ".join(map(str, d["size"]["no_padding"])), d["size"]["with_padding"][0]), W * .55)
para("<b>Tampering.</b> One bit of a captured onion is flipped; the first relay's GCM verification fails and the packet is dropped, while the untouched packet is delivered. <b>Replay.</b> The same captured packet is delivered twice when protection is off and dropped the second time when on. <b>Compromised relay.</b> The Middle relay's record shows only <i>from Entry, to Exit</i>; the test asserts it knows neither the sender nor the receiver.")
para("<b>Timing correlation.</b> The adversary sees only entry arrival and exit departure times for 40 messages (one every ~20 ms on average) and matches each exit to the entry nearest to <i>exit time minus expected latency</i>. This is a clock-based simulation averaged over 20 trials, not live traffic. Accuracy falls from %.1f%% with no delay to %.1f%% at 10 ms, %.1f%% at 50 ms and %.1f%% at 200 ms per hop." % (tm[0], tm[10], tm[50], tm[200]))
img("docs/img/timing.png", "Figure 7. Attacker accuracy versus maximum random delay per hop (simulation).", W * .55)
f.append(Paragraph("6.3 Security versus usability", H2))
tbl([["Hops", "Padding", "Max delay (ms)", "Median latency (ms)", "Bytes on the wire"]] + [[r["hops"], "yes" if r["padding"] else "no", r["max_delay_ms"], r["median_ms"], r["wire_bytes"]] for r in d["bench"]],
    [W * .12, W * .16, W * .2, W * .26, W * .26])
img("docs/img/cost.png", "Figure 8. Cost of padding and of more relays (measured, 30 runs per setting).")
para("Padding multiplies bandwidth by %.1fx at 3 hops (%d to %d bytes) and removes the size side channel. A 20 ms maximum delay per hop raises median latency from %.2f ms to %.2f ms and, per Figure 7, is already effective against naive correlation; heavier delay is stronger but is felt directly by the user. Latency without delay is tiny because the relays share a process; real network latency would add to every hop. More relays add roughly linear cost and increase how many parties must collude to deanonymise a message." % (w3(True)["wire_bytes"] / w3(False)["wire_bytes"], w3(False)["wire_bytes"], w3(True)["wire_bytes"], w3(True)["median_ms"], dl["median_ms"]))

# ---------------- 7 testing ----------------
f.append(Paragraph("7. Testing", H1))
tbl([["Layer", "What is checked"],
     ["Unit and API tests (pytest, 42)", "Round trip at 1 to 5 hops; Unicode; fresh ephemeral keys per message; padding hides position; tamper, replay and compromised-relay attacks; bounded replay set and reply map; mailbox register, deliver, read, wrong token, hashed token storage, reserved and malformed handles, duplicate handles, mailbox limits; visitor-private revocation; admin revocation needs token; floor of 3 relays; bad JSON and bad numbers; rate limiting returns 429; security headers; browser-style POST without JSON content type."],
     ["Browser end-to-end (<i>e2e_check.py</i>, Playwright)", "Two separate browser profiles: tour opens for a first-time visitor; message animates and reply returns; one visitor registers a mailbox and a second visitor delivers a message to it; sender stays unknown; one visitor's relay revocation does not affect the other; benchmark and tamper buttons work; no sideways scroll at 390 px; no JavaScript errors."],
     ["Continuous integration", "GitHub Actions runs the pytest suite on every push (<i>.github/workflows/test.yml</i>)."]],
    [W * .28, W * .72])
para("The end-to-end run found a real defect during development: tightening JSON parsing made the browser's requests (sent without a JSON content type) fail while unit tests passed. A regression test now reproduces that case.")

# ---------------- 8 deployment ----------------
f.append(Paragraph("8. Deployment and operations", H1))
para("The app is deployed as a Render web service from <i>render.yaml</i> (<i>gunicorn -w 1 --threads 4 mini_tor:app</i>). One worker is required because relay state is in memory; threads serve concurrent visitors and a lock serialises network operations. Render generates <i>SECRET_KEY</i> (cookie signing) and <i>ADMIN_TOKEN</i> (operator revocation) automatically. The service sleeps when idle, which also rotates relay keys and clears mailboxes; the UI detects this and asks the visitor to register again. The source lives in GitHub with a README covering local setup, tests, deployment and the threat model.")

# ---------------- 9 limitations ----------------
f.append(Paragraph("9. Implementation hurdles, limitations and future work", H1))
para("<b>Hurdles.</b> (1) Fixed-size cells: each relay removes 84 bytes, so it appends random bytes to restore the size and learns its remaining-layer count to know where its ciphertext ends. (2) Reply routing needed per-hop handles because relays must not learn the client. (3) Tamper tests had to flip a byte inside the authenticated region because the padding tail is ignored. (4) Unbounded sets and maps would have let a visitor exhaust the free instance's memory, so every store is capped.")
para("<b>Limitations.</b> The client wrapper runs server-side in this demo (Section 3); relays are logical nodes in one process, so compromising the process compromises all of them; paths are chosen per message instead of using long-lived circuits; no cover traffic; reply cells are not padded; the replay window is finite; the directory is a single trusted component; state is in memory and lost on restart.")
para("<b>Future work.</b> Move the wrapper into the browser with Web Crypto; run relays as separate services over WebSocket; telescoping circuit construction; cover traffic and batching; a signed, replicated directory; persistent mailboxes.")

f.append(Paragraph("10. Team contribution", H1))
tbl([["Member", "Roll no.", "Contribution"], ["&lt;name&gt;", "&lt;roll&gt;", "&lt;e.g. cryptographic core, attacks&gt;"], ["&lt;name&gt;", "&lt;roll&gt;", "&lt;e.g. web UI and tour, deployment&gt;"], ["&lt;name&gt;", "&lt;roll&gt;", "&lt;e.g. testing, report, slides&gt;"]], [W * .3, W * .2, W * .5])
f.append(Paragraph("References", H1))
bullets("Dingledine, Mathewson, Syverson. <i>Tor: The Second-Generation Onion Router</i>. USENIX Security 2004.",
        "Bernstein. <i>Curve25519: new Diffie-Hellman speed records</i>. PKC 2006; RFC 7748 (X25519).",
        "Krawczyk, Eronen. RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function (HKDF).",
        "McGrew, Viega. <i>The Galois/Counter Mode of Operation (GCM)</i>; NIST SP 800-38D.",
        "Python <i>cryptography</i> documentation, https://cryptography.io.")

SimpleDocTemplate("docs/Mini-Tor_Report.pdf", pagesize=A4, title="Mini-Tor Report", author="Mini-Tor team",
                  leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=18 * mm).build(f, onFirstPage=footer, onLaterPages=footer)
print("report built")
