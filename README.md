# eb-meta-ads (Claude Code skill)

Runs the EverBridal Meta Ads routine for one account at a time (recurring optimizations and new
client launches) following the Client Board, Recurring Optimization and New Client Launch SOPs.

Claude does the lookups, the ad builds (as drafts), the preview screenshots, the merged image, the
Slack text and, after the CSR approves, the publish, Drive moves and ClickUp log + card move.
You decide what to pause, what goes live, and whether you post in Slack or Claude posts for you.

## Install (or move an old zip install to auto-updates)

Mac, paste this into Claude Code:

    Download https://github.com/EduardoLM0102/eb-meta-ads/archive/refs/heads/main.zip into ~/Downloads, unzip it, and run ~/Downloads/eb-meta-ads-main/install/install.sh

Windows, paste this into Claude Code:

    Download https://github.com/EduardoLM0102/eb-meta-ads/archive/refs/heads/main.zip into Downloads, unzip it, and run Downloads\eb-meta-ads-main\install\install.ps1 with PowerShell (ExecutionPolicy Bypass)

Then restart Claude Code and type: `set up eb-meta-ads` (new install) or `update eb-meta-ads`
(you had it before: Claude shows what's new). Your logins and settings in `~/.eb-meta-ads` stay as they are.

## Updates

Automatic. At the start of each session the skill checks this repo and installs a newer version by
itself, then tells you what changed. Nothing to do.

## Use

today's accounts · optimize <venue> · launch <venue> (+ Launch task link) · <venue> approved · send it

The approval folder opens by itself: ~/Documents/EB Ads Approvals/<Venue>/<date>/ with only merged.png, copy.png and map.png.
Manual merger, if ever needed: assets/screenshot-merger.html. Settings: config.json.

## Shipping a change (maintainer)

Edit, bump `VERSION` (YYYY.MM.DD, add .2 for a second release the same day), add a `CHANGELOG.md`
entry (with "After updating" steps if buyers must do something), commit, push to main.
