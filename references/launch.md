# New client launch

From the ready-to-launch notice to the #06 announcement. `S`, `PY`, `OUT` (only the 3 approval images)
and `WORK` (everything else) are defined in SKILL.md.

## 1. Pick up the launch

The buyer gives you the client's ClickUp **Launch task** link (from the EB Chaser notice or the CSR's
message in #04-facebook-set-up). `clickup_get_task` on it, then its subtasks (`clickup_filter_tasks`
with the task as parent, or `clickup_get_task` with subtasks). Collect:
- daily budget, website, **brochure page URL**, venue address, client preferences (e.g. no emojis)
- links: brochure, Element Selection sheet, creatives folder, Playbook folder
- the CSR's name
Ask the buyer to paste any extra notes from the Slack thread. Message the CSR only for what is missing.

**Brochure URL missing:** tell the buyer to ask the CSR in the #04 thread. Meanwhile find the venue's
site, the pricing/brochure page (often "Wedding Pricing"), and propose that URL for the buyer to confirm.

## 2. Access check

- `ads_get_ad_accounts` (page through all) and find the client's account by name. Not there: the buyer
  must add it (Business Settings > Ad Accounts > Add, assign themselves full access, confirm with
  Google Authenticator). You can't do this step.
- `ads_get_ad_account_pages` + `ads_get_ig_accounts` for the account: find the client's Page and
  Instagram. Page missing: buyer asks the Head of Ads for access.
- Pixel / dataset for the Lead event: `ads_get_datasets` on the account. None or no Lead events: stop
  and flag it (tracking setup is a separate job, see the cortana-venue-setup skill).
- Dashboard token: ask the buyer whether the venue already exists in the dashboard. If yes, they get the
  token from the Head of Ads and it goes in the campaign name. If not, name it without the token for now.
  Token format seen live: `[EBV-76CKBTV]` at the start of the campaign name
  (e.g. `[EBV-76CKBTV] SansSouciBallroom_Weddings_August20th2026`). Copy the exact naming the Head of
  Ads gives you; don't invent one.

## 3. Geo

```bash
$PY $S/scripts/targeting_map.py --address "<address from the website footer>" --geocode-only
```
Show the buyer the resolved place name and coordinates and confirm the pin is the venue (not just the
town center). City for the ad set name = the venue's town, not its street.

## 4. Build campaign + ad set (drafts)

Settings from `config.json > launch_defaults`:
- Campaign: objective Leads (`OUTCOME_LEADS`), name = venue name (+ token when known), **CBO** with the
  daily budget from the subtasks, 1 ad set. No special ad category.
- Ad set: conversion location **Website**, optimization = the account's pixel **Lead** event,
  location = `custom_locations` with the venue's lat/lng, radius 50, distance_unit mile (do not add the
  United States as a country, and do not send `location_types`), age 18-65, no interests.
  Name `Broad | <City> 50mi | 18-65+` with straight vertical bars and a space on each side.
Use `ads_create_campaign` / `ads_create_ad_set` (read their schemas first). Check `active_errors`.

## 5. Creatives + copy

- Drive (`references/drive.md`): open the creatives folder, pick **3 to 5** creatives with the buyer.
- Copy: an approved primary text from the Playbook / Element Selection Body tab, an approved headline.
  Remove the "pricing link" placeholder, brochure URL on its own last line, paragraph spacing.
  Check the onboarding notes for preferences (emojis, words to avoid).

## 6. Ads (drafts)

Per `references/meta.md`: upload, one creative + ad per image, identity = the client's Page and
Instagram, ad name = file name, Original crop, AI enhancements off, CTA Learn More or See Details,
destination = brochure URL, URL parameters = `config.json > utm_url_tags`.

## 7. Approval kit

Same as recurring step 7 (manifest by `ad_id`, text check, one look at merged.png) with
`"channel": "#05-facebook-approval"` and `"tags": ["<CSR>", "Val", "Danielle"]`. `map` = act + the new ad set id + the lat/lng from step 3. The folder opens by itself; send the
short message from SKILL.md (main message "Preview <Venue> for approval", thread: copy.png, map.png).
If the buyer says "send it", `slack_post.py post` posts it in #05-facebook-approval with all three tags
(names as the dashboard / SOP write them; `config.json > slack.member_names` turns them into Slack names).
At the end, save the venue file (`venue.py save`, recurring step 0) so the first recurring visit starts
with every id already known.

## 8. While waiting: ClickUp card (`references/clickup.md` > New card)

Create the client's Meta Dashboard card in `new client - week 1 & 2`, assignee = the buyer, description
with Account Link (campaign level, Last 7 Days) and Drive Link (the creatives folder, which becomes
`[APPROVED]`), `01 - Daily budget`, comment `Account launched today.` Do this now but post the comment
only after the publish in step 10 (if approval slips a day, the comment date must match the real launch).

## 9. While waiting: #06 announcement draft

Write the announcement into `WORK/launch-announcement.md` and show it to the buyer once, in a code block. The buyer copies
the latest launch message in #06 (without its tags) as the template; fill:

| Field | Value |
|---|---|
| Venue | venue name |
| Campaign name | exact campaign name from Ads Manager |
| ClickUp card | Created |
| Date | launch date |
| Ad account | full ad account name as Meta shows it (e.g. `The Lodge at Lake Martin - EB - Client CC`) |

Tags: Val, David, the client's CSR, Danielle. Image = the same `merged.png`.

## 10. After approval

1. `ads_activate_entity` on the campaign (campaign + ad set + ads). Re-read: everything ACTIVE.
2. Drive: create `Launched` in the batch, move the launched creatives in, rename the batch folder
   `[APPROVED] <name>`.
3. ClickUp: post `Account launched today.`, drag the card to the top of `new client - week 1 & 2`
   (ClickUp's API can't reorder inside a column; tell the buyer to drag it up).
4. Tell the buyer to send the #06 message and to confirm in the #04 thread:
   `Account added to ClickUp dashboard. ✅`
5. When the Head of Ads sends the dashboard token: rename the campaign (`ads_update_entity`, then
   publish that one change).

Write `WORK/log.md`: campaign / ad set / ad ids, hashes, card link.
