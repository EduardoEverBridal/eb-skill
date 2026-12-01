#!/usr/bin/env python3
"""EB Meta Ads approval kit.

Makes the three files a media buyer posts in Slack and opens their folder:
  merged.png   every new ad side by side (Facebook mobile feed, top-left to just below the CTA)
  copy.png     Meta's own preview with "See more" expanded = the full primary text as it will show
  map.png      the targeting map (Ads Manager's own map when a Facebook session is saved, else a drawn one)

The folder (out_dir) holds ONLY those three. Per-ad screenshots and other working files go to work_dir.
The Slack text is printed at the end for Claude to put in the chat.

Usage:  approval_kit.py manifest.json

Manifest:
{
  "venue": "Sans Souci Ballroom",
  "out_dir":  "~/Documents/EB Ads Approvals/Sans Souci Ballroom/2026-11-19",
  "work_dir": "~/.eb-meta-ads/work/Sans Souci Ballroom/2026-11-19",
  "channel": "#01-facebook-approval-recurring-client",
  "tags": ["Sebastian"],
  "url": "https://venue.com/wedding-pricing",
  "page": "Sans Souci Ballroom",
  "body_file": "body.txt",
  "ads": [ {"name": "V2 Ad 9", "ad_id": "1202...", "headline": "Your Dream Wedding", "copy": true} ],
  "map": {"act": "2022284208417022", "adset_id": "1202...", "lat": 30.09, "lng": -95.61, "radius_mi": 50}
}
- ads: give "ad_id" only (or "creative_id" if you previewed by creative). The script finds the preview link itself in this Claude Code session's log
  (the result of the ads_get_ad_preview call you just made for that ad), so the 12,000-character link
  never has to be typed. If it can't find one it prints NEED_PREVIEW_URL and stops (exit 4): add
  "preview_url" for those ads and run again.
- "copy": true marks the ad(s) whose expanded text goes into copy.png (default: the first ad; mark one
  ad per different primary text).
- "headline", "page", "body_file" (path, relative to work_dir; an ad may carry its own) are what the ad
  SHOULD say. The script reads the words off each preview and prints OK / MISMATCH per ad.
- "map" may also be {"address": "...", "radius_mi": 50}. An Ads Manager map is kept per ad set and
  reused while the pin and radius stay the same ("fresh": true forces a new one).
"""
import glob
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CTA_LABELS = [
    "Learn more", "See details", "Get quote", "Get a quote", "Sign up", "Book now",
    "Contact us", "Get offer", "Apply now", "Subscribe", "Download", "Shop now",
    "Send message", "Get directions", "Request time", "Inquire now",
]
# Same defaults as the team's Screenshot Merger (assets/screenshot-merger.html):
# horizontal, keep original sizes, center aligned, gap 0, padding 0, white background.
GAP = 0
PAD = 0
BG = (255, 255, 255)

CUT_JS = """(labels) => {
    const want = new Set(labels.map(l => l.toLowerCase()));
    let best = 0;
    for (const el of document.querySelectorAll('body *')) {
        const t = (el.innerText || '').trim().toLowerCase();
        if (!want.has(t)) continue;
        const r = el.getBoundingClientRect();
        if (r.height > 0 && r.bottom + window.scrollY > best) best = r.bottom + window.scrollY;
    }
    return best;
}"""


# ---------- preview links from the session log ----------
def find_preview_urls(ad_ids):
    """Newest preview_url per ad id, read from Claude Code's own session logs (last 24 h). The link is
    what ads_get_ad_preview returned a moment ago; reading it here saves retyping ~12,000 characters."""
    want, found = set(str(a) for a in ad_ids), {}
    logs = glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "projects", "**", "*.jsonl"), recursive=True)
    logs = sorted((f for f in logs if time.time() - os.path.getmtime(f) < 86400), key=os.path.getmtime, reverse=True)
    for path in logs[:40]:
        calls, hits = {}, {}
        try:
            with open(path, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if "ads_get_ad_preview" not in line and "preview_url" not in line:
                        continue
                    try:
                        content = (json.loads(line).get("message") or {}).get("content")
                    except ValueError:
                        continue
                    for b in content if isinstance(content, list) else []:
                        if b.get("type") == "tool_use" and str(b.get("name", "")).endswith("ads_get_ad_preview"):
                            inp = b.get("input") or {}
                            for ad in (str(inp.get("ad_id") or ""), str(inp.get("creative_id") or "")):
                                if ad in want:
                                    calls[b.get("id")] = ad
                        elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                            c = b.get("content")
                            text = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                            m = re.search(r'"preview_url"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
                            if m:
                                hits[calls[b["tool_use_id"]]] = json.loads('"' + m.group(1) + '"')  # last one wins
        except OSError:
            continue
        for ad, url in hits.items():
            found.setdefault(ad, url)  # newest log first
        if want <= set(found):
            break
    return found


# ---------- reading the ad's words off the preview ----------
def read_ad(page):
    """Page name, primary text, headline and button label as the preview shows them (See more open)."""
    lines = [l.strip() for l in page.evaluate("() => document.body.innerText").replace("\u2026See more", "").split("\n")]
    labels = {c.lower() for c in CTA_LABELS}
    cta_i = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].lower() in labels), None)
    if cta_i is None:
        return {"page": lines[0] if lines else "", "body": "\n".join(lines), "headline": "", "cta": ""}
    head_i = next((i for i in range(cta_i - 1, 0, -1) if lines[i]), None)
    start = next((i + 1 for i, l in enumerate(lines[:6]) if l.startswith("Ad") and len(l) <= 6), 1)
    body = "\n".join(lines[start:head_i]).strip()
    return {"page": lines[0], "body": re.sub(r"\n{3,}", "\n\n", body),
            "headline": lines[head_i] if head_i else "", "cta": lines[cta_i]}


def squash(t):
    """Letters and digits only: a comparison that ignores spacing, emoji rendering and quote styles."""
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def check_ad(ad, seen, m, work):
    """One line per ad: what it says vs what the manifest says it should."""
    out, bad = [], False
    def cmp(label, got, exp, contains=False):
        nonlocal bad
        if not exp:
            out.append(f"{label}: {got}")
            return
        ok = squash(exp) in squash(got) if contains else squash(exp) == squash(got)
        bad = bad or not ok
        out.append(f"{label}: {got}" + ("" if ok else f"  <-- MISMATCH, expected: {exp}"))
    cmp("page", seen["page"], m.get("page"), contains=True)
    cmp("headline", seen["headline"], ad.get("headline"))
    out.append(f"button: {seen['cta'] or 'NOT FOUND'}")
    bf = ad.get("body_file") or m.get("body_file")
    if bf:
        bf = os.path.expanduser(bf)
        bf = bf if os.path.isabs(bf) else os.path.join(work, bf)
        try:
            ok = squash(open(bf, encoding="utf-8").read()) == squash(seen["body"])
        except OSError:
            ok = None
        bad = bad or ok is False
        out.append("copy: " + {True: "matches " + os.path.basename(bf), False: "MISMATCH vs " + os.path.basename(bf),
                               None: "(body_file not found)"}[ok])
    if not seen["cta"]:
        bad = True
    return ("  !! " if bad else "  ok ") + ad["name"] + " | " + " | ".join(out), bad


def capture(page, label):
    """Full-page screenshot cropped just below the CTA button (or trimmed of white space)."""
    full_h = page.evaluate("() => document.body.scrollHeight")
    page.set_viewport_size({"width": 360, "height": max(int(full_h), 400)})
    page.wait_for_timeout(300)
    cut = page.evaluate(CUT_JS, CTA_LABELS)
    img = Image.open(io.BytesIO(page.screenshot(full_page=True))).convert("RGB")
    if cut:
        bottom = min(img.height, int((cut + 10) * 2))
    else:
        bottom = trim_bottom(img)
        print(f"  ! {label}: no CTA button found, trimmed white space instead")
    return img.crop((0, 0, img.width, bottom))


def shoot(ads, work_dir):
    """Returns (paths of the per-ad screenshots, expanded-copy images, what each ad says)."""
    from playwright.sync_api import sync_playwright

    os.makedirs(work_dir, exist_ok=True)
    want_copy = [i for i, a in enumerate(ads) if a.get("copy")] or [0]
    paths, copies, seen = [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 360, "height": 1000}, device_scale_factor=2, locale="en-US",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        pages = []
        for ad in ads:  # open them all first: they load side by side
            page = ctx.new_page()
            page.goto(html.unescape(ad["preview_url"]), wait_until="domcontentloaded", timeout=60000)
            pages.append(page)
        for i, (ad, page) in enumerate(zip(ads, pages)):
            try:
                page.wait_for_load_state("networkidle", timeout=45000)
            except Exception:
                pass
            page.wait_for_timeout(1500)
            img = capture(page, ad["name"])
            safe = "".join(c if c.isalnum() or c in " -_." else "_" for c in ad["name"]).strip()
            path = os.path.join(work_dir, f"{i + 1:02d} - {safe}.png")
            img.save(path)
            paths.append(path)
            more = page.get_by_text("See more", exact=False)
            opened = False
            if more.count():
                more.first.click()
                page.wait_for_timeout(1200)
                opened = True
            if i in want_copy:
                copies.append(capture(page, ad["name"] + " (full copy)") if opened else img)
            seen.append(read_ad(page))
            page.close()
        browser.close()
    return paths, copies, seen


def trim_bottom(img):
    """Last row that is not near-white (+ a little margin)."""
    px = img.load()
    w, h = img.size
    for y in range(h - 1, 0, -1):
        for x in range(0, w, 8):
            r, g, b = px[x, y]
            if r < 245 or g < 245 or b < 245:
                return min(h, y + 20)
    return h


def merge(imgs, out_path, align="center"):
    """Side by side at original size: same output as the Screenshot Merger."""
    imgs = [Image.open(i).convert("RGB") if isinstance(i, str) else i for i in imgs]
    h = max(i.height for i in imgs)
    w = sum(i.width for i in imgs) + GAP * (len(imgs) - 1)
    canvas = Image.new("RGB", (w + PAD * 2, h + PAD * 2), BG)
    x = PAD
    for i in imgs:
        y = PAD if align == "top" else PAD + round((h - i.height) / 2)
        canvas.paste(i, (x, y))
        x += i.width + GAP
    canvas.save(out_path)
    return out_path


def open_folder(path):
    if os.environ.get("EB_NO_OPEN"):  # tests
        return
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", path], check=False)
        elif os.name == "nt":
            os.startfile(path)  # noqa
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        print(f"  (could not open the folder: {e})")


MAPS = os.path.join(os.path.expanduser("~"), ".eb-meta-ads", "maps")
MAP_MAX_AGE_DAYS = 45


def map_key(mp):
    return {k: mp.get(k) for k in ("act", "adset_id", "lat", "lng", "radius_mi", "address")}


def map_cmd(mp, out_path):
    return [sys.executable, os.path.join(HERE, "meta_map.py"), "shot",
            "--act", str(mp["act"]), "--adset", str(mp["adset_id"]), "--out", out_path]


def start_map(m, out_path):
    """Reuse the saved Ads Manager map if the pin and radius are the same; else start taking a new one
    in the background (it runs while the ad screenshots are made). Returns (kind, running process)."""
    mp = m["map"]
    if not (mp.get("act") and mp.get("adset_id")):
        return None, None
    png = os.path.join(MAPS, f"{mp['adset_id']}.png")
    try:
        meta = json.load(open(png[:-4] + ".json"))
        age = (time.time() - os.path.getmtime(png)) / 86400
        if not mp.get("fresh") and meta.get("key") == map_key(mp) and age < MAP_MAX_AGE_DAYS:
            shutil.copyfile(png, out_path)
            return f"Ads Manager, reused from {meta.get('saved', '?')}: same pin and radius", None
    except (OSError, ValueError):
        pass
    return None, subprocess.Popen(map_cmd(mp, out_path), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def finish_map(m, out_path, proc):
    mp = m["map"]
    label = m["venue"]
    why = "no act/adset_id in the manifest"
    if proc is not None:
        # Ads Manager is sometimes slow on the first load of the day: try twice before drawing one.
        for attempt in (1, 2):
            if attempt == 2:
                proc = subprocess.Popen(map_cmd(mp, out_path), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            text = proc.communicate()[0] or ""
            if proc.returncode == 0 and os.path.exists(out_path):
                os.makedirs(MAPS, exist_ok=True)
                png = os.path.join(MAPS, f"{mp['adset_id']}.png")
                shutil.copyfile(out_path, png)
                json.dump({"key": map_key(mp), "saved": time.strftime("%Y-%m-%d")}, open(png[:-4] + ".json", "w"))
                return "Ads Manager"
            lines = text.strip().splitlines()
            why = lines[-1].strip() if lines else f"exit {proc.returncode}"
            print(f"  ! Ads Manager map, try {attempt}: {why}", flush=True)
            if proc.returncode == 3:  # not signed in: a retry won't help
                break
    args = [sys.executable, os.path.join(HERE, "targeting_map.py"), "--out", out_path,
            "--radius-mi", str(mp.get("radius_mi", 50)), "--label", label]
    if "lat" in mp:
        args += ["--lat", str(mp["lat"]), "--lng", str(mp["lng"])]
    elif mp.get("address"):
        args += ["--address", mp["address"]]
    else:
        return None
    subprocess.run(args, check=True, capture_output=True)
    return f"DRAWN from the ad set's pin and radius, not Ads Manager ({why})"


def make_map(m, out_path):
    kind, proc = start_map(m, out_path)
    return kind or finish_map(m, out_path, proc)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    m = json.load(open(sys.argv[1]))
    out = os.path.expanduser(m.get("out_dir") or os.path.join("~", "Documents", "EB Ads Approvals", m["venue"]))
    work = os.path.expanduser(m.get("work_dir") or os.path.join("~", ".eb-meta-ads", "work", m["venue"]))
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(out):  # the folder holds only the three approval files
        if f not in ("merged.png", "copy.png", "map.png") and os.path.isfile(os.path.join(out, f)):
            os.replace(os.path.join(out, f), os.path.join(work, f))

    # preview links: from the manifest, else from this session's log (by ad id)
    missing = [a for a in m["ads"] if not a.get("preview_url")]
    if missing:
        urls = find_preview_urls([a[k] for a in missing for k in ("ad_id", "creative_id") if a.get(k)])
        for a in missing:
            url = urls.get(str(a.get("ad_id"))) or urls.get(str(a.get("creative_id")))
            if url:
                a["preview_url"] = url
        still = [a["name"] for a in m["ads"] if not a.get("preview_url")]
        if still:
            print("NEED_PREVIEW_URL: " + ", ".join(still))
            print("  (call ads_get_ad_preview for these ads first; if you already did, add \"preview_url\" to them in the manifest)")
            sys.exit(4)

    map_out, map_kind, map_proc = os.path.join(out, "map.png"), None, None
    if m.get("map"):
        map_kind, map_proc = start_map(m, map_out)  # runs while the screenshots are made

    print(f"Screenshots ({len(m['ads'])} ads)", flush=True)
    shots, copies, seen = shoot(m["ads"], work)
    merge(shots, os.path.join(out, "merged.png"))
    merge(copies, os.path.join(out, "copy.png"), align="top")
    open_folder(out)
    print(f"  merged.png + copy.png ready, folder opened: {out}", flush=True)

    if m.get("map"):
        map_kind = map_kind or finish_map(m, map_out, map_proc)
        print(f"  map.png ready ({map_kind})" if map_kind else "  ! no map: manifest map block is incomplete")

    print("\n--- WHAT EACH AD SAYS (read off Meta's preview) ---")
    any_bad = False
    for ad, sn in zip(m["ads"], seen):
        line, bad = check_ad(ad, sn, m, work)
        any_bad = any_bad or bad
        print(line)
    shown = set()
    for ad, sn in zip(m["ads"], seen):
        if squash(sn["body"]) not in shown:
            shown.add(squash(sn["body"]))
            print(f"\nPrimary text ({ad['name']}" + (", same on the others" if len(m["ads"]) > 1 and len({squash(x['body']) for x in seen}) == 1 else "") + "):")
            print("\n".join("  | " + l for l in sn["body"].split("\n")))
    print("\nCHECK: " + ("MISMATCH above, fix before sending for approval" if any_bad else "all ads say what the manifest expects"))

    names = ", ".join(a["name"] for a in m["ads"])
    print("\n--- SLACK ---")
    tags = m.get("tags") or "@<client CSR>"
    tags = " ".join("@" + t.lstrip("@") for t in tags) if isinstance(tags, list) else tags
    print(f"Channel: {m.get('channel', '#01-facebook-approval-recurring-client')}")
    print(f"Main message (with merged.png): Preview {m['venue']} for approval {tags}")
    print(f"Thread: copy.png" + (", map.png" if map_kind else "") + (f", and the URL {m['url']}" if m.get("url") else ""))
    print(f"Ads: {names}")
    print("Done.")


if __name__ == "__main__":
    main()
