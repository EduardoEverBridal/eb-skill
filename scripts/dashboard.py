#!/usr/bin/env python3
"""EB B2C Dashboard access (source of truth for which accounts a buyer works each day).

The dashboard is login-gated (Supabase email + password). The buyer signs in ONCE in a normal browser
window opened by this script; the session is saved on their computer and reused headless after that.
Claude never sees or types the password.

  dashboard.py login                 open a browser window, wait for the buyer to sign in, save the session
  dashboard.py snapshot OUT_DIR      load the 7-day view headless, save page.txt, links.json, page.png, page.html
  dashboard.py status                exit 0 if the saved session still works, 3 if the buyer must log in again
  dashboard.py export OUT.csv        download the ledger CSV (7-day window, all columns)
  dashboard.py today --buyer "Johnny Cedeño" [--date YYYY-MM-DD] [--out DIR]
                                     the buyer's accounts in today's tier (the day's cluster), as a table + JSON
  dashboard.py buyers                list the publicist names in the ledger (to pick the buyer's exact name)
  dashboard.py set-buyer "Name"      remember the buyer's dashboard name in ~/.eb-meta-ads/profile.json
  dashboard.py clickup-map OUT.json  venue -> ClickUp card links the dashboard already knows (Paid media > ClickUp cards)
"""
import json
import os
import sys
import time

BASE = "https://eb-b2c-dashboard.vercel.app"
URL = BASE + "/?window=7d"
HOME = os.path.expanduser("~")
STATE = os.path.join(HOME, ".eb-meta-ads", "dashboard-session.json")
PROFILE = os.path.join(HOME, ".eb-meta-ads", "profile.json")


def on_login_page(page):
    return "/login" in page.url or page.locator("input[type=password]").count() > 0


def login():
    from playwright.sync_api import sync_playwright
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=False)
        ctx = b.new_context(viewport={"width": 1400, "height": 900})
        page = ctx.new_page()
        page.goto(URL, wait_until="domcontentloaded")
        print("A browser window is open. Sign in to the EverBridal dashboard there (up to 5 minutes).", flush=True)
        deadline = time.time() + 300
        last = 0
        while time.time() < deadline:
            time.sleep(2)
            try:
                cookies = ctx.cookies()
                authed = any(c["name"].startswith("sb-") and "auth-token" in c["name"] for c in cookies)
                if not authed:
                    try:
                        authed = page.evaluate("() => Object.keys(localStorage).some(k => k.includes('auth-token'))")
                    except Exception:
                        pass
                if time.time() - last > 15:
                    print(f"  waiting... url={page.url} auth_cookie={authed}", flush=True)
                    last = time.time()
                if authed:
                    page.wait_for_timeout(3000)
                    ctx.storage_state(path=STATE)
                    os.chmod(STATE, 0o600)
                    print(f"Signed in. Session saved to {STATE}", flush=True)
                    b.close()
                    return 0
            except Exception as e:
                print(f"  check failed: {e}", flush=True)
        print("Timed out waiting for sign-in.")
        b.close()
        return 1


def open_dashboard(p, url=None):
    if not os.path.exists(STATE):
        return None, None, None
    b = p.chromium.launch()
    ctx = b.new_context(storage_state=STATE, viewport={"width": 1440, "height": 1000}, locale="en-US")
    page = ctx.new_page()
    page.goto(url or URL, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass  # live connections keep the page from going idle; content is there anyway
    page.wait_for_timeout(4000)
    if on_login_page(page):
        b.close()
        return None, None, None
    ctx.storage_state(path=STATE)  # keep the refreshed tokens
    return b, ctx, page


def snapshot(out_dir, path=None):
    from playwright.sync_api import sync_playwright
    os.makedirs(out_dir, exist_ok=True)
    with sync_playwright() as p:
        b, ctx, page = open_dashboard(p, BASE + path if path else None)
        if not page:
            print("SESSION_EXPIRED: run `dashboard.py login` and sign in again.")
            return 3
        text = page.evaluate("() => document.body.innerText")
        links = page.evaluate("""() => [...document.querySelectorAll('a[href]')]
            .map(a => ({text: (a.innerText || a.getAttribute('aria-label') || a.title || '').trim(), href: a.href}))""")
        open(os.path.join(out_dir, "page.txt"), "w", encoding="utf-8").write(text)
        json.dump(links, open(os.path.join(out_dir, "links.json"), "w"), indent=1)
        open(os.path.join(out_dir, "page.html"), "w", encoding="utf-8").write(page.content())
        page.screenshot(path=os.path.join(out_dir, "page.png"), full_page=True)
        b.close()
    print(f"Saved dashboard snapshot to {out_dir} ({len(text)} chars, {len(links)} links)")
    return 0


def status():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, ctx, page = open_dashboard(p)
        if not page:
            print("SESSION_EXPIRED")
            return 3
        b.close()
    print("SESSION_OK")
    return 0


def export_csv(out_csv):
    from playwright.sync_api import sync_playwright
    os.makedirs(os.path.dirname(os.path.abspath(out_csv)), exist_ok=True)
    with sync_playwright() as p:
        b, ctx, page = open_dashboard(p)
        if not page:
            print("SESSION_EXPIRED: run `dashboard.py login` and sign in again.")
            return 3
        page.get_by_role("button", name="Export", exact=True).first.click()
        page.wait_for_timeout(800)
        with page.expect_download(timeout=60000) as dl:
            page.get_by_text("CSV (all columns)").first.click()
        dl.value.save_as(out_csv)
        b.close()
    return 0


def _norm(x):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", (x or "").lower()) if not unicodedata.combining(c)).strip()


def _rows(csv_path):
    import csv
    with open(csv_path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _num(v):
    try:
        return float(str(v).replace("$", "").replace(",", ""))
    except Exception:
        return None


def tier_of_row(r, T):
    """Dashboard tiers on the 7-day CPL: green <= green_max, yellow <= yellow_max, red above.
    Spending with 0 paid leads = red. No spend = 'not spending' (shown apart, worked with red)."""
    spend, leads, cpl = _num(r.get("Ad spend (USD)")) or 0, _num(r.get("Paid leads")) or 0, _num(r.get("CPL (USD)"))
    if spend <= 0:
        return "not spending"
    if leads <= 0 or cpl is None:
        return "red"
    if cpl <= T["green_max_cpl"]:
        return "green"
    if cpl <= T["yellow_max_cpl"]:
        return "yellow"
    return "red"


DAY_TIER = {0: "red", 1: "yellow", 2: "red", 3: "yellow", 4: "green"}


def today(buyer, date_str, out_dir):
    import datetime as dt
    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config.json")))
    T = cfg["tiers"]
    day = dt.date.fromisoformat(date_str) if date_str else dt.date.today()
    out_dir = out_dir or os.path.join(HOME, "Documents", "EB Ads Approvals", "_daily", day.isoformat())
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, "ledger-7d.csv")
    rc = export_csv(csv_path)
    if rc:
        return rc
    rows = _rows(csv_path)
    nb = _norm(buyer)
    mine = [r for r in rows if _norm(r.get("Publicist (FB)")) == nb] or \
           [r for r in rows if nb and nb in _norm(r.get("Publicist (FB)"))]
    if not mine:
        names = sorted({r.get("Publicist (FB)") for r in rows if r.get("Publicist (FB)")})
        print(f"No venues for '{buyer}'. Publicist names in the dashboard: {', '.join(names)}")
        return 4
    want = DAY_TIER.get(day.weekday())
    refresh_days = cfg.get("refresh_due_days", 30)
    items = []
    for r in mine:
        t = tier_of_row(r, T)
        items.append({
            "venue": r["Venue"], "tier": t, "status": r.get("Status"), "delivery": r.get("Ad delivery"),
            "cpl_7d": _num(r.get("CPL (USD)")), "paid_leads_7d": _num(r.get("Paid leads")),
            "spend_7d": _num(r.get("Ad spend (USD)")), "target_7d": _num(r.get("Target (USD)")),
            "spend_pace": r.get("Spend pace"), "ad_age_days": _num(r.get("Ad age (days)")),
            "csr": r.get("CSR"), "meta_account": (r.get("Meta account") or "").replace("act_", ""),
            "scheduled_offboard": r.get("Scheduled offboard"), "package": r.get("Package"),
            "refresh_due": (_num(r.get("Ad age (days)")) or 0) >= refresh_days,
        })
    active = [i for i in items if (i["status"] or "").lower() == "active"]
    other = [i for i in items if i not in active]
    if want == "red":
        cluster = [i for i in active if i["tier"] in ("red", "not spending")]
    elif want:
        cluster = [i for i in active if i["tier"] == want]
    else:
        cluster = []
    cluster.sort(key=lambda i: (i["tier"] != "not spending", -(i["cpl_7d"] or 999)))

    label = {None: "weekend: no tier scheduled"}.get(want, f"{want} accounts")
    print(f"## {buyer} · {day.strftime('%A %b %d')} · {label} · {len(cluster)} of {len(active)} active venues\n")
    if cluster:
        print("| Venue | Tier | CPL 7d | Paid leads | Spend / target | Ad age | CSR |")
        print("|---|---|---|---|---|---|---|")
        for i in cluster:
            cpl = f"${i['cpl_7d']:.2f}" if i["cpl_7d"] else "-"
            age = f"{i['ad_age_days']:.0f}d" + (" ⚑ refresh" if i["refresh_due"] else "") if i["ad_age_days"] is not None else "-"
            sp = f"${i['spend_7d'] or 0:.0f} / ${i['target_7d'] or 0:.0f}"
            print(f"| {i['venue']} | {i['tier']} | {cpl} | {i['paid_leads_7d'] or 0:.0f} | {sp} | {age} | {i['csr'] or '-'} |")
    counts = {}
    for i in active:
        counts[i["tier"]] = counts.get(i["tier"], 0) + 1
    print(f"\nAll your active venues: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if other:
        print("Not active (left out): " + ", ".join(f"{i['venue']} ({i['status']})" for i in other))
    json.dump({"buyer": buyer, "date": day.isoformat(), "tier_today": want, "cluster": cluster,
               "all_active": active, "not_active": other},
              open(os.path.join(out_dir, "today.json"), "w"), indent=1)
    print(f"\nSaved: {os.path.join(out_dir, 'today.json')}")
    return 0


def clickup_map(out_json):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b, ctx, page = open_dashboard(p, BASE + "/paid-media")
        if not page:
            print("SESSION_EXPIRED: run `dashboard.py login` and sign in again.")
            return 3
        page.get_by_text("ClickUp cards", exact=True).first.click()
        page.wait_for_timeout(4000)
        links = page.evaluate("""() => [...document.querySelectorAll('a[href*="app.clickup.com/t/"]')]
            .map(a => ({venue: a.innerText.trim().replace(/^[\u201c"]|[\u201d"]$/g, ''), url: a.href}))""")
        b.close()
    m = {l["venue"]: l["url"] for l in links if l["venue"]}
    json.dump(m, open(out_json, "w"), indent=1, ensure_ascii=False)
    print(f"{len(m)} venues linked to a ClickUp card -> {out_json}")
    return 0


def buyers():
    import tempfile
    tmp = os.path.join(tempfile.mkdtemp(), "ledger.csv")
    rc = export_csv(tmp)
    if rc:
        return rc
    names = {}
    for r in _rows(tmp):
        n = r.get("Publicist (FB)") or "(unassigned)"
        names[n] = names.get(n, 0) + 1
    for n, c in sorted(names.items(), key=lambda x: -x[1]):
        print(f"{n}: {c} venues")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "login":
        sys.exit(login())
    if cmd == "snapshot" and len(sys.argv) > 2:
        sys.exit(snapshot(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
    if cmd == "status":
        sys.exit(status())
    if cmd == "export" and len(sys.argv) > 2:
        sys.exit(export_csv(sys.argv[2]))
    if cmd == "buyers":
        sys.exit(buyers())
    if cmd == "today":
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd"); ap.add_argument("--buyer")
        ap.add_argument("--date"); ap.add_argument("--out")
        a = ap.parse_args()
        buyer = a.buyer or (json.load(open(PROFILE)).get("publicist") if os.path.exists(PROFILE) else None)
        if not buyer:
            print("NO_BUYER: run `dashboard.py set-buyer \"<name as in the dashboard>\"` first (see `dashboard.py buyers`).")
            sys.exit(5)
        sys.exit(today(buyer, a.date, a.out))
    if cmd == "set-buyer" and len(sys.argv) > 2:
        os.makedirs(os.path.dirname(PROFILE), exist_ok=True)
        json.dump({"publicist": sys.argv[2]}, open(PROFILE, "w"), indent=1, ensure_ascii=False)
        print(f"Saved buyer name: {sys.argv[2]}")
        sys.exit(0)
    if cmd == "clickup-map" and len(sys.argv) > 2:
        sys.exit(clickup_map(sys.argv[2]))
    print(__doc__)
    sys.exit(1)
