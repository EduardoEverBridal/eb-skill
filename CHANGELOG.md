# What's new

Newest first. Each `## <version>` is shown to the buyer once, right after their skill updates itself.
"After updating" = one-time steps Claude walks the buyer through.

## 2026.12.01
- Claude can now post the approval message in Slack for you: say "send it" after the drafts are ready.
  It opens Slack in the skill's own browser window, posts as you (no Claude badge), fills the thread
  with copy.png, map.png and the link, then closes. Works for #01 (recurring) and #05 (launches).
  It won't post twice: if someone already posted "Preview <Venue> for approval" in the last 20 hours,
  it stops and tells you who.
- The real Ads Manager map is more reliable: it retries, and says why if it had to draw one instead.
- The skill now updates itself from GitHub at the start of each run.

**After updating:** if the buyer wants Claude to post in Slack for them, run setup.md step 4b (sign in
to the EverBridal Slack once in the skill's window; click Cancel when it asks to open the Slack app).
Skip it if they prefer to keep posting themselves.

## 2026.11.19
- First version.
