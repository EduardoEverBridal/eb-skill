#!/usr/bin/env python3
"""Download Drive creatives through the buyer's own browser (already signed in to their EverBridal
Google account), so domain-only files work and nothing passes through Claude's context.

  fetch_creatives.py FILES.json
  FILES.json = [{"id": "<drive file id>", "name": "2026_V3_Ad7.png", "size": 1373994}, ...]
               (id/name/size straight from the Drive connector's search_files results)

Prints JSON: [{"name", "path", "size", "ok"}]. A file is "ok" when it is in ~/Downloads at the exact
Drive size. Waits up to 90 s for all of them.
"""
import json
import os
import subprocess
import sys
import time

DL = os.path.join(os.path.expanduser("~"), "Downloads")


def open_url(url):
    if sys.platform == "darwin":
        subprocess.run(["open", url], check=False)
    elif os.name == "nt":
        os.startfile(url)  # noqa
    else:
        subprocess.run(["xdg-open", url], check=False)


def find(name, size):
    """The file, or a browser-renamed copy like 'name (1).png', with the exact size."""
    stem, ext = os.path.splitext(name)
    cands = [f for f in os.listdir(DL) if f == name or (f.startswith(stem) and f.endswith(ext))]
    cands.sort(key=lambda f: os.path.getmtime(os.path.join(DL, f)), reverse=True)
    for f in cands:
        p = os.path.join(DL, f)
        if size is None or os.path.getsize(p) == int(size):
            return p
    return None


def main():
    files = json.load(open(sys.argv[1]))
    out = []
    for f in files:
        have = find(f["name"], f.get("size"))
        if have:
            out.append({"name": f["name"], "path": have, "size": os.path.getsize(have), "ok": True})
            continue
        open_url(f"https://drive.usercontent.google.com/download?id={f['id']}&export=download&confirm=t")
        time.sleep(1.5)  # browsers may block many downloads fired at once
        out.append({"name": f["name"], "path": None, "size": f.get("size"), "ok": False})
    deadline = time.time() + 90
    while time.time() < deadline and not all(o["ok"] for o in out):
        time.sleep(2)
        for o, f in zip(out, files):
            if not o["ok"]:
                p = find(f["name"], f.get("size"))
                if p:
                    o.update(path=p, ok=True, size=os.path.getsize(p))
    print(json.dumps(out, indent=1))
    if not all(o["ok"] for o in out):
        print("Some files didn't arrive. Ask the buyer to check the browser (a 'download multiple files' "
              "prompt, or a Google sign-in page) and run again.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
