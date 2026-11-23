"""End-to-end browser check (optional, not part of pytest).
   pip install playwright && playwright install chromium
   python mini_tor.py &   then:   python e2e_check.py [http://localhost:5000]   (SHOTS=1 saves docs/screens/*.png)"""
import os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000"
SHOTS = os.environ.get("SHOTS") == "1"
def send_and_wait(pg):
    pg.evaluate("document.querySelector('#res').innerHTML=''")            # drop the previous result first
    pg.click("#go"); pg.wait_for_selector("#res .ok", timeout=20000)


ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))

with sync_playwright() as p:
    b = p.chromium.launch()
    alice = b.new_context(viewport={"width": 1100, "height": 900}).new_page()      # separate browser profile
    eve = b.new_context(viewport={"width": 1100, "height": 900}).new_page()
    errs = []
    for pg in (alice, eve):
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("dialog", lambda d: d.accept())

    alice.goto(URL)
    alice.wait_for_selector("#tip", state="visible", timeout=5000)                  # tour auto-starts on first visit
    ok(True, "guided tour opens by itself for a first-time visitor")
    if SHOTS: alice.screenshot(path="docs/screens/01_tour.png")
    for _ in range(4):
        alice.click("#tip button")
    ok(alice.locator("#tip").is_hidden(), "tour can be finished with Next")

    send_and_wait(alice)
    ok("The reply came back" in alice.inner_text("#res"), "message to Bob travels, is peeled and the reply returns")
    ok(alice.locator(".node").count() == 5, "5 nodes drawn: You, 3 relays, Bob")
    if SHOTS: alice.screenshot(path="docs/screens/02_peeled.png", full_page=True)

    alice.fill("#handle", "alice")
    alice.click("#reg button")
    alice.wait_for_selector("#me", state="visible")
    ok("alice" in alice.inner_text("#mename"), "alice creates a mailbox")

    eve.goto(URL); eve.evaluate("localStorage.setItem('tor_seen','1')"); eve.reload()
    eve.click("text=Refresh people")
    eve.wait_for_function("[...document.querySelectorAll('#to option')].some(o=>o.text==='alice')")
    eve.select_option("#to", "alice")
    eve.fill("#msg", "meet at noon")
    send_and_wait(eve)
    ok("Delivered to alice" in eve.inner_text("#res"), "second visitor sends to alice through the relays")

    alice.click("#me >> text=Check inbox")
    alice.wait_for_selector(".mail >> text=meet at noon", timeout=5000)
    ok("sender unknown" in alice.inner_text("#box"), "alice reads the message, sender is unknown by design")
    if SHOTS: alice.screenshot(path="docs/screens/03_inbox.png", full_page=True)

    # visitor-level revoke must not affect the other visitor
    eve.click("text=Advanced settings"); eve.click("text=Remove the Middle relay")
    send_and_wait(eve)
    ok("Middle" not in eve.inner_text("#nodes"), "eve revoked Middle: her path avoids it")
    alice.fill("#msg", "hi"); alice.select_option("#to", "Bob"); send_and_wait(alice)
    ok("Middle" in alice.inner_text("#nodes"), "alice still uses Middle (revoke is per visitor)")

    alice.click("text=Advanced settings")
    alice.click("text=Speed vs privacy test"); alice.wait_for_selector("#bench table", timeout=20000)
    ok(alice.locator("#bench tr").count() == 10, "benchmark table renders 9 rows")
    alice.click("#r-tamper >> xpath=../../button"); alice.wait_for_selector("#r-tamper .ok")
    ok("tampering" in alice.inner_text("#r-tamper"), "tamper attack shows the GCM rejection")
    if SHOTS: alice.screenshot(path="docs/screens/04_attacks.png", full_page=True)

    mob = b.new_context(viewport={"width": 390, "height": 800}).new_page()
    mob.goto(URL); mob.evaluate("localStorage.setItem('tor_seen','1')"); mob.reload()
    ok(mob.evaluate("document.documentElement.scrollWidth <= 390 + 1"), "no sideways scrolling on a phone-sized screen")
    ok(not errs, "no JavaScript errors in any page: %s" % errs)
    b.close()
print("ALL E2E CHECKS PASSED")
