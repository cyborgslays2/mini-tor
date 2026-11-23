import json
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
d = json.load(open("docs/results.json")); S = getSampleStyleSheet()
def tbl(rows):
    t = Table(rows, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#14532d")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
      ("GRID",(0,0),(-1,-1),.4,colors.grey),("FONTSIZE",(0,0),(-1,-1),9)])); return t
H1, H2, P = S["Heading1"], S["Heading2"], S["BodyText"]
f = [Paragraph("Mini-Tor: An Onion Routing Chat System", S["Title"]),
 Paragraph("Cryptography Term Project, Topic 11: Anonymous Communication Systems", P), Spacer(1,12)]
def sec(t, *ps):
    f.append(Paragraph(t, H1)); [f.append(Paragraph(p, P)) or f.append(Spacer(1,6)) for p in ps]
sec("1. Introduction","Encryption hides what is sent, not who talks to whom. Onion routing hides the path: the sender wraps the message in one encryption layer per relay, and each relay can remove only its own layer. No single relay learns both the sender and the receiver. This project implements a mini-Tor with 3 relays, a web UI, attack simulations and measurements.")
sec("2. Cryptographic design","<b>Hybrid encryption per hop.</b> Raw RSA cannot wrap a packet that grows each layer, so each hop uses an ephemeral X25519 key exchange with the relay's public key, HKDF-SHA256 to derive a 256-bit key, and AES-256-GCM for the layer. A fresh ephemeral key per hop and message gives forward secrecy; the GCM tag gives tamper detection. We use the Python <i>cryptography</i> library and no custom primitives.","Layer plaintext is <i>next_hop(16) | reply_handle(8) | inner_onion</i>. Packet: Enc_K1(Middle | Enc_K2(Exit | Enc_K3(Bob | msg))). <b>Replies:</b> each relay stores its key under a random handle and wraps the reply with AES-GCM; the client strips three layers.","<b>Key lifecycle.</b> Relay keys are generated at startup and published to a directory service; client keys are ephemeral per message; private keys stay in relay memory; a relay is revoked by removing it from the directory (the client then selects a spare relay).")
sec("3. Threat model","<b>Assumed:</b> passive network observer; up to one of three relays compromised or honest-but-curious; honest-but-curious receiver. <b>Guarantees:</b> no single relay links sender and receiver; integrity of the onion; replayed packets are rejected. <b>Out of scope:</b> a global passive adversary performing end-to-end timing correlation, collusion of all relays, and the exit relay seeing the payload (as in real Tor without end-to-end encryption).")
sec("4. Architecture","A Flask service exposes REST endpoints (/api/send, /api/directory, /api/attack/*, /api/bench, /api/revoke). Relays are logical nodes in one process, each holding only its own private key and passing bytes to the next relay. The browser UI animates the packet journey and shows a per-node panel of what that node can see. Components: client wrapper, Node, directory, receiver, adversary module, benchmark module. Deployment: Render free tier via gunicorn (one worker, state in memory).")
f.append(Paragraph("5. Attack surface and simulated attacks", H1))
sz = d["size"]
f.append(tbl([["Attack","Observation","Mitigation"],
 ["Size correlation","no padding: "+", ".join(map(str,sz["no_padding"]))+" B","fixed cells: "+", ".join(map(str,sz["with_padding"]))+" B"],
 ["Tampering","bit flip dropped (GCM tag fails)","authenticated encryption"],
 ["Replay","same packet delivered twice","seen-set of (ephemeral key, nonce)"],
 ["Compromised relay","Middle sees only Entry and Exit","layering"]])); f.append(Spacer(1,8))
f.append(Paragraph("<b>Timing correlation.</b> The adversary sees only entry arrival and exit departure times of 40 messages and matches each exit to the entry nearest to (exit time minus expected latency). This is a clock-based simulation (20 trials), not live traffic.", P))
f.append(tbl([["Max delay per hop (ms)","Attacker accuracy (%)"]]+[[r["max_delay_per_hop_ms"],r["attacker_accuracy_pct"]] for r in d["timing"]])); f.append(Spacer(1,8))
f.append(Paragraph("6. Security vs usability", H1))
f.append(tbl([["Hops","Padding","Max delay ms","Median latency ms","Wire bytes"]]+[[r["hops"],r["padding"],r["max_delay_ms"],r["median_ms"],r["wire_bytes"]] for r in d["bench"]])); f.append(Spacer(1,6))
f.append(Paragraph("Padding costs about 2.5x bandwidth at 3 hops but removes the size side channel. Random delay is cheap to implement and cuts timing-attack accuracy from about 96% to about 11% at 200 ms per hop, at the cost of user-visible latency. Latency without delay is tiny because relays run in one process; real network latency would add to every hop.", P))
sec("7. Implementation hurdles","Fixed-size cells: each relay removes 84 bytes, so it appends random padding to restore the cell size, and learns its position (remaining layer count) to know where its ciphertext ends. Reply routing needed per-hop handles because relays must not learn the client. Tamper tests had to flip a byte inside the authenticated region, since the padding tail is ignored.")
sec("8. Limitations and future work","Per-message paths instead of long-lived circuits; no cover traffic; reply cells are not padded; relays share one process. Future work: separate relay services over WebSocket, circuit setup with telescoping key exchange, cover traffic and batching.")
SimpleDocTemplate("docs/Mini-Tor_Report.pdf", pagesize=A4, title="Mini-Tor Report").build(f)
