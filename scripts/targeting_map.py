#!/usr/bin/env python3
"""Targeting map for the approval thread: venue pin + radius circle on an OpenStreetMap base.

Also used to geocode a venue address into lat/lng for the ad set's custom location.

  python3 targeting_map.py --address "123 Main St, Tomball, TX 77375" --radius-mi 50 --out map.png --label "Sans Souci"
  python3 targeting_map.py --lat 30.09 --lng -95.61 --radius-mi 50 --out map.png
  python3 targeting_map.py --address "..." --geocode-only     # prints {"lat":..,"lng":..,"display_name":..}
"""
import argparse
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont

UA = "eb-meta-ads-skill/1.0 (internal ad approval tool)"
TILE = 256
W, H = 1000, 760


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def geocode(address):
    q = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
    res = json.loads(get(f"https://nominatim.openstreetmap.org/search?{q}"))
    if not res:
        # Retry without the street line (venue footers often have suite numbers etc.)
        parts = [p.strip() for p in address.split(",")]
        if len(parts) > 2:
            time.sleep(1)
            q = urllib.parse.urlencode({"q": ", ".join(parts[1:]), "format": "json", "limit": 1})
            res = json.loads(get(f"https://nominatim.openstreetmap.org/search?{q}"))
    if not res:
        sys.exit(f"Could not geocode: {address}")
    return float(res[0]["lat"]), float(res[0]["lon"]), res[0].get("display_name", "")


def world_px(lat, lng, z):
    s = TILE * 2 ** z
    x = (lng + 180) / 360 * s
    siny = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * s
    return x, y


def pick_zoom(lat, radius_m):
    # metres per pixel at zoom z = 156543.03 * cos(lat) / 2^z ; fit the circle in ~75% of the height
    for z in range(13, 3, -1):
        mpp = 156543.03 * math.cos(math.radians(lat)) / 2 ** z
        if (2 * radius_m / mpp) <= H * 0.75:
            return z, mpp
    return 4, 156543.03 * math.cos(math.radians(lat)) / 16


def render(lat, lng, radius_mi, label, out):
    radius_m = radius_mi * 1609.344
    z, mpp = pick_zoom(lat, radius_m)
    cx, cy = world_px(lat, lng, z)
    x0, y0 = cx - W / 2, cy - H / 2
    canvas = Image.new("RGB", (W, H), (230, 230, 230))
    for tx in range(int(x0 // TILE), int((x0 + W) // TILE) + 1):
        for ty in range(int(y0 // TILE), int((y0 + H) // TILE) + 1):
            n = 2 ** z
            try:
                tile = Image.open(io.BytesIO(get(f"https://tile.openstreetmap.org/{z}/{tx % n}/{ty}.png"))).convert("RGB")
                canvas.paste(tile, (int(tx * TILE - x0), int(ty * TILE - y0)))
            except Exception as e:  # missing tile = grey square, map still readable
                print(f"  tile {z}/{tx}/{ty} failed: {e}")

    r_px = radius_m / mpp
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    box = (W / 2 - r_px, H / 2 - r_px, W / 2 + r_px, H / 2 + r_px)
    d.ellipse(box, fill=(24, 119, 242, 45), outline=(24, 119, 242, 230), width=4)
    d.ellipse((W / 2 - 11, H / 2 - 11, W / 2 + 11, H / 2 + 11), fill=(24, 119, 242, 255), outline=(255, 255, 255, 255), width=4)
    img = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")

    d = ImageDraw.Draw(img)
    f = fs = None
    for bold, reg in (("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"),
                      ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf")):
        try:
            f, fs = ImageFont.truetype(bold, 24), ImageFont.truetype(reg, 16)
            break
        except Exception:
            continue
    if f is None:
        f = fs = ImageFont.load_default()
    text = f"{label}  ·  {radius_mi:g} mi radius" if label else f"{radius_mi:g} mi radius"
    tw = d.textlength(text, font=f)
    d.rounded_rectangle((16, 16, 16 + tw + 32, 16 + 48), radius=10, fill=(255, 255, 255))
    d.text((32, 27), text, font=f, fill=(28, 30, 33))
    credit = "© OpenStreetMap contributors"
    cw = d.textlength(credit, font=fs)
    d.rectangle((W - cw - 16, H - 26, W, H), fill=(255, 255, 255))
    d.text((W - cw - 8, H - 23), credit, font=fs, fill=(90, 90, 90))
    img.save(out)
    print(f"  map -> {out}  (zoom {z}, center {lat:.5f},{lng:.5f})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--address")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lng", type=float)
    ap.add_argument("--radius-mi", type=float, default=50)
    ap.add_argument("--label", default="")
    ap.add_argument("--out", default="map.png")
    ap.add_argument("--geocode-only", action="store_true")
    a = ap.parse_args()

    if a.lat is None:
        if not a.address:
            sys.exit("Give --address or --lat/--lng")
        lat, lng, name = geocode(a.address)
        if a.geocode_only:
            print(json.dumps({"lat": lat, "lng": lng, "display_name": name}))
            return
        print(f"  geocoded: {name} -> {lat:.5f},{lng:.5f}")
    else:
        lat, lng = a.lat, a.lng
    render(lat, lng, a.radius_mi, a.label, a.out)


if __name__ == "__main__":
    main()
