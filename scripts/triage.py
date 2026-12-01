#!/usr/bin/env python3
"""Account triage for one EB client: account tier, ads to suggest turning off, and the next ClickUp column.

Input JSON (Claude writes it from ads_get_ad_entities, last_7d, level=ad, ACTIVE ads only):
{
  "venue": "Sans Souci Ballroom",
  "today": "2026-11-19",                    # buyer's local date (ClickUp clickup_get_user current_time)
  "card_status": "red - monday",            # current ClickUp column
  "ads": [
    {"id": "1202...", "name": "V2 Ad 9", "spend": 41.2, "leads": 3, "created_time": "2026-10-30"}
  ]
}
Usage: python3 triage.py triage.json      (prints a markdown summary + a JSON block)
"""
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "..", "config.json")))
T, R, CU = CFG["tiers"], CFG["ad_cut_rules"], CFG["clickup"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def tier_of(spend, leads):
    if leads >= T["min_leads_for_tier"]:
        cpl = spend / leads
        if cpl <= T["green_max_cpl"]:
            return "green", cpl
        if cpl <= T["yellow_max_cpl"]:
            return "yellow", cpl
        return "red", cpl
    # Too few leads to trust CPL: judge on spend against the red line.
    cpl = spend / leads if leads else None
    if leads == 0 and spend >= T["red_above_cpl"]:
        return "red", cpl
    if cpl is not None and cpl > T["red_above_cpl"]:
        return "red", cpl
    if cpl is not None and cpl > T["green_max_cpl"]:
        return "yellow", cpl
    return ("green" if cpl is not None else "yellow"), cpl


def tier_from_status(status):
    for t in ("red", "yellow", "green"):
        if status in CU["statuses"][t]:
            return t
    return None


def main():
    d = json.load(open(sys.argv[1]))
    today = dt.date.fromisoformat(d["today"])
    wd = DAYS[today.weekday()]
    ads = d["ads"]
    total_spend = sum(a["spend"] for a in ads)
    total_leads = sum(a["leads"] for a in ads)
    tier, cpl = tier_of(total_spend, total_leads)

    rows, cut = [], []
    for a in ads:
        a_cpl = a["spend"] / a["leads"] if a["leads"] else None
        days = (today - dt.date.fromisoformat(a["created_time"][:10])).days if a.get("created_time") else 99
        share = a["spend"] / total_spend if total_spend else 0
        why = None
        if a["leads"] >= 1 and a_cpl > T["red_above_cpl"]:
            why = f"CPL ${a_cpl:.2f} is in the red tier (> ${T['red_above_cpl']:.0f})"
        elif a["leads"] == 0 and a["spend"] >= R["spent_without_lead_multiple"] * T["red_above_cpl"]:
            why = f"spent ${a['spend']:.2f} with 0 leads"
        elif a["leads"] == 0 and share < R["low_delivery_share"] and days >= R["min_days_live"]:
            why = f"Meta isn't delivering it ({share:.0%} of spend after {days} days)"
        rows.append((a["name"], a["spend"], a["leads"], a_cpl, share, why))
        if why:
            cut.append({"id": a["id"], "name": a["name"], "reason": why})

    keep = len(ads) - len(cut)
    full_refresh = keep == 0 and len(ads) > 0

    status = d["card_status"]
    cur_tier = tier_from_status(status)
    if status == CU["statuses"]["new"]:
        next_col = status
        move_note = "New client card: stays in 'new client - week 1 & 2' until its first 2 weeks are up, then goes to the tier column below."
        tier_col = CU["tier_entry_column"][tier][wd if wd in ("Mon", "Tue", "Wed", "Thu", "Fri") else "Fri"]
        move_note += f" Tier column when it graduates: '{tier_col}'."
    elif cur_tier == tier or cur_tier is None:
        next_col = CU["next_column"].get(status, status)
        move_note = f"Tier unchanged ({tier}): next scheduled column."
    else:
        next_col = CU["tier_entry_column"][tier][wd if wd in ("Mon", "Tue", "Wed", "Thu", "Fri") else "Fri"]
        move_note = f"Tier changed {cur_tier} -> {tier}: move to the new tier's next check day."

    print(f"## {d['venue']} triage, last 7 days")
    cpl_txt = f"${cpl:.2f}" if cpl is not None else "n/a (0 leads)"
    print(f"Spend ${total_spend:.2f} · Leads {total_leads} · CPL {cpl_txt} · Tier **{tier}**\n")
    print("| Ad | Spend | Leads | CPL | Share | Suggestion |")
    print("|---|---|---|---|---|---|")
    for n, s, l, c, sh, why in sorted(rows, key=lambda r: -r[1]):
        print(f"| {n} | ${s:.2f} | {l} | {'$%.2f' % c if c else '-'} | {sh:.0%} | {'Turn off: ' + why if why else 'Keep'} |")
    print()
    if full_refresh:
        print("**Nothing worth keeping: full refresh (turn everything off, launch new creatives).**\n")
    print(f"ClickUp: '{status}' -> '{next_col}'. {move_note}\n")
    print("```json")
    print(json.dumps({
        "tier": tier, "cpl_7d": round(cpl, 2) if cpl is not None else None,
        "spend_7d": round(total_spend, 2), "leads_7d": total_leads,
        "turn_off": cut, "full_refresh": full_refresh,
        "card_from": status, "card_to": next_col,
    }, indent=2))
    print("```")


if __name__ == "__main__":
    main()
