#!/usr/bin/env python3
"""What the skill already knows about a venue, so each visit doesn't look it all up again.

One small file per venue in ~/.eb-meta-ads/venues/ (this computer only). It holds the things that
almost never change: ids, links, the map pin. Never numbers that move (CPL, spend, which ads are live).

  venue.py show "Trigg Banquet Center"          print the file, or NO_VENUE_FILE
  venue.py save "Trigg Banquet Center" FILE     merge FILE (JSON; "-" = stdin) into it
  venue.py forget "Trigg Banquet Center" [key]  drop the file, or one top-level key that proved stale
  venue.py list

Shape (every key optional; add what you learned, leave out what you didn't):
{
  "clickup_task_id": "86ba6bqt1",
  "meta_account": "531457635594619",
  "csr": "Wendy",
  "brochure_url": "https://venue.com/weddings",
  "page_id": "...", "instagram_user_id": "...", "cta": "LEARN_MORE",
  "campaigns": [{"id": "...", "name": "...", "event_type": "Weddings", "adset_id": "...", "adset_name": "..."}],
  "map": {"lat": 38.8, "lng": -90.6, "radius_mi": 50},
  "drive": {"playbook_folder_id": "...", "element_selection_sheet_id": "...", "playbook_doc_id": "...",
            "batches": [{"id": "...", "name": "v3", "launched_folder_id": "..."}]},
  "notes": ["anything odd worth knowing next time, one line each"]
}
"""
import json
import os
import re
import sys
import time

DIR = os.path.join(os.environ.get("EB_META_ADS_HOME") or os.path.join(os.path.expanduser("~"), ".eb-meta-ads"), "venues")


def path(venue):
    slug = re.sub(r"[^a-z0-9]+", "-", venue.lower()).strip("-")
    return os.path.join(DIR, slug + ".json")


def merge(old, new):
    """New values win. Dicts merge key by key. Lists of objects merge by "id"; "notes" keeps both."""
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(old.get(k), dict):
            merge(old[k], v)
        elif isinstance(v, list) and isinstance(old.get(k), list):
            if v and all(isinstance(x, dict) and "id" in x for x in v):
                by_id = {x.get("id"): x for x in old[k] if isinstance(x, dict)}
                for x in v:
                    by_id[x["id"]] = {**by_id.get(x["id"], {}), **x}
                old[k] = list(by_id.values())
            elif k == "notes":
                old[k] = old[k] + [x for x in v if x not in old[k]]
            else:
                old[k] = v
        else:
            old[k] = v
    return old


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("show", "save", "forget", "list"):
        print(__doc__)
        return 1
    if a[0] == "list":
        for f in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else []:
            d = json.load(open(os.path.join(DIR, f), encoding="utf-8"))
            print(f"{d.get('venue', f)}  (saved {d.get('updated', '?')})")
        return 0
    if len(a) < 2:
        print(__doc__)
        return 1
    p = path(a[1])
    if a[0] == "show":
        if not os.path.exists(p):
            print("NO_VENUE_FILE")
            return 0
        print(json.dumps(json.load(open(p, encoding="utf-8")), ensure_ascii=False, separators=(",", ":")))
        return 0
    if a[0] == "forget":
        if not os.path.exists(p):
            print("NO_VENUE_FILE")
            return 0
        if len(a) > 2:
            d = json.load(open(p, encoding="utf-8"))
            d.pop(a[2], None)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"forgot {a[2]}")
        else:
            os.remove(p)
            print("forgot the venue file")
        return 0
    # save
    if len(a) < 3:
        print("save needs a JSON file (or - for stdin)")
        return 1
    new = json.load(sys.stdin if a[2] == "-" else open(os.path.expanduser(a[2]), encoding="utf-8"))
    old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    d = merge(old, new)
    d["venue"] = a[1]
    d["updated"] = time.strftime("%Y-%m-%d")
    os.makedirs(DIR, exist_ok=True)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"saved {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
