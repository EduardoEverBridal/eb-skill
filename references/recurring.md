# Recurring client optimization

Run for one account. `S`, `PY`, `OUT` (only the 3 approval images) and `WORK` (everything else) are
defined in SKILL.md.

**Work in rounds.** Each step below lists calls that don't depend on each other: send them together in
ONE message (parallel tool calls), never one at a time. A whole refresh is about 8 rounds.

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

## 0. What we already know about this venue

`$PY $S/scripts/venue.py show "<Venue>"` prints the venue's saved facts (ClickUp card, ad account,
campaign + ad set ids, Page / Instagram ids, brochure URL, map pin, Drive folder + sheet ids, notes), or
`NO_VENUE_FILE` on a first visit.
- Use every saved id directly: don't search ClickUp, don't walk Drive folders, don't re-read a live
  creative for the Page / Instagram ids. Read its `notes` first: they hold this venue's quirks.
- A saved id that fails (not found, wrong venue) is stale: look it up the normal way, and save the new
  value at the end. Never cache numbers (CPL, spend, which ads are live, which creatives are unlaunched):
  those are read fresh every time.
- At the end of the run (step 9) save whatever you learned: write the JSON to `WORK/venue.json` and
  `$PY $S/scripts/venue.py save "<Venue>" "WORK/venue.json"` (it merges; shape in the script's header).

## 1-2. Card + last 7 days (one round)

From the venue's row in `today.json`: Meta ad account (`meta_account`), CSR, 7-day CPL, ad age. Then, in
one round:
- `clickup_get_task` on the card (id from the venue file; else `dashboard.py clickup-map WORK/cu-map.json`
  once per day, else search list `901416121155` by venue name; two close matches or none = ask the buyer)
  and `clickup_get_task_comments` (last 3 Activity comments: last actions, open follow-ups).
  From `markdown_description`: the Drive folder link, **Special Notes** (client rules), and the `act=`
  number as a cross-check only (the dashboard's account wins if they differ).
- `ads_get_ad_entities`, account id, `date_preset: last_7d`, three calls:
  - level `campaign`, filter `effective_status IN [ACTIVE]`, fields `name, daily_budget, amount_spent, lead, cost_per_lead`.
    Shared account (many venues): keep only this venue's campaign (name match).
  - level `adset`: `name, targeting, effective_status`.
  - level `ad`, ACTIVE: `name, amount_spent, lead, created_time, creative_id`.
  (With a venue file, filter adset/ad by the saved campaign id. Without one, pull the campaign first.)
- `clickup_get_user` (today's date for the triage).

**Several active campaigns for one venue** (e.g. Sans Souci: Weddings, Quinces, Events): triage each
campaign on its own, and use its event-type Playbook folder and its headline tab for steps 4-5. The
ClickUp log (step 9) covers them all in one comment, with the account CPL.
**Ad sets:** flag any Demo + Interest ad set (targeting has `flexible_spec` / interests): it gets turned
off, the Broad one stays. If the Broad one is the paused one and Demo + Interest is the only one running,
don't decide: tell the buyer and ask which ad set the new ads go in.
Verify field names with `ads_get_field_context` the first time. The lead metric is `lead` (website
Lead); if the client converts on a custom conversion (Special Notes say so), use that instead.

## 3. Triage

Write `WORK/triage.json` (`venue`, `today`, `card_status`, `ads` with id/name/spend/leads/created_time)
and run:
```bash
$PY $S/scripts/triage.py "WORK/triage.json"
```
Show the buyer the table: account tier, CPL, which ads to turn off and why, full refresh or not, and the
card move. Ask: "Turn these off and build N new ads?" Also mention the days since the newest ad
(`created_time`): 30+ days means the account needs fresh creatives even if the numbers are fine.

If the buyer says no changes: skip to step 9 with comment "Account checked. No actions taken: <reason>.".

## 4-5. Creatives, copy and headline (one round)

In one round (rules in `references/drive.md`):
- `search_files` on the batch folder(s) (ids from the venue file; first visit: one
  `'<playbook id>' in ancestors` search shows the whole tree) to list what's unlaunched now.
- `read_file_content` on the Element Selection sheet (approved headlines, bodies, creatives).
- `ads_get_creatives` on the best live ad's creative_id (its body and headline, in case copy is reused;
  first visit: also `page_id`, `instagram_user_id`, destination URL, CTA).

Then choose: the batch (use up a confirmed batch before a newer one), **3** unlaunched creatives (fewer
if replacing fewer ads), an approved primary text and an approved headline. A copy swap isn't required
every time: if the live ads' copy is approved and the buyer doesn't want a swap, reuse the live body and
headline. Confirm the pick with the buyer. Nothing moves in Drive until approval (step 8), so an
unapproved creative never lands in `Launched`.
Format the primary text: blank line between paragraphs, emoji-bullet lines stay together, the
"pricing link" placeholder removed and the brochure URL on its own last line. Respect Special Notes.
Save it as `WORK/body.txt` (the approval kit checks the ads against it).

## 6. Build in Meta (drafts), 5 rounds

Per `references/meta.md`. Each round = the same call for every creative, sent together:
1. `copy_file` each creative into the staging folder.
2. `ads_creative_upload_media` each from its `lh3.googleusercontent.com` link (image hashes).
3. `trash_file` each copy + `ads_create_creative` each.
4. `ads_create_ad` each (ad name = file name, in the Broad ad set). In each reply check `active_errors`
   is empty and every entry of `creative_features_spec` is `OPT_OUT` (that IS the AI-enhancements check;
   fix anything that isn't before going on).
5. `ads_get_ad_preview` each (`ad_id`, `ad_format: MOBILE_FEED_STANDARD`). You only need the calls to
   have happened: the approval kit picks the links up by ad id. Don't copy the links anywhere.
   Same round: one `ads_get_creatives` for all the new creative ids with `fields: [name, page_id,
   instagram_user_id, link_url, url_tags, call_to_action_type]` (the preview can't show these): link =
   the brochure URL, `url_tags` = `config.json > utm_url_tags`, Page and Instagram set.
   Add to this round any agreed pauses (`ads_update_entity` status PAUSED on the ads, and on a
   Demo + Interest ad set that's being turned off). These are drafts too until published.

## 7. Approval kit

Write `WORK/manifest.json` (small: ids, not links):
```json
{"venue": "...", "out_dir": "OUT", "work_dir": "WORK",
 "channel": "#01-facebook-approval-recurring-client", "tags": ["<CSR name from the dashboard>"],
 "url": "<brochure URL>", "page": "<Facebook Page name>", "body_file": "body.txt",
 "ads": [{"name": "2026_V2_Ad9", "ad_id": "...", "headline": "<its headline>", "copy": true}],
 "map": {"act": "<account id>", "adset_id": "<ad set id>", "lat": 0, "lng": 0, "radius_mi": 50}}
```
- `"copy": true` on one ad per different primary text (all ads share one copy: just the first). An ad
  with its own text carries its own `"body_file"`.
- `map` lat/lng/radius = the ad set's `targeting.geo_locations.custom_locations[0]` from step 2 (always
  from the fresh pull, so a targeting change makes a new map); if it targets cities/regions instead, use
  `"address": "<venue address>"` in place of lat/lng.
```bash
$PY $S/scripts/approval_kit.py "WORK/manifest.json"
```
Don't pipe its output through `tail` / `head`. It saves `merged.png`, `copy.png` and `map.png` to OUT,
opens the folder, and prints:
- **WHAT EACH AD SAYS**: page, headline, button and whether the copy matches `body.txt`, read off Meta's
  own preview, then the primary text as it shows. `CHECK: all ads say what the manifest expects` = good.
  Any `MISMATCH`: fix the ad (or the manifest, if that was wrong) and run again. Read the printed
  primary text once for line breaks and the link.
- **map line**: "Ads Manager" (fresh, or reused when the pin and radius haven't changed), or "DRAWN" with
  the reason (it already retried). DRAWN and not NOT_SIGNED_IN: run
  `$PY $S/scripts/meta_map.py shot --act <act> --adset <adset> --out "OUT/map.png"` once more.
  NOT_SIGNED_IN: setup.md step 4.
- `NEED_PREVIEW_URL: <ads>` (exit 4): it couldn't find those previews in the session log. Add
  `"preview_url"` (from the `ads_get_ad_preview` reply) to those ads in the manifest and run again.

Open `merged.png` once to see that the pictures are the right creatives, one panel per ad. Don't open
`copy.png` or `map.png`: the text check and the map line already cover them.
Then send the short message from SKILL.md ("Message after the drafts are built").

Stop here until the buyer says the CSR approved (or asks for changes: make them, regenerate the kit).

## 8. After approval: publish + Drive housekeeping (one round after the publish)

1. `ads_activate_entity` on the campaign with `object_ids` = the new ads + the paused objects (exactly
   these, nothing else).
2. Then together: `ads_get_ad_entities` to confirm (new ads ACTIVE, cut ads PAUSED), the Drive moves
   (each launched creative into the batch's `Launched` folder; create it first if missing; rename the
   batch folder `[APPROVED] <name>` if it isn't yet, `references/drive.md`), and all of step 9.

## 9. Log in ClickUp (`references/clickup.md`), same round

1. `04 - Current CPL` = the 7-day CPL from step 2 (number only).
2. `01 - Daily budget` if the campaign budget changed.
3. Activity comment, SOP format, naming every ad you touched:
   `Account checked. Turned off V1 Ad 2 and V1 Ad 4 (CPL above red tier). Launched V2 Ad 7, V2 Ad 8, V2 Ad 9 after CSR approval. No further actions needed.`
4. Move the card to `card_to` from the triage JSON (or the tier column if the buyer overrides).
5. If a new creative batch or playbook is needed: say so in the comment AND tell the buyer to open the
   Slack ticket (both are required by the SOP).
6. Remind the buyer to tick **Used** in the Element Selection sheet for the creatives, headline and body
   that went live (the connector can't edit the sheet).

Write `WORK/log.md` with ids and what was logged, and save the venue file (step 0).
