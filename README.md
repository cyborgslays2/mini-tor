# Mini-Tor: Onion Routing Chat (Cryptography Term Project, Topic 11)

A working onion-routing network: a message is wrapped in 3 layers of encryption, relayed through 3 nodes
(each peels exactly one layer) and delivered anonymously to a receiver. Includes a visual web UI, a guided
tour, **anonymous mailboxes so real people can message each other**, an adversary mode with real attack demos,
and a benchmark.

**Live demo:** _add your Render URL here_  |  **Report:** `docs/Mini-Tor_Report.pdf`  |  **Slides:** `docs/Mini-Tor_Slides.pptx`

**Team:** _names, roll numbers and who did what_


## Run locally
```bash
pip install -r requirements.txt
python mini_tor.py            # open http://localhost:5000
python mini_tor.py --demo     # terminal chat client
pytest -q                     # 42 tests
python e2e_check.py           # optional browser test (pip install playwright; playwright install chromium)
```

## Using the chat
Open the app, finish the tour, then in step 4 create a mailbox (e.g. `alice`). Anyone else picks `alice` under
**Send to** and writes to you through the relays. Your mailbox shows the text only, never the sender. Your secret
key stays in your browser; the server stores only its SHA-256.

## Deploy (Render, free)
New Blueprint/Web Service -> connect this repo -> it reads `render.yaml`
(`gunicorn -w 1 --threads 4 mini_tor:app`). Use **1 worker** because node state lives in memory.
Render generates `SECRET_KEY` (signs the per-visitor cookie) and `ADMIN_TOKEN` (operator-wide revocation) for you.
Free instances sleep and restart (relay keys rotate, mailboxes clear): open the URL before the demo.

## Cryptography
| Part | Choice |
|---|---|
| Key agreement | Fresh ephemeral X25519 per hop per message (forward secrecy) |
| Key derivation | HKDF-SHA256 |
| Layer encryption | AES-256-GCM (confidentiality + tamper detection) |
| Library | `cryptography` (no custom primitives) |
| Layer plaintext | `next_hop(16) | reply_handle(8) | inner_onion` |

Packet: `Enc_K1(next=Middle | Enc_K2(next=Exit | Enc_K3(dest=Bob | msg)))`.
Replies: each node stores its key under a random handle and wraps the reply; the client strips 3 layers.

## Key lifecycle
Generation: node keys at startup, client keys per message. Distribution: directory (`/api/directory`).
Storage: private keys in node memory only; mailbox tokens stored as SHA-256 only.
Revocation, two levels: a visitor can drop a relay from **their own** paths (`/api/revoke/<node>`, signed cookie, nobody else
is affected); the operator can remove one for **everyone** (`POST /api/admin/revoke/<node>` with header `X-Admin-Token`).

## Threat model
**Assumed:** passive network observer, up to 1 of 3 honest-but-curious/compromised nodes, honest-but-curious receiver.
**Guarantees:** no single node links sender and receiver; payload integrity; replay rejected.
**Out of scope (stated honestly):** global passive adversary doing end-to-end timing correlation; all nodes colluding;
exit node sees the plaintext (same as real Tor without end-to-end TLS). **Demo assumption:** the client wrapper runs
inside the server process so the demo fits one free service; the server operator can therefore see submitted text.

## Architecture / sequence
```mermaid
sequenceDiagram
  participant C as Client
  participant E as Entry
  participant M as Middle
  participant X as Exit
  participant B as Bob
  C->>C: wrap msg in 3 layers (K3, K2, K1)
  C->>E: onion (peel K1)
  E->>M: onion (peel K2)
  M->>X: onion (peel K3)
  X->>B: msg
  B-->>X: reply
  X-->>M: wrap K3
  M-->>E: wrap K2
  E-->>C: wrap K1, client strips all 3
```
Nodes are logical nodes in one Flask process; each uses only its own private key and passes bytes to the next node.

## Attacks and mitigations (UI: Adversary mode)
| Attack | Result | Mitigation |
|---|---|---|
| Size correlation | Sizes shrink 84 B/hop: 263, 179, 95 | Fixed-size cells: 508, 508, 508 |
| Timing correlation | Attacker 96% accurate | Random per-hop delay: 69% / 30% / 9% at 10/50/200 ms |
| Tampering | Bit flip dropped by GCM tag | built in |
| Replay | Delivered twice | Seen-set drops duplicates |
| Compromised node | Middle sees only Entry and Exit | layering |

Timing numbers (96 / 69 / 30 / 9 % at 0 / 10 / 50 / 200 ms) come from a clock-based simulation, not live traffic.

## Security vs usability
See `docs/results.json` and the report: padding raises bandwidth about 2.5x (3 hops: 561 B to 1524 B);
a 20 ms max delay per hop raises latency from about 0.2 ms to about 19 ms for 3 hops. Figures are regenerated with
`python docs/gen_results.py && python docs/make_diagrams.py && python docs/build_report.py`.

## Abuse protection
Per-IP rate limits (send 40/10 s, register 5/min, attacks 20/min, benchmark 3/min), bounded replay sets / reply maps /
mailboxes (200) / inbox size (50), input validation, constant-time token checks, CSP + nosniff + frame-deny headers.

## Limitations and future work
Per-message paths (no long-lived circuits), single process, no cover traffic, reply cells are not padded, wrapper runs
server-side. Next: move the wrapper into the browser (Web Crypto), separate relay services, telescoping circuits.
