# Recurring client optimization

Run for one account. `S`, `PY`, `OUT` (only the 3 approval images) and `WORK` (everything else) are
defined in SKILL.md.

## Which accounts (EB B2C Dashboard = source of truth)

The day's cluster = the buyer's venues on the dashboard (column Publicist / FB) in today's tier, by
7-day CPL: green <= $8, yellow $8-12, red > $12 (spending with 0 leads = red; no spend = "not spending",
worked with red). `$PY $S/scripts/dashboard.py today` builds it (`today.json`).

| Day | Cluster | When it's done, offer |
|---|---|---|
| Monday, Wednesday | Red (+ not spending) | Yellow |
| Tuesday, Thursday | Yellow | Any remaining Red or Green |
| Friday | Green | Any remaining Red or Yellow |

The ClickUp board columns still get updated (step 9), but they don't decide the day's list.
A dashboard row marked ⚑ refresh (ad age 30+ days) needs new creatives even if the numbers are fine.

## 1. Card

From the venue's row in `today.json`: Meta ad account (`meta_account`), CSR, 7-day CPL, ad age.
Find the ClickUp card: `$PY $S/scripts/dashboard.py clickup-map WORK/cu-map.json` once per day (venues the
dashboard already linked), else search list `901416121155` by venue name (`clickup_filter_tasks` /
`clickup_search`); two close matches or none = ask the buyer.
`clickup_get_task` on the card. From `markdown_description` take:
- **Ad account id**: `meta_account` from the dashboard (cross-check the `act=` number in the card's link).
- **Drive folder**: the `drive.google.com/drive/folders/<id>` link.
- **Special Notes** (any text in the description or comments marked as notes): client rules.
Read the last 3 Activity comments too (`clickup_get_task_comments`): last actions, open follow-ups.

## 2. Pull the last 7 days

`ads_get_ad_entities`, account id, `date_preset: last_7d`:
- level `campaign`, filter `effective_status IN [ACTIVE]`, fields `name, daily_budget, amount_spent, lead, cost_per_lead`.
  If the account is shared (many venues), keep only this venue's campaign (name match).
  **Several active campaigns for one venue** (e.g. Sans Souci: Weddings, Quinces, Events): triage each
  campaign on its own (steps 2-3 per campaign), and use its event-type Playbook folder and its headline
  tab for steps 4-5. The ClickUp log (step 9) covers them all in one comment, with the account CPL.
- level `adset` for that campaign: `name, targeting, effective_status`. Flag any Demo + Interest ad set
  (targeting has `flexible_spec` / interests): it gets turned off, the Broad one stays.
- level `ad` for that campaign, ACTIVE: `name, amount_spent, lead, created_time, creative_id`.
Verify field names with `ads_get_field_context` the first time. The lead metric is `lead`
(website Lead); if the client converts on a custom conversion (Special Notes say so), use that instead.

## 3. Triage

Write `WORK/triage.json` (`venue`, `today` from `clickup_get_user`, `card_status`, `ads` with
id/name/spend/leads/created_time) and run:
```bash
$PY $S/scripts/triage.py "WORK/triage.json"
```
Show the buyer the table: account tier, CPL, which ads to turn off and why, full refresh or not, and the
card move. Ask: "Turn these off and build N new ads?" Also mention the days since the newest ad
(`created_time`): 30+ days means the account needs fresh creatives even if the numbers are fine.

If the buyer says no changes: skip to step 9 with comment "Account checked. No actions taken: <reason>.".

## 4. Pick creatives (Drive)

Follow `references/drive.md`: choose the batch (use up a confirmed batch before a newer one), pick
**3** unlaunched creatives (fewer if replacing fewer ads), confirm the pick with the buyer.
Do not move anything yet: the Drive moves happen after approval (step 8) so an unapproved creative
never lands in `Launched`.

## 5. Pick copy and headline

From the client's Element Selection sheet (`references/drive.md`): an approved primary text (Body tab,
skip unapproved) and an approved headline. A copy swap isn't required every time: if the live ads'
copy is approved and the buyer doesn't want a swap, reuse the live creative's body and headline
(`ads_get_creatives` on a live ad's creative_id).
Format the primary text: blank line between paragraphs, emoji-bullet lines stay together, the
"pricing link" placeholder removed and the brochure URL on its own last line. Respect Special Notes.

## 6. Build in Meta (drafts)

Per `references/meta.md`:
1. Upload the creatives and get image hashes: copy each one into the staging folder, Meta fetches it
   from the `lh3.googleusercontent.com` link, trash the copy (meta.md > Upload).
2. Read one live ad in the same ad set (`ads_get_creatives` on its creative_id) for `page_id`,
   `instagram_user_id`, destination URL and CTA. Reuse the destination URL unless the brochure changed.
3. Pause the agreed ads and any Demo + Interest ad set (`ads_update_entity` status PAUSED). These are
   drafts too until published.
4. Create one creative + one ad per image, ad name = file name, in the Broad ad set.
5. Check `active_errors` on every new draft and fix them.

## 7. Approval kit

For each new ad call `ads_get_ad_preview` (`ad_id`, `ad_format: MOBILE_FEED_STANDARD`) and take its
`preview_url`. Check `additional_info.advantage_plus_creative_defaults` in the reply: if anything is
listed as ON, turn it off before going further. Then write `WORK/manifest.json`:
```json
{"venue": "...", "out_dir": "OUT", "work_dir": "WORK",
 "channel": "#01-facebook-approval-recurring-client", "tags": "@<CSR name>", "url": "<brochure URL>",
 "ads": [{"name": "V2 Ad 9", "preview_url": "...", "copy": true}],
 "map": {"act": "<account id>", "adset_id": "<Broad ad set id>", "lat": 0, "lng": 0, "radius_mi": 50}}
```
- `"copy": true` on one ad per different primary text (all ads share one copy: just the first).
- `map` lat/lng/radius = the Broad ad set's `targeting.geo_locations.custom_locations[0]`; if it targets
  cities/regions instead, use `"address": "<venue address>"` in place of lat/lng.
- CSR = the venue's `csr` in the dashboard's `today.json`.
```bash
$PY $S/scripts/approval_kit.py "WORK/manifest.json"
```
It saves `merged.png`, `copy.png` (Meta's preview with See more expanded) and `map.png` to OUT and opens
the folder. The map line in its output says which map it made: "Ads Manager" (the real one) or "DRAWN"
with the reason in brackets (it already retried once). Don't pipe its output through `tail`: the reason
lines come first. If it says DRAWN and the reason isn't NOT_SIGNED_IN, run
`$PY $S/scripts/meta_map.py shot --act <act> --adset <adset> --out "OUT/map.png"` once more; if it's
NOT_SIGNED_IN, see setup.md step 4. Look at `merged.png` and `copy.png` yourself: one panel per new ad, full copy readable, right
link. Then send the short message from SKILL.md ("Message after the drafts are built").

Stop here until the buyer says the CSR approved (or asks for changes: make them, regenerate the kit).

## 8. After approval: publish + Drive housekeeping

1. `ads_activate_entity` on the campaign with `object_ids` = the new ads + the paused objects (exactly
   these, nothing else). Re-read with `ads_get_ad_entities` to confirm: new ads ACTIVE, cut ads PAUSED.
2. Drive: move the launched creatives into the batch's `Launched` folder (create it if missing) and
   rename the batch folder `[APPROVED] <name>` if it isn't yet (`references/drive.md`).

## 9. Log in ClickUp (`references/clickup.md`)

1. `04 - Current CPL` = the 7-day CPL from step 2 (number only).
2. `01 - Daily budget` if the campaign budget changed.
3. Activity comment, SOP format, naming every ad you touched:
   `Account checked. Turned off V1 Ad 2 and V1 Ad 4 (CPL above red tier). Launched V2 Ad 7, V2 Ad 8, V2 Ad 9 after CSR approval. No further actions needed.`
4. Move the card to `card_to` from the triage JSON (or the tier column if the buyer overrides).
5. If a new creative batch or playbook is needed: say so in the comment AND tell the buyer to open the
   Slack ticket (both are required by the SOP).
6. Remind the buyer to tick **Used** in the Element Selection sheet for the creatives, headline and body
   that went live (the connector can't edit the sheet).

Write `WORK/log.md` with ids and what was logged.
