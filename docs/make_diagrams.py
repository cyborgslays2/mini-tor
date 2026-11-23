"""Draw the report figures with matplotlib. Run from the repo root:  python docs/make_diagrams.py"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

DEEP, MAIN, MID, LIGHT, INK, BAD = "#4c1d95", "#7c3aed", "#a78bfa", "#ede9fe", "#2e1065", "#b91c1c"
d = json.load(open("docs/results.json"))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})


def box(ax, x, y, w, h, text, fc=LIGHT, ec=DEEP, fs=9, bold=False, tc=INK, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.4, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, weight="bold" if bold else "normal")


def arrow(ax, x1, y1, x2, y2, text="", color=DEEP, dy=0.12, style="-|>", ls="-", fs=8):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle=style, color=color, lw=1.4, ls=ls))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, text, ha="center", va="bottom", fontsize=fs, color=color)


# ---- 1. architecture / data-flow diagram ----
fig, ax = plt.subplots(figsize=(10, 5.2)); ax.set_xlim(0, 10); ax.set_ylim(-0.3, 5.2); ax.axis("off")
ax.add_patch(Rectangle((0.1, 0.2), 2.3, 4.8, fc="#faf5ff", ec=MID, ls="--", lw=1.2)); ax.text(1.25, 4.8, "Browser (user)", ha="center", fontsize=9, color=DEEP, weight="bold")
ax.add_patch(Rectangle((2.9, 0.2), 6.9, 4.8, fc="#faf5ff", ec=MID, ls="--", lw=1.2)); ax.text(6.35, 4.8, "Flask server process (gunicorn, 1 worker)", ha="center", fontsize=9, color=DEEP, weight="bold")
box(ax, 0.3, 3.3, 1.9, 0.9, "Web UI\n(animation, tour,\nmailbox panel)")
box(ax, 0.3, 1.9, 1.9, 0.9, "Secret mailbox\ntoken\n(localStorage)")
box(ax, 0.3, 0.5, 1.9, 0.9, "Signed session\ncookie\n(per-visitor revoke)")
box(ax, 3.1, 3.3, 1.9, 0.9, "REST API\nrate limits, headers\ninput checks")
box(ax, 3.1, 1.9, 1.9, 0.9, "Client wrapper (demo:\nruns server-side)\nX25519+HKDF+AES-GCM")
box(ax, 3.1, 0.5, 1.9, 0.9, "Directory\npublic keys of\nactive relays")
for i, (n, y) in enumerate([("Entry", 3.55), ("Middle", 2.45), ("Exit", 1.35)]):
    box(ax, 5.6, y, 1.6, 0.8, n + "\nown private key\nreplay set (bounded)", fc="#ddd6fe", fs=8)
box(ax, 7.8, 2.45, 1.8, 0.9, "Mailboxes\nhandle -> token hash\n+ last 50 texts", fc="#fff")
box(ax, 7.8, 1.1, 1.8, 0.9, "Bob\n(echo receiver)", fc="#fff")
arrow(ax, 2.2, 3.75, 3.1, 3.75, "HTTPS", dy=0.1)
arrow(ax, 4.05, 3.3, 4.05, 2.8, "")
arrow(ax, 5.0, 2.35, 5.6, 3.9, "onion", dy=0.05)
arrow(ax, 6.4, 3.55, 6.4, 3.25, ""); arrow(ax, 6.4, 2.45, 6.4, 2.15, "")
arrow(ax, 7.2, 1.75, 7.8, 2.8, "plaintext + dest", dy=0.0, fs=7.5); arrow(ax, 7.2, 1.55, 7.8, 1.55, "")
arrow(ax, 4.05, 0.5 + 0.9, 4.05, 1.9, "", style="<|-|>")
arrow(ax, 2.2, 2.3, 3.1, 3.4, "inbox token", dy=0.35, fs=7.5, ls="--")
ax.text(5.0, -0.1, "Dashed boxes = trust boundaries. Each relay only touches its own private key and the bytes it is handed.", ha="center", fontsize=8, color=INK, style="italic")
fig.savefig("docs/img/architecture.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---- 2. sequence diagram ----
fig, ax = plt.subplots(figsize=(10, 5.6)); ax.set_xlim(0, 10); ax.set_ylim(0, 5.6); ax.axis("off")
xs = {"Client": 1, "Entry": 3.1, "Middle": 5.2, "Exit": 7.3, "Mailbox": 9.2}
for n, x in xs.items():
    box(ax, x - 0.7, 5.0, 1.4, 0.45, n, fc=DEEP, tc="white", bold=True)
    ax.plot([x, x], [0.2, 5.0], color=MID, lw=1, ls=":")
steps = [("Client", "Client", 4.55, "1. wrap: K3 inner, K2, K1 outer (fresh X25519 per hop)"),
         ("Client", "Entry", 4.0, "2. onion (508 B)"), ("Entry", "Entry", 3.65, "peel layer K1"),
         ("Entry", "Middle", 3.2, "3. onion (508 B, re-padded)"), ("Middle", "Middle", 2.85, "peel K2"),
         ("Middle", "Exit", 2.4, "4. onion (508 B)"), ("Exit", "Exit", 2.05, "peel K3"),
         ("Exit", "Mailbox", 1.7, "5. deliver text to handle")]
for a, b, y, t in steps:
    if a == b:
        ax.text(xs[a] + 0.1, y, t, fontsize=8, color=INK, style="italic", va="center") if a != "Client" else ax.text(xs[a] - 0.7, y, t, fontsize=8, color=INK, style="italic", va="center")
    else:
        arrow(ax, xs[a], y, xs[b], y, t, dy=0.06)
for a, b, y, t in [("Mailbox", "Exit", 1.25, "6. reply text"), ("Exit", "Middle", 0.95, "wrap reply with K3"), ("Middle", "Entry", 0.65, "wrap with K2"), ("Entry", "Client", 0.35, "wrap with K1; client strips 3 layers")]:
    arrow(ax, xs[a], y, xs[b], y, t, color=MAIN, dy=0.05, ls="--")
fig.savefig("docs/img/sequence.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---- 3. packet layout ----
fig, ax = plt.subplots(figsize=(10, 3.7)); ax.set_xlim(0, 10); ax.set_ylim(0, 3.7); ax.axis("off")
ax.text(0.05, 3.45, "One layer (84 bytes of overhead):", fontsize=9, weight="bold", color=DEEP)
segs = [("eph. X25519\npublic key\n32 B", 1.6, "#ddd6fe"), ("GCM nonce\n12 B", 1.1, "#c4b5fd"), ("next hop\n16 B", 1.2, "#a78bfa"), ("reply handle\n8 B", 1.0, "#a78bfa"), ("inner onion (next layer or payload)", 3.8, LIGHT), ("GCM tag\n16 B", 1.0, "#ddd6fe")]
x = 0.05
for t, w, c in segs:
    box(ax, x, 2.35, w - 0.05, 0.85, t, fc=c, fs=7.5); x += w
ax.annotate("", xy=(5.95, 2.25), xytext=(2.75, 2.25), arrowprops=dict(arrowstyle="-", color=DEEP)); ax.text(4.3, 2.0, "encrypted + authenticated with AES-256-GCM (key from HKDF of the X25519 secret)", ha="center", fontsize=8, color=DEEP)
ax.text(0.05, 1.55, "Whole packet for 3 relays = 3 x 84 B + 256 B fixed payload = 508 B at every hop:", fontsize=9, weight="bold", color=DEEP)
x0 = 0.05
for i, (t, w, c) in enumerate([("layer 1 (Entry)", 1.6, "#4c1d95"), ("layer 2 (Middle)", 1.6, "#7c3aed"), ("layer 3 (Exit)", 1.6, "#a78bfa"), ("2 B length + message + random pad = 256 B", 5.1, "#ede9fe")]):
    ax.add_patch(Rectangle((x0, 0.6), w - 0.04, 0.7, fc=c, ec="white")); ax.text(x0 + w / 2, 0.95, t, ha="center", va="center", fontsize=8.5, color="white" if i < 3 else INK, weight="bold"); x0 += w
ax.text(0.05, 0.25, "Each relay removes 84 B from the front and appends 84 B of random bytes, so size never leaks position.", fontsize=8.5, color=INK, style="italic")
fig.savefig("docs/img/packet.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---- 4. size chart ----
fig, ax = plt.subplots(figsize=(5, 3)); import numpy as np; x = np.arange(3); w = 0.38
a = ax.bar(x - w / 2, d["size"]["no_padding"], w, color=BAD, label="no padding"); b = ax.bar(x + w / 2, d["size"]["with_padding"], w, color=MAIN, label="fixed 508 B cells")
ax.bar_label(a, fontsize=8); ax.bar_label(b, fontsize=8); ax.set_xticks(x, ["Entry", "Middle", "Exit"]); ax.set_ylabel("bytes seen at relay input"); ax.legend(frameon=False, fontsize=8); ax.spines[["top", "right"]].set_visible(False)
fig.savefig("docs/img/size.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---- 5. timing chart ----
fig, ax = plt.subplots(figsize=(5, 3)); t = d["timing"]
ax.plot([r["max_delay_per_hop_ms"] for r in t], [r["attacker_accuracy_pct"] for r in t], "o-", color=BAD, lw=2)
for r in t: ax.annotate("%.0f%%" % r["attacker_accuracy_pct"], (r["max_delay_per_hop_ms"], r["attacker_accuracy_pct"]), textcoords="offset points", xytext=(6, 6), fontsize=8)
ax.set_xlabel("max random delay per hop (ms)"); ax.set_ylabel("attacker accuracy (%)"); ax.set_ylim(0, 105); ax.spines[["top", "right"]].set_visible(False)
fig.savefig("docs/img/timing.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# ---- 6. bandwidth / latency ----
fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3))
b0 = [r for r in d["bench"] if r["max_delay_ms"] == 0]
hops = sorted({r["hops"] for r in b0}); x = np.arange(len(hops))
for ax_, key, lab in ((a1, "wire_bytes", "bytes on the wire"), (a2, "median_ms", "median latency (ms)")):
    p = [next(r[key] for r in b0 if r["hops"] == h and not r["padding"]) for h in hops]; q = [next(r[key] for r in b0 if r["hops"] == h and r["padding"]) for h in hops]
    ax_.bar(x - .2, p, .4, color=MID, label="no padding"); ax_.bar(x + .2, q, .4, color=DEEP, label="padded"); ax_.set_xticks(x, [str(h) for h in hops]); ax_.set_xlabel("relays"); ax_.set_ylabel(lab); ax_.legend(frameon=False, fontsize=8); ax_.spines[["top", "right"]].set_visible(False)
fig.savefig("docs/img/cost.png", dpi=170, bbox_inches="tight"); plt.close(fig)
print("diagrams written")
