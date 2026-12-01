#!/usr/bin/env python3
"""Screenshot of the real Ads Manager targeting map for an ad set.

Ads Manager needs a Facebook login, so the buyer signs in ONCE in the skill's own browser window; the
session stays in ~/.eb-meta-ads/fb-profile on their computer. Claude never sees the password.
The script only opens the ad set's edit page and takes a picture of the audience map. It changes nothing.

  meta_map.py login                                   open the window, wait for the buyer to sign in
  meta_map.py status                                  exit 0 if signed in, 3 if not
  meta_map.py shot --act ACCOUNT --adset ADSET --out map.png
  meta_map.py snap URL OUT_DIR                        (debug) save a screenshot + text of any Meta page
"""
import argparse
import os
import sys
import time

PROFILE = os.path.join(os.path.expanduser("~"), ".eb-meta-ads", "fb-profile")
EDIT_URL = "https://adsmanager.facebook.com/adsmanager/manage/adsets/edit?act={act}&selected_adset_ids={adset}"


def context(p, headless=False, size=(1500, 1000), offscreen=False, scale=1):
    os.makedirs(PROFILE, exist_ok=True)
    args = ["--disable-blink-features=AutomationControlled"]
    if offscreen:  # a real (not headless) window, parked where the buyer doesn't see it
        args.append("--window-position=-3000,-3000")
    return p.chromium.launch_persistent_context(
        PROFILE, headless=headless, viewport={"width": size[0], "height": size[1]}, locale="en-US",
        device_scale_factor=scale, args=args)


def signed_in(ctx):
    return any(c["name"] == "c_user" and "facebook.com" in c["domain"] for c in ctx.cookies())


def login():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = context(p)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://business.facebook.com/", wait_until="domcontentloaded")
        if signed_in(ctx):
            print("Already signed in.", flush=True)
            ctx.close()
            return 0
        print("A browser window is open. Sign in to Facebook there (up to 10 minutes).", flush=True)
        deadline, last = time.time() + 600, 0
        while time.time() < deadline:
            time.sleep(2)
            try:
                ok = signed_in(ctx)
                if time.time() - last > 20:
                    print(f"  waiting... signed_in={ok}", flush=True)
                    last = time.time()
                if ok:
                    page.wait_for_timeout(6000)  # let 2FA / "trust this device" finish
                    print("Signed in. Session saved.", flush=True)
                    ctx.close()
                    return 0
            except Exception as e:
                print(f"  check failed: {e}", flush=True)
        print("Timed out waiting for sign-in.")
        ctx.close()
        return 1


def status():
    from playwright.sync_api import sync_playwright
    if not os.path.isdir(PROFILE):
        print("NOT_SIGNED_IN")
        return 3
    with sync_playwright() as p:
        # Same browser as login/shot (a real window parked off-screen). Headless uses a different
        # Chromium build that can't read this profile's cookies and wipes the saved session.
        ctx = context(p, offscreen=True)
        ok = signed_in(ctx)
        ctx.close()
    print("SIGNED_IN" if ok else "NOT_SIGNED_IN")
    return 0 if ok else 3


def snap(url, out_dir):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    with sync_playwright() as p:
        ctx = context(p)
        if not signed_in(ctx):
            print("NOT_SIGNED_IN")
            ctx.close()
            return 3
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(15000)
        page.screenshot(path=os.path.join(out_dir, "page.png"))
        open(os.path.join(out_dir, "page.txt"), "w", encoding="utf-8").write(page.evaluate("() => document.body.innerText"))
        print("url:", page.url)
        ctx.close()
    return 0


LABEL_JS = """() => { for (const e of document.querySelectorAll('span,div')) {
    if (e.children.length <= 1 && (e.innerText||'').trim() === 'Locations') {
        const r = e.getBoundingClientRect();
        if (r.height > 0 && r.top > 100 && r.top < 900) return [r.left, r.top, r.width, r.height]; } }
    return null; }"""
# The map's box (the clipped container around the 256px tiles) + whether it is actually showing.
MAP_JS = """() => { const t = [...document.querySelectorAll('img')].filter(i => { const r = i.getBoundingClientRect(); return r.width === 256 && r.height === 256; });
    if (!t.length) return null;
    let e = t[0].parentElement;
    while (e) { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
        if (cs.overflow !== 'visible' && r.width > 300 && r.width < 900 && r.height > 150) {
            const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return [r.left, r.top, r.width, r.height, !!(hit && e.contains(hit))]; }
        e = e.parentElement; }
    return null; }"""
TOGGLE_JS = """() => { for (const e of document.querySelectorAll('[role=button],button')) {
    if ((e.innerText||'').trim().startsWith('Toggle map')) { const r = e.getBoundingClientRect();
        if (r.height > 0) return [r.left + r.width / 2, r.top + r.height / 2]; } }
    return null; }"""


def shot(act, adset, out):
    """Open the ad set's edit page, unfold Locations and its map, save a picture. Read-only: it never
    types, never changes a field, never publishes."""
    from playwright.sync_api import sync_playwright
    if not os.path.isdir(PROFILE):
        print("NOT_SIGNED_IN")
        return 3
    with sync_playwright() as p:
        ctx = context(p, offscreen=True, scale=2)
        try:
            if not signed_in(ctx):
                print("NOT_SIGNED_IN")
                return 3
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(EDIT_URL.format(act=act, adset=adset), wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(10000)
            if "login" in page.url or "checkpoint" in page.url:
                print("NOT_SIGNED_IN (Facebook asked to log in again)")
                return 3
            page.mouse.move(790, 600)
            box = None
            for _ in range(20):
                box = page.evaluate(LABEL_JS)
                if box:
                    break
                page.mouse.wheel(0, 400)
                page.wait_for_timeout(900)
            if not box:
                print("Locations section not found on the page")
                return 1
            m = page.evaluate(MAP_JS)
            if not m:  # row is folded: open it (same click a buyer makes to look at the map)
                page.mouse.click(box[0] + 300, box[1] + 18)
                page.wait_for_timeout(4000)
            page.mouse.wheel(0, 300)
            page.wait_for_timeout(1500)
            m = page.evaluate(MAP_JS)
            if not m or not m[4]:
                tg = page.evaluate(TOGGLE_JS)
                if not tg:
                    print("Map toggle not found")
                    return 1
                page.mouse.click(tg[0], tg[1])
                page.wait_for_timeout(1000)
            page.mouse.move(300, 700)  # off the button so its tooltip goes away
            for _ in range(10):
                page.wait_for_timeout(1000)
                m = page.evaluate(MAP_JS)
                if m and m[4]:
                    break
            if not m or not m[4]:
                print("Map did not open")
                return 1
            page.wait_for_timeout(2500)  # tiles finish drawing
            box = page.evaluate(LABEL_JS) or [m[0], m[1] - 220, 0, 0]
            top = max(0, box[1] - 14)
            page.screenshot(path=out, clip={"x": m[0] - 18, "y": top, "width": m[2] + 36,
                                            "height": m[1] + m[3] + 12 - top})
            print(f"  map -> {out} (Ads Manager)")
            return 0
        except Exception as e:
            print(f"meta_map failed: {e}")
            return 1
        finally:
            ctx.close()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "login":
        sys.exit(login())
    if cmd == "status":
        sys.exit(status())
    if cmd == "snap" and len(sys.argv) > 3:
        sys.exit(snap(sys.argv[2], sys.argv[3]))
    if cmd == "shot":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd"); ap.add_argument("--act", required=True)
        ap.add_argument("--adset", required=True); ap.add_argument("--out", required=True)
        a = ap.parse_args()
        sys.exit(shot(a.act, a.adset, a.out))
    print(__doc__)
    sys.exit(1)
