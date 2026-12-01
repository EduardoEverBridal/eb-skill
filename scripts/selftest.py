#!/usr/bin/env python3
"""Checks the skill's local pieces work: headless browser, screenshot crop, merge, map tiles."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MOCK = """<!doctype html><meta charset="utf-8"><body style="margin:0;font:15px Arial;background:#fff">
<div style="padding:12px"><b>Test Venue</b><br>Sponsored</div><div style="padding:0 12px 10px">Hello ✨ test copy</div>
<div style="height:300px;background:#d9c7a3"></div>
<div style="display:flex;justify-content:space-between;padding:10px 12px;background:#f0f2f5">
<b>Headline</b><span style="background:#e4e6eb;padding:6px 10px;border-radius:6px">Learn more</span></div>
<div style="padding:10px 12px">Like · Comment · Share</div></body>"""


def main():
    ok = True
    tmp = tempfile.mkdtemp(prefix="eb-selftest-")
    try:
        import approval_kit as k
        from playwright.sync_api import sync_playwright
        from PIL import Image

        mock = os.path.join(tmp, "mock.html")
        open(mock, "w", encoding="utf-8").write(MOCK)
        url = "file://" + mock.replace("\\", "/") if os.name != "nt" else "file:///" + mock.replace("\\", "/")
        shots, copies, seen = k.shoot([{"name": "Test Ad 1", "preview_url": url}, {"name": "Test Ad 2", "preview_url": url}], tmp)
        if seen[0]["headline"] != "Headline" or seen[0]["cta"] != "Learn more" or "test copy" not in seen[0]["body"]:
            print(f"  !!  reading the ad's words off the preview: {seen[0]}")
            ok = False
        else:
            print("  ok  reads headline, button and copy off the preview")
        h = Image.open(shots[0]).height
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 360, "height": 400}, device_scale_factor=2)
            pg.goto(url)
            full = 2 * pg.evaluate("() => document.body.scrollHeight")
            b.close()
        print(f"  ok  browser + screenshot (cropped below the button: {h}px of ~{full}px)")
        if h >= full:
            print("  !!  crop below the CTA didn't trigger")
            ok = False
        k.merge(shots, os.path.join(tmp, "merged.png"))
        k.merge(copies, os.path.join(tmp, "copy.png"), align="top")
        print("  ok  merge + copy")
    except Exception as e:
        print(f"  !!  screenshots: {e}")
        ok = False
    try:  # every script must at least load
        import py_compile
        for f in sorted(os.listdir(HERE)):
            if f.endswith(".py"):
                py_compile.compile(os.path.join(HERE, f), doraise=True)
        import json
        json.load(open(os.path.join(HERE, "..", "config.json"), encoding="utf-8"))
        print("  ok  scripts + config load")
    except Exception as e:
        print(f"  !!  scripts/config: {e}")
        ok = False
    try:
        import targeting_map as m
        m.render(30.1, -95.6, 50, "Test", os.path.join(tmp, "map.png"))
        print("  ok  map (OpenStreetMap reachable)")
    except Exception as e:
        print(f"  !!  map: {e}  (only the targeting map is affected)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
