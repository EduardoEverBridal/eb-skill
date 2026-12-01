#!/usr/bin/env python3
"""Post the approval message in Slack AS THE BUYER, through Slack's own web page.

Same browser window (and same saved profile, ~/.eb-meta-ads/fb-profile) that takes the Ads Manager map.
It opens Slack straight in the approval channel, posts the main message with merged.png, replies in its
thread with copy.png + map.png + the URL, then closes. It types and clicks like a person, so the message
is the buyer's own: no Slack API, no app badge, no "sent with Claude" footer.

Only run `post` after the buyer said to send it. The buyer signs in to Slack ONCE with `login`;
Claude never sees the password.

  slack_post.py login                       open the window on Slack, wait for the buyer to sign in
  slack_post.py status                      exit 0 if signed in to the EB workspace, 3 if not
  slack_post.py post manifest.json          post in the manifest's channel (config: slack.channel_ids)

Exit codes: 0 posted, 3 not signed in, 1 anything else (nothing is sent unless it prints POSTED).
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meta_map import PROFILE, context  # noqa: E402  same profile + window as the map

CFG = json.load(open(os.path.join(HERE, "..", "config.json")))
SL = CFG["slack"]
TEAM = SL["team_id"]
CLIENT = "https://app.slack.com/client/{team}/{chan}"

COMPOSER = '[data-qa="message_input"] .ql-editor'

# The composer's own "attach" file input: climb from the composer to the first box that holds one.
FILE_INPUT_JS = """(ed) => { let e = ed;
    while (e && e !== document.body) { const i = e.querySelector('input[type=file][data-qa="file_upload"]');
        if (i) return i; e = e.parentElement; }
    return null; }"""
# The signed-in user of the EB workspace (from Slack's own local config).
ME_JS = """(team) => { try { const t = JSON.parse(localStorage.getItem('localConfig_v2') || '{}').teams[team];
    return t ? t.user_id : null; } catch (e) { return null; } }"""
# A "Preview <Venue> for approval" message already in the channel from the last 20 hours -> who/when.
DUP_JS = """(lead) => { const now = Date.now() / 1000;
    for (const e of document.querySelectorAll('[data-qa="virtual-list-item"]')) {
        const ts = parseFloat((e.id || '').replace('message-list_', ''));
        if (!ts || now - ts > 20 * 3600) continue;
        const t = e.innerText || '';
        if (t.toLowerCase().includes(lead.toLowerCase())) return '(' + t.trim().split('\\n').slice(0, 2).join(' ').trim() + ')'; }
    return null; }"""
HEADER_JS = """() => { const e = document.querySelector('[data-qa="channel_name"], button[data-qa="channel_name_button"]');
    return e ? e.innerText.trim() : ''; }"""


def signed_in(page):
    return bool(page.evaluate(ME_JS, TEAM))


SAFE_BUTTONS = ["no thanks", "not now", "close", "got it", "dismiss", "skip", "maybe later", "ok"]
MODAL_JS = """(safe) => { const out = [];
    for (const m of document.querySelectorAll('.ReactModalPortal .ReactModal__Overlay--after-open')) {
        const btns = [...m.querySelectorAll('button')];
        const label = b => ((b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase());
        let hit = null;
        for (const want of safe) { hit = btns.find(b => label(b) === want); if (hit) break; }
        if (hit) { hit.click(); out.push('closed: ' + (m.innerText || '').trim().split('\\n').slice(0, 2).join(' / ')); }
        else out.push('BLOCKED: ' + (m.innerText || '').trim().slice(0, 120).replace(/\\n/g, ' / '));
    }
    return out; }"""


def dismiss_dialogs(page):
    """Slack web throws pop-ups over the page ('Set yourself to active?', new-feature tips) and they
    block the message box. Close each one through a harmless button only ('No thanks' before anything
    else: never change the buyer's status). A pop-up with no such button stops the run: nothing is sent."""
    for _ in range(4):
        res = page.evaluate(MODAL_JS, SAFE_BUTTONS)
        if not res:
            return
        blocked = [r for r in res if r.startswith("BLOCKED")]
        if blocked:
            raise RuntimeError("a Slack pop-up is in the way and has no close button: " + blocked[0][9:])
        page.wait_for_timeout(700)
    raise RuntimeError("a Slack pop-up keeps coming back")


def open_slack(ctx, chan):
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(CLIENT.format(team=TEAM, chan=chan), wait_until="domcontentloaded", timeout=90000)
    try:
        page.wait_for_selector(COMPOSER, timeout=45000)
    except Exception:
        return page, False
    page.wait_for_timeout(2500)
    dismiss_dialogs(page)
    return page, signed_in(page)


def login():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = context(p, size=(1300, 900))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(f"https://{SL['workspace_domain']}/", wait_until="domcontentloaded")
        print("A browser window is open. Sign in to the EverBridal Slack there (up to 10 minutes).", flush=True)
        print("When a pop-up asks to open the Slack app, click CANCEL, then continue in the browser.", flush=True)
        deadline, last = time.time() + 600, 0
        while time.time() < deadline:
            time.sleep(2)
            try:
                # Slack can finish sign-in in another tab: check every tab, plus the auth cookie "d"
                ok = any("app.slack.com/client" in pg.url and signed_in(pg) for pg in ctx.pages) or \
                    any(c["name"] == "d" and "slack.com" in c["domain"] for c in ctx.cookies())
                if time.time() - last > 20:
                    print(f"  waiting... signed_in={ok}", flush=True)
                    last = time.time()
                if ok:
                    page.wait_for_timeout(4000)
                    print("Signed in to Slack. Session saved.", flush=True)
                    ctx.close()
                    return 0
            except Exception:
                pass  # page navigating during sign-in
        print("Timed out waiting for Slack sign-in.")
        ctx.close()
        return 1


def status():
    from playwright.sync_api import sync_playwright
    if not os.path.isdir(PROFILE):
        print("NOT_SIGNED_IN")
        return 3
    with sync_playwright() as p:
        ctx = context(p, offscreen=True)
        try:
            _, ok = open_slack(ctx, SL["channel_ids"][SL["recurring_approval_channel"]])
        finally:
            ctx.close()
    print("SIGNED_IN" if ok else "NOT_SIGNED_IN")
    return 0 if ok else 3


def composer_text(ed):
    return ed.evaluate("e => e.innerText").strip()


def attach(page, ed, files):
    dismiss_dialogs(page)
    inp = ed.evaluate_handle(FILE_INPUT_JS)
    if not inp.as_element():
        raise RuntimeError("attach button not found next to the message box")
    inp.as_element().set_input_files(files)
    # wait for Slack to finish uploading (send button turns on, no progress bars left)
    for _ in range(60):
        page.wait_for_timeout(1000)
        busy = page.evaluate("""() => !!document.querySelector('[role=progressbar], .c-progress_bar')""")
        if not busy:
            break
    page.wait_for_timeout(1500)
    dismiss_dialogs(page)


def slack_name(name):
    """Dashboard / SOP name -> the name Slack shows (config.json > slack.member_names)."""
    names = {k.lower(): v for k, v in SL.get("member_names", {}).items() if not k.startswith("_")}
    n = name.lstrip("@").strip()
    return names.get(n.lower()) or names.get(n.split()[0].lower()), n


def type_mention(page, ed, name):
    """Type @name and pick Slack's suggestion, only when it is exactly that person."""
    known, typed = slack_name(name)
    want = known or typed
    dismiss_dialogs(page)
    ed.type("@" + want, delay=40)
    opts = page.locator('[role="listbox"] [role="option"]')
    try:
        opts.first.wait_for(state="visible", timeout=8000)
    except Exception:
        raise RuntimeError(f"Slack has no member matching @{want}")
    page.wait_for_timeout(600)
    labels = [(opts.nth(i).inner_text() or "").strip() for i in range(min(opts.count(), 8))]
    firsts = [re.split(r"[\n\u2022\u00b7]", l)[0].strip() for l in labels]  # display name = first chunk
    if known:  # must be exactly the known Slack name
        hits = [i for i, f in enumerate(firsts) if f.lower() == known.lower()]
        if not hits:
            hits = [i for i, l in enumerate(labels) if known.lower() in l.lower()]
        if len(hits) != 1:
            raise RuntimeError(f"@{known}: Slack suggested {firsts[:4]}, no single exact match, not posting")
    else:  # not in the list: accept only if one single person matches the name
        hits = [i for i, l in enumerate(labels) if typed.split()[0].lower() in l.lower()]
        if len(hits) != 1:
            raise RuntimeError(f"@{typed} isn't in config.json > slack.member_names and Slack suggested "
                               f"{firsts[:4]}: not posting (add their Slack name to the list)")
    opts.nth(hits[0]).click()
    page.wait_for_timeout(400)
    return firsts[hits[0]]


def clear_box(page, ed):
    """Empty the message box (text only) so a failed run leaves no draft behind."""
    try:
        page.keyboard.press("Escape")
        ed.click()
        page.keyboard.press("ControlOrMeta+A")
        page.keyboard.press("Backspace")
        page.wait_for_timeout(400)
    except Exception:
        pass


def send(page, ed):
    dismiss_dialogs(page)
    ed.click()
    page.keyboard.press("Enter")
    for _ in range(20):
        page.wait_for_timeout(500)
        if not composer_text(ed):
            return
    raise RuntimeError("message did not leave the box after Enter")


def post(manifest):
    from playwright.sync_api import sync_playwright
    m = json.load(open(manifest))
    out = os.path.expanduser(m["out_dir"])
    merged, copy, mp = (os.path.join(out, f) for f in ("merged.png", "copy.png", "map.png"))
    if not os.path.exists(merged) or not os.path.exists(copy):
        print("merged.png / copy.png missing in out_dir: run approval_kit.py first")
        return 1
    thread_files = [copy] + ([mp] if os.path.exists(mp) else [])
    chan_name = m.get("channel") or SL["recurring_approval_channel"]
    chan_id = SL["channel_ids"].get(chan_name)
    if not chan_id:
        print(f"No channel id for {chan_name} in config.json > slack.channel_ids")
        return 1
    tags = m.get("tags") or []
    tags = tags if isinstance(tags, list) else re.findall(r"@(\S+)", tags)
    tags = [t.lstrip("@") for t in tags]
    if not tags:
        print("No CSR tag in the manifest (tags): not posting without one")
        return 1
    lead = f"Preview {m['venue']} for approval "
    main_sent = False

    with sync_playwright() as p:
        ctx = context(p, size=(1300, 900))  # visible on purpose: the buyer sees it post
        try:
            page, ok = open_slack(ctx, chan_id)
            if not ok:
                print("NOT_SIGNED_IN (run: slack_post.py login)")
                return 3
            # Slack can silently redirect to the last open conversation: check BOTH the address and
            # the channel name actually on screen before touching the message box.
            landed = page.url.split("?")[0].rstrip("/").split("/")[-1]
            header = page.evaluate(HEADER_JS)
            if landed != chan_id or header.lstrip("#") != chan_name.lstrip("#"):
                print(f"Opened '{header}' ({landed}), expected {chan_name} ({chan_id}): not posting")
                return 1
            # Someone (e.g. another buyer) already asked for this venue's approval recently?
            dup = page.evaluate(DUP_JS, lead.strip())
            if dup:
                print(f"Already posted in {chan_name} {dup}: not posting again")
                return 1
            page.wait_for_timeout(1500)
            dismiss_dialogs(page)
            ed = page.locator(COMPOSER).first
            if composer_text(ed):
                print("The message box already has a draft in it: not posting (clear it in Slack first)")
                return 1

            # 1) main message: "Preview <Venue> for approval @CSR" + merged.png. Words and tags first:
            #    if a tag can't be matched the box is wiped and nothing was attached yet.
            ed.click()
            ed.type(lead, delay=15)
            try:
                picked = []
                for t in tags:
                    picked.append(type_mention(page, ed, t))
                    ed.type(" ", delay=15)
            except Exception:
                clear_box(page, ed)
                raise
            attach(page, ed, [merged])
            sent_at = time.time()
            send(page, ed)
            main_sent = True
            print(f"  main message sent (tagged: {', '.join(picked)})", flush=True)

            # 2) find it and open its thread
            item = None
            for _ in range(30):
                page.wait_for_timeout(1000)
                cands = page.locator('[data-qa="virtual-list-item"]').filter(has_text=lead.strip())
                if cands.count():
                    item = cands.last
                    break
            if item is None:
                raise RuntimeError("could not find the message just sent")
            ts = (item.get_attribute("id") or "").replace("message-list_", "")
            dismiss_dialogs(page)
            item.hover()
            page.wait_for_timeout(600)
            btn = page.locator('[data-qa="start_thread"], button[aria-label="Reply in thread"]').first
            btn.click()
            page.wait_for_timeout(2500)
            dismiss_dialogs(page)
            # the thread's message box is the right-most one
            boxes = page.locator(COMPOSER)
            tb, best = None, -1
            for i in range(boxes.count()):
                bb = boxes.nth(i).bounding_box()
                if bb and bb["x"] > best:
                    tb, best = boxes.nth(i), bb["x"]
            if tb is None or boxes.count() < 2:
                raise RuntimeError("thread did not open (main message IS posted; add the thread by hand)")

            # 3) thread: copy.png + map.png + URL
            attach(page, tb, thread_files)
            tb.click()
            if m.get("url"):
                tb.type(m["url"], delay=10)
            send(page, tb)
            page.wait_for_timeout(3000)
            link = f"https://{SL['workspace_domain']}/archives/{chan_id}/p{ts.replace('.', '')}" if ts else ""
            print(f"POSTED {chan_name} {link}".strip())
            return 0
        except Exception as e:
            print(f"slack_post failed: {e}")
            print("  MAIN MESSAGE IS ALREADY POSTED: finish the thread by hand, do not run post again."
                  if main_sent else "  Nothing was sent.")
            return 1
        finally:
            ctx.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["login", "status", "post"])
    ap.add_argument("manifest", nargs="?")
    a = ap.parse_args()
    if a.cmd == "login":
        sys.exit(login())
    if a.cmd == "status":
        sys.exit(status())
    if not a.manifest:
        print("post needs manifest.json")
        sys.exit(1)
    sys.exit(post(a.manifest))
