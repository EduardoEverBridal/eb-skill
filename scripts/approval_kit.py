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
  "tags": "@Sebastian",
  "url": "https://venue.com/wedding-pricing",
  "ads": [ {"name": "V2 Ad 9", "preview_url": "https://business.facebook.com/ads/api/preview_iframe.php?...", "copy": true} ],
  "map": {"act": "2022284208417022", "adset_id": "1202...", "lat": 30.09, "lng": -95.61, "radius_mi": 50}
}
"copy": true marks the ad(s) whose expanded text goes into copy.png (default: the first ad; mark one ad
per different primary text). preview_url comes from ads_get_ad_preview (MOBILE_FEED_STANDARD); it works
without login for about a day. "map" may also be {"address": "...", "radius_mi": 50}.
"""
import html
import io
import json
import os
import subprocess
import sys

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
    """Returns (paths of the per-ad screenshots, list of expanded-copy images)."""
    from playwright.sync_api import sync_playwright

    os.makedirs(work_dir, exist_ok=True)
    want_copy = [i for i, a in enumerate(ads) if a.get("copy")] or [0]
    paths, copies = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 360, "height": 1000}, device_scale_factor=2, locale="en-US",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )
        for i, ad in enumerate(ads):
            page = ctx.new_page()
            page.goto(html.unescape(ad["preview_url"]), wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(2500)
            img = capture(page, ad["name"])
            safe = "".join(c if c.isalnum() or c in " -_." else "_" for c in ad["name"]).strip()
            path = os.path.join(work_dir, f"{i + 1:02d} - {safe}.png")
            img.save(path)
            paths.append(path)
            print(f"  ok {ad['name']}")
            if i in want_copy:
                more = page.get_by_text("See more", exact=False)
                if more.count():
                    more.first.click()
                    page.wait_for_timeout(1200)
                    copies.append(capture(page, ad["name"] + " (full copy)"))
                else:
                    copies.append(img)  # short copy: the ad already shows all of it
            page.close()
        browser.close()
    return paths, copies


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
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", path], check=False)
        elif os.name == "nt":
            os.startfile(path)  # noqa
        else:
            subprocess.run(["xdg-open", path], check=False)
    except Exception as e:
        print(f"  (could not open the folder: {e})")


def make_map(m, out_path):
    mp = m["map"]
    label = m["venue"]
    why = "no act/adset_id in the manifest"
    if mp.get("act") and mp.get("adset_id"):
        # Ads Manager is sometimes slow on the first load of the day: try twice before drawing one.
        for attempt in (1, 2):
            r = subprocess.run([sys.executable, os.path.join(HERE, "meta_map.py"), "shot",
                                "--act", str(mp["act"]), "--adset", str(mp["adset_id"]), "--out", out_path],
                               capture_output=True, text=True)
            if r.returncode == 0 and os.path.exists(out_path):
                return "Ads Manager"
            lines = (r.stdout + r.stderr).strip().splitlines()
            why = lines[-1].strip() if lines else f"exit {r.returncode}"
            print(f"  ! Ads Manager map, try {attempt}: {why}", flush=True)
            if r.returncode == 3:  # not signed in: a retry won't help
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

    print(f"Screenshots ({len(m['ads'])} ads)")
    shots, copies = shoot(m["ads"], work)
    merge(shots, os.path.join(out, "merged.png"))
    merge(copies, os.path.join(out, "copy.png"), align="top")
    open_folder(out)
    print(f"  merged.png + copy.png ready, folder opened: {out}")

    map_kind = None
    if m.get("map"):
        map_kind = make_map(m, os.path.join(out, "map.png"))
        print(f"  map.png ready ({map_kind})" if map_kind else "  ! no map: manifest map block is incomplete")

    names = ", ".join(a["name"] for a in m["ads"])
    print("\n--- SLACK ---")
    print(f"Channel: {m.get('channel', '#01-facebook-approval-recurring-client')}")
    print(f"Main message (with merged.png): Preview {m['venue']} for approval {m.get('tags', '@<client CSR>')}")
    print(f"Thread: copy.png" + (", map.png" if map_kind else "") + (f", and the URL {m['url']}" if m.get("url") else ""))
    print(f"Ads: {names}")
    print("Done.")


if __name__ == "__main__":
    main()
