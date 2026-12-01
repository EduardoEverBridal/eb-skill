# What's new

Newest first. Each `## <version>` is shown to the buyer once, right after their skill updates itself.
"After updating" = one-time steps Claude walks the buyer through.

## 2026.12.01
- Claude can now post the approval message in Slack for you: say "send it" after the drafts are ready.
  It opens Slack in the skill's own browser window, posts as you (no Claude badge), fills the thread
  with copy.png, map.png and the link, then closes. Works for #01 (recurring) and #05 (launches).
  It won't post twice: if someone already posted "Preview <Venue> for approval" in the last 20 hours,
  it stops and tells you who.
- Faster runs: the skill remembers each venue (card, ad account, folders, map pin) after the first
  visit, does its lookups in batches, and reuses the Ads Manager map while the targeting is the same.
- Every new ad is checked word by word against what was planned (page, headline, button, copy) before
  the approval images are handed over.
- The real Ads Manager map retries, and says why if it had to draw one instead.
- The skill updates itself from GitHub at the start of each session. If a new version doesn't pass its
  self-test on your computer, the previous one is put back automatically.

**After updating:** if the buyer wants Claude to post in Slack for them, run setup.md step 4b (sign in
to the EverBridal Slack once in the skill's window; click Cancel when it asks to open the Slack app).
Skip it if they prefer to keep posting themselves.

## 2026.11.19
- First version.
