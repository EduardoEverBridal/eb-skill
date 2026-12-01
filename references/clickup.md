# ClickUp: Meta Dashboard board

Board = space "META Dashboard", list `901416121155`. Columns are task **statuses**; moving a card =
`clickup_update_task` with `status`. IDs and column rules are in `config.json > clickup`.

Before any relative date ("today"), call `clickup_get_user` and use its `current_time`.

## Read a card

`clickup_get_task`: `markdown_description` holds the Ads Manager link (`act=<ad account id>`) and the
Drive Folder link. `clickup_get_task_comments` for recent activity.

## Log a check (every time an account is checked, SOP order)

1. **Current CPL**: `clickup_update_task` `custom_fields: [{"id": "55a658be-66e4-4b2a-ae7b-dff552f3bcee", "value": "12.40"}]`
   (`04 - Current CPL`, currency, 7-day CPL, number as string). 0 leads: leave the value and say
   "0 leads in 7 days ($X spent)" in the comment.
2. **Daily budget** if it changed: field `86542ed5-3b62-4bc0-bc3f-f22fd1804315` (`01 - Daily budget`).
3. **Activity comment**: `clickup_create_task_comment`. Format:
   `Account checked. [Action taken] due to [reason]. [Follow-up required / No further actions needed.]`
   Name every ad you changed. Examples:
   - `Account checked. Ad V1 Ad 3 turned off due to underperformance. No further actions needed.`
   - `Account checked. No actions taken: account gaining traction, observing. CPL trending down.`
   - `Account checked. New playbook requested: running low on creatives. Ticket opened in Slack.`
   A needed action in the comment never replaces the Slack ticket; remind the buyer to open it.
4. **Move the card**: status = `card_to` from `scripts/triage.py`. Rules (config `next_column`,
   `tier_entry_column`):
   - same tier: red-monday <-> red-wednesday, yellow-tuesday <-> yellow-thursday,
     green-friday (0) <-> green-friday (1)
   - tier changed: move right away to the new tier's next check day (don't wait for the week to end).
     Moving into green from another tier: always `green - friday (1)`.
   - `new client - week 1 & 2`: stays there for the first 2 weeks, then goes to its tier column
   Show the buyer the move before doing it; they can override.

## New card (launches)

The SOP duplicates the "New Account Template" card. The API can't duplicate, so:
1. Find the template: `clickup_search` "New Account Template" in list `901416121155`, read its
   description to copy its layout.
2. `clickup_create_task` in list `901416121155`: name = venue name, status
   `new client - week 1 & 2`, assignee = me, `markdown_description` in the template's layout with
   `[Account Link](<Ads Manager campaign-level URL with Last 7 Days>)` and
   `[Drive Folder](<[APPROVED] creatives folder URL>)`.
   Campaign-level URL: `https://adsmanager.facebook.com/adsmanager/manage/campaigns?act=<acct>&selected_campaign_ids=<campaign id>&date=last_7d`
   (if the buyer prefers the exact URL from their browser, use theirs).
3. Fields: `01 - Daily budget` (campaign daily budget), `02 - Ad Account` (account id).
4. After publishing: comment `Account launched today.` The buyer drags the card to the top of the
   column (ordering inside a column isn't exposed in the API).
