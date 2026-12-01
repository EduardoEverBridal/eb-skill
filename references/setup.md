# First-run setup (walk the buyer through it)

The buyer may not be technical. One step at a time, short messages, tell them exactly what to click,
wait for "done" before the next step. Never ask them to type commands: you run them.

## 1. Local install

Check `~/.eb-meta-ads/venv/bin/python` (Mac) / `~/.eb-meta-ads/venv/Scripts/python.exe` (Windows).
Missing, or the buyer wants to update: run the installer yourself.
- Mac: `bash ~/.claude/skills/eb-meta-ads/install/install.sh`
  (if the skill isn't in `~/.claude/skills` yet: download
  https://github.com/EduardoLM0102/eb-meta-ads/archive/refs/heads/main.zip, unzip it in Downloads and
  run `~/Downloads/eb-meta-ads-main/install/install.sh`; Windows: `install\install.ps1` in the same folder)
- Windows: `powershell -ExecutionPolicy Bypass -File "$HOME\.claude\skills\eb-meta-ads\install\install.ps1"`
It ends with "All set." If it stops, show the buyer the last lines and tell them to send them to Edu.
Run it in the background with a long timeout: the browser download takes a few minutes.

## 2. Connectors (check each by calling it)

Connectors are added once at **claude.ai > Settings > Connectors** and then show up in Claude Code
(after a restart, or `/mcp` to check). Guide the buyer to add each missing one there.

| Connector | Check | Good when | If not |
|---|---|---|---|
| ClickUp | `clickup_get_user`, then `clickup_filter_tasks` list `901416121155` with assignee `me` | their name + their cards come back | Connect ClickUp with their EverBridal ClickUp login |
| Meta | `ads_get_ad_accounts` (page through) | EB client ad accounts are listed (names of venues from their cards) | Connect "Meta" with the Facebook profile that manages EB clients. Listed but `is_ads_mcp_enabled: false` = Meta hasn't rolled the connector to that account yet; tell Edu |
| Google Drive | open the Drive Folder link from one of their cards: `search_files` `parentId = '<folder id>'` | files come back | Connect Google Drive with the Google account that opens the Playbook folders. Folder still invisible: ask the Head of Ads for access |
| Slack (optional) | not needed: approval posts go through the browser window (step 4b), never the connector | | |

If a tool doesn't exist at all (not loaded / unknown tool), that connector isn't connected.

**Staging folder check:** `get_file_permissions` on `config.json > drive.staging_folder_id` must list an
entry with `type: anyone`. If the folder is gone or no longer public, tell Edu; until then creatives go
through the fallback (browser download), which needs the buyer's default browser signed in to their
EverBridal Google account.

## 3. EB B2C Dashboard (decides the day's accounts)

1. Tell the buyer a browser window will open and they sign in there with their EverBridal dashboard
   login (you never see the password). Run in the background:
   `$PY ~/.claude/skills/eb-meta-ads/scripts/dashboard.py login` (waits up to 5 minutes, closes itself).
2. `$PY ~/.claude/skills/eb-meta-ads/scripts/dashboard.py buyers` lists the publicist names. Ask the buyer
   which one is them, then `dashboard.py set-buyer "<exact name>"`.
3. `dashboard.py today` should print their cluster for today. The session lasts a while; when it
   expires, `today` says `SESSION_EXPIRED` and they sign in again the same way.

## 4. Facebook sign-in for the real targeting map (optional but recommended)

`map.png` can be Ads Manager's own map (pin + radius, as the CSR knows it). That page needs a Facebook
login, so the buyer signs in once in the skill's own browser:
1. Tell them a browser window will open and they sign in to Facebook there, with the profile they use
   for EB ad accounts (2FA as usual; you never see the password). Run in the background:
   `$PY ~/.claude/skills/eb-meta-ads/scripts/meta_map.py login` (waits 10 minutes, closes itself).
2. `meta_map.py status` should print `SIGNED_IN`.
The script only opens the ad set's page and takes a picture of the map; it never changes a setting.
If the buyer prefers not to sign in, skip this: the skill draws the map from the ad set's pin and
radius instead. If Facebook later asks to log in again, `approval_kit.py` falls back to the drawn map;
offer to run `meta_map.py login` again.

## 4b. Slack sign-in, so Claude can post the approval message for them (optional)

Same browser window and profile as step 4. Only needed if the buyer wants to say "send it" instead of
posting by hand. The post goes out as the buyer, typed in Slack's own page (no API, no Claude badge).
1. Run in the background: `$PY ~/.claude/skills/eb-meta-ads/scripts/slack_post.py login` (waits 10
   minutes, closes itself). They sign in to the **EverBridal** workspace (email code or Google).
   **Tell them before they start:** when a pop-up asks to open the Slack app, click **Cancel**, then
   continue in the browser ("use Slack in your browser"). Opening the app breaks the sign-in.
2. `slack_post.py status` should print `SIGNED_IN`.

## 5. Permission prompts

Explain once: Claude Code asks before using each tool. For lookups (anything named `get`, `search`,
`filter`, `read`, and the skill's own Python scripts) they can pick **"Yes, and don't ask again"**.
For anything that changes Meta, ClickUp or Drive (create, update, activate), keep answering one at a
time: that's the safety net.

## 6. Dry run (read-only)

Take the first venue from `dashboard.py today` and run recurring steps 1-3 only (card, 7-day numbers,
triage). Change nothing. Show them the triage table. Then say: setup done, and how to use it:
- `today's accounts` · `optimize <venue>` · `launch <venue>` + the Launch task link · `<venue> approved`
