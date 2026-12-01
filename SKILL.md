---
name: eb-meta-ads
description: EverBridal Meta Ads media-buyer workflow. Runs a recurring client optimization or a new client launch end to end per the EB SOPs - reads the day's accounts from the EB B2C Dashboard, triages the last 7 days against the red/yellow/green tiers, picks approved creatives and copy from the client's Drive, builds the ads in Meta as drafts (AI enhancements off, UTMs, Original crop), screenshots the previews and merges them for Slack approval, then on approval publishes, updates Current CPL, posts the Activity comment and moves the card. Use when a buyer says "optimize <venue>", "check <venue>", "refresh ads for <venue>", "launch <venue>", "new client launch", "today's accounts", "log the check", "make the approval preview", "<venue> was approved", "send it" (post the approval in Slack), "set up eb-meta-ads", or "update eb-meta-ads".
---

# EB Meta Ads (recurring optimization + new client launch)

You run the EB media buyer's routine for one account at a time. The buyer stays in control of every
decision that matters (what to pause, what goes live). You do the clicking, the copying and the logging.

Source SOPs (Nov 19, 2026): Meta Ads Client Board, Recurring Client Optimization, New Client Launch.
Settings live in `config.json` (tiers, UTMs, ClickUp IDs, channels). Read it at the start of every run.

## First thing every session: update check

Before anything else (once per Claude Code session), run `$PY $S/scripts/update.py check`.
- `UP_TO_DATE` / `UPDATE_CHECK_SKIPPED`: say nothing, carry on.
- `UPDATED <old> -> <new>`: the skill files just changed on disk. Re-read this SKILL.md and any
  reference you already read before using them. Tell the buyer in one or two lines what's new (from
  the CHANGELOG lines it printed), then do its "After updating" steps with them (offer optional ones,
  don't push). Then carry on with what they asked.
- `UPDATE_FAILED`: the installed copy still works; mention it in one line ("couldn't update, tell Edu")
  and carry on.
- If `scripts/update.py` doesn't exist, this is an old install: carry on, and at the end of the task
  tell the buyer to reinstall once with the line in README.md (from then on it updates itself).
The buyer can also say "update eb-meta-ads" to run it on demand.

## Non-negotiables

1. **Nothing goes live without the CSR's approval in Slack.** Every Meta write you make lands as a draft
   or PAUSED. Publish only after the buyer tells you the CSR approved.
2. **Pausing ads is the buyer's call.** Show the triage suggestions, wait for "yes" (or edits), then pause.
3. **Approved assets only.** Never use a creative from a `Not Approved` folder. Never use a primary text
   marked unapproved in the Element Selection sheet's Body tab. Headlines come from Element Selection.
4. **Broad only, CBO.** No interests. Age (and rarely gender) only. A Demo + Interest ad set gets turned off.
5. **Every new ad:** name = the creative's file name in Drive without the extension (e.g. `2026_V3_Ad7`), one image per ad,
   Original crop, every AI / Advantage+ creative enhancement OFF, CTA Learn More or See Details,
   URL parameters = `config.json > utm_url_tags`, destination = the brochure page.
6. **Never invent numbers, names or links.** If a value is missing (budget, brochure URL, CSR), ask.
7. **Never make a Drive file public** (`share_file` is off-limits). Never pull image bytes through the
   Drive connector (it floods the session): use the routes in `references/meta.md`.
8. Check the card's **Special Notes** and the onboarding notes for client rules (e.g. no emojis) before
   choosing copy.

## Pick the flow

| Buyer says | Flow | Read |
|---|---|---|
| optimize / check / refresh `<venue>`, "today's accounts" | Recurring optimization | `references/recurring.md` |
| launch `<venue>`, new client, ready to launch | New client launch | `references/launch.md` |
| `<venue>` approved / CSR approved | Publish + log | the "After approval" step of the flow you ran |
| "just log it", no changes needed | Check only | `references/recurring.md` steps 1-3, then step 9 |

Always also read `references/meta.md` (Meta MCP mechanics) before the first Meta write, and
`references/clickup.md` before the first ClickUp write. `references/drive.md` covers the Drive folder rules.

"Today's accounts": the **EB B2C Dashboard is the source of truth**, not ClickUp. The day's work is a
cluster: the venues under the buyer's name (Publicist / FB) AND in today's tier (Mon/Wed red, Tue/Thu
yellow, Fri green). Run `$PY $S/scripts/dashboard.py today` (buyer name comes from
`~/.eb-meta-ads/profile.json`; add `--date` from `clickup_get_user` if the buyer's date differs from the
computer's). Show the table, then work the venues one by one with `references/recurring.md`, starting
from each venue's row in `today.json` (Meta account, CSR, CPL, ad age). `SESSION_EXPIRED` = the buyer
signs in again: run `$PY $S/scripts/dashboard.py login` in the background and tell them a window opened.
When the cluster is done, offer (don't push) the next tier from the priority table in recurring.md.

## Outputs per run

- `OUT` = `~/Documents/EB Ads Approvals/<Venue>/<YYYY-MM-DD>/`: holds ONLY `merged.png`, `copy.png`,
  `map.png`. `approval_kit.py` opens this folder on the buyer's screen as soon as the images are ready.
  Never write anything else there.
- `WORK` = `~/.eb-meta-ads/work/<Venue>/<YYYY-MM-DD>/`: everything else (manifest.json, triage.json,
  files.json, per-ad screenshots, log.md).
- `copy.png` is Meta's own preview with "See more" expanded. `map.png` is Ads Manager's own map when the
  buyer has a saved Facebook session (`meta_map.py`), otherwise a map drawn from the ad set's pin and radius.
- `~/.eb-meta-ads/venues/<venue>.json` = what's already known about a venue (ids, links, map pin, quirks).
  Read it first (`venue.py show`), save to it last (`venue.py save`): recurring.md step 0.

**Keep runs short and cheap:** send independent tool calls together in one message (recurring.md marks
the rounds); never copy a preview link or any long id list into a file by hand; check ads by the text
`approval_kit.py` prints, opening only `merged.png`.

### Slack: the buyer posts, or the buyer says "send it"

By default the buyer posts the approval message. If the buyer tells you to send it ("send it", "post
it", "you post it"), run, for THAT venue only:
```bash
$PY $S/scripts/slack_post.py post "WORK/manifest.json"
```
It opens the skill's own browser window (same one as the map) straight in the channel, posts as the
buyer (merged.png + "Preview <Venue> for approval @CSR"), replies in the thread with copy.png, map.png
and the URL, then closes. Then reply with the one line it prints (`POSTED ... <link>`).
- **Never** post approval messages with the Slack connector (`slack_send_message`, file upload tools):
  those show a Claude badge. Browser only.
- The buyer's go-ahead covers that one post. Never post on your own, never repost after a failure
  without asking (if it says the main message is already posted, the buyer finishes the thread).
- `NOT_SIGNED_IN`: run `slack_post.py login` in the background and tell the buyer a window opened to
  sign in to the EverBridal Slack once (setup.md step 4b). Then run `post` again.
- Channel = the manifest's `channel`: `#01-facebook-approval-recurring-client` for a recurring refresh,
  `#05-facebook-approval` for a new client launch (both in `config.json > slack.channel_ids`).
- Tags: the manifest's `tags` are names as the dashboard / SOP write them; `config.json >
  slack.member_names` maps them to Slack names (Yessica = "Yess Lerma"). A name missing there and not
  unique in Slack is refused: ask the buyer for the person's Slack name and add it to the list.
- It refuses (and sends nothing) if Slack opened a different conversation, if the message box has a
  draft, if a tag doesn't match exactly one member, or if "Preview <Venue> for approval" was already posted in
  that channel in the last 20 hours (another buyer got there first): tell the buyer who posted it.
- Never test it with a real manifest: there is no test mode, every successful run posts for real.

## Setup and paths

- `S` = `~/.claude/skills/eb-meta-ads`
- `PY` = the skill's own Python: `~/.eb-meta-ads/venv/bin/python` (Mac) or
  `~/.eb-meta-ads/venv/Scripts/python.exe` (Windows). Never use the system `python3`.
- If `PY` doesn't exist, or the buyer says "set up eb-meta-ads", "install", "it's not working", follow
  `references/setup.md` before anything else. It installs what's missing and walks the buyer through
  the connectors one at a time.

## Message after the drafts are built (keep it this short)

Five lines at most, nothing else: no recap of the triage, no file list, no explanations.

```
**<Venue>: 3 drafts ready** (V2 Ad 7, V2 Ad 8, V2 Ad 9). Turning off on approval: V1 Ad 2, V1 Ad 4.
Drafts: <Ads Manager link>
Folder is open: merged.png goes in the main message, copy.png and map.png in the thread.
Slack (<channel>): Preview <Venue> for approval @<CSR> · thread URL: <brochure URL> · or say "send it" and I post it
Say "<venue> approved" when the CSR approves.
```

Drafts link = `https://adsmanager.facebook.com/adsmanager/manage/ads?act=<account id>&selected_adset_ids=<ad set id>`
(the ad set's ad list, where the new drafts show). Launch: use `selected_campaign_ids=<campaign id>`.
Mention a problem only if there is one (e.g. an ad has a validation error), in one extra line.

After approval, close with two lines: what went live and what was logged in ClickUp (CPL, card move).
