# Meta Ads MCP mechanics for EB

Read each tool's schema before its first call. Every Meta call needs `client_conversation_id` (generate
20 random letters/digits on the first call, then reuse what results return) and `client_model`.
Use `advertiser_job: update_existing_campaigns` for recurring work, `create_and_launch_new_ads` for launches.

## How writes behave

- Writes land as **Ads Manager drafts** (`status: DRAFT` / `is_draft`), including pauses and renames on
  live objects. Nothing changes for real until `ads_activate_entity`.
- Publish with `ads_activate_entity` (`entity_type: campaign`, the campaign id) and `object_ids` = exactly
  the objects you staged for this run, so someone else's half-built draft isn't dragged in.
- After every create/update read `active_errors` (or `ads_get_ad_entities` with `object_state: draft`)
  and fix blockers before publishing. A draft keeps a validation error saved at staging time even after
  the cause is fixed: re-save it with `ads_update_entity` (same name is enough) to re-validate.
- `No Payment Method` (1359188) on every draft = the client has no card on the account. Nothing else to
  fix; the CSR gets the client to add one.
- Don't send `geo_locations.location_types`: the MCP accepts it but Ads Manager blocks publish (#1870194).
- Discarding drafts: `ads_update_entity` with `discard_draft_changes: true` (2 calls with a
  confirmation token). Ask the buyer first.
- If auto mode blocks a Meta write, the buyer allows that tool in Claude Code settings.

## Upload the creatives (get image hashes)

Never pull image bytes through the Drive connector. Default route = the **staging folder** (proven on
Sans Souci 2026-11-19, pixel-identical, same Meta hash as a direct upload). No browser, no downloads:

1. `copy_file` the creative: `fileId` = the Drive file, `parentId` = `config.json > drive.staging_folder_id`,
   `title` = the original file name. The copy inherits the folder's "anyone with the link" sharing.
2. `ads_creative_upload_media`, `upload_source: URL`, `media_type: IMAGE`, `name` = file name without
   extension, `media_url` = `https://lh3.googleusercontent.com/d/<copy id>=s0`
   (`=s0` = original size; the result carries the `hash`). Only this host works: Meta's fetcher obeys
   `drive.usercontent.google.com`'s robots.txt, which blocks everything, so that URL always fails.
3. `trash_file` the copy right away. The folder should be empty between runs; if you find old copies
   there, trash them too.
Do each step for all creatives at once (one message per step); up to 5 creatives is fine.

Fallback (staging folder missing or not public, `get_file_permissions` on the folder has no
`type: anyone` entry, or Meta refuses the fetch): download through the buyer's browser and upload the
bytes:
- From `search_files` take each creative's `id`, `title`, `fileSize` into `WORK/files.json` as
  `[{"id","name","size"}]` and run `$PY $S/scripts/fetch_creatives.py "WORK/files.json"`: it opens each
  download link in the buyer's default browser (signed in to EverBridal Google) and waits for the files
  in `~/Downloads` at the exact Drive size.
- Per file: `ads_create_upload_url` (`ad_account_id`, `file_name`, `mime_type`, exact `file_size`) ->
  `curl -sS -X POST "<upload_url>"` with every returned header and `--data-binary @<path>` (URL and
  Authorization in shell variables) -> `ads_finalize_upload` with the `completion_token` -> `hash`.
  URLs expire in ~30 min. Delete the downloads afterwards.

Never ask the buyer to upload in Ads Manager if either route can do it.

## Build each new ad

1. Identity + destination from a live ad in the same ad set: `ads_get_creatives` on its creative_id
   gives `page_id`, `instagram_user_id`, link, CTA. Launch: Page from `ads_get_ad_account_pages`,
   Instagram from `ads_get_ig_accounts`.
2. `ads_create_creative`, single image:
   - `name`: same as the ad name, `page_id`, `instagram_user_id`, `image_hash`
   - `link_url`: brochure URL, `message`: the approved primary text, `headline`: approved headline
   - `call_to_action_type`: `LEARN_MORE` (or See Details if the buyer prefers; check the tool's enum)
   - `url_tags`: `config.json > utm_url_tags`
   - AI enhancements off: `degrees_of_freedom_spec` as a JSON **string** opting out each feature
     (`standard_enhancements` is retired, don't send it):
     ```
     {"creative_features_spec":{"image_touchups":{"enroll_status":"OPT_OUT"},"image_uncrop":{"enroll_status":"OPT_OUT"},"image_animation":{"enroll_status":"OPT_OUT"},"image_templates":{"enroll_status":"OPT_OUT"},"image_background_gen":{"enroll_status":"OPT_OUT"},"image_brightness_and_contrast":{"enroll_status":"OPT_OUT"},"text_optimizations":{"enroll_status":"OPT_OUT"},"text_translation":{"enroll_status":"OPT_OUT"},"enhance_cta":{"enroll_status":"OPT_OUT"},"description_automation":{"enroll_status":"OPT_OUT"},"creative_stickers":{"enroll_status":"OPT_OUT"},"inline_comment":{"enroll_status":"OPT_OUT"}}}
     ```
     If the API rejects a key, drop that key and retry.
   - Do NOT pass `advantage_plus_creative: true` or `advantage_plus_creative_features`.
   - No placement customizations, no multi_media: one image, Original crop.
3. `ads_create_ad` in the Broad ad set: `ad_name` = file name (e.g. `V2 Ad 9`),
   `creative: {"creative_id": "<id>"}`.
4. If `url_tags` is rejected on `ads_create_creative` (rolling out per app): build the ad inline instead,
   `ads_create_ad` with `creative` = `{"object_story_spec":{"page_id":..,"instagram_user_id":..,
   "link_data":{"link":..,"message":..,"name":<headline>,"image_hash":..,
   "call_to_action":{"type":"LEARN_MORE","value":{"link":..}}}},"url_tags":"<utm string>",
   "degrees_of_freedom_spec":{...same opt-outs...}}` and pass
   `advantage_plus_creative_defaults: OFF` if the tool accepts it.
5. Multi-advertiser ads (the checkbox at the top of the ad setup): new inline creatives default to
   `contextual_multi_ads` OPT_OUT. Keep it that way.

**Verify** in each `ads_create_ad` reply: `active_errors` empty and every entry of
`creative_features_spec` is `OPT_OUT`. Anything `OPT_IN`: fix with `ads_update_entity` on the ad before
making the approval kit.

## Pause

`ads_update_entity` on each ad (or the Demo + Interest ad set) with `status: PAUSED`. Staged as draft,
published together with the new ads after approval.

## Preview + screenshots

`ads_get_ad_preview` with `ad_id` and `ad_format: MOBILE_FEED_STANDARD` (very fresh drafts: retry with
the `creative_id`, and put that `creative_id` on the ad in the manifest). The reply's `preview_url` is
~12,000 characters: never copy it. `scripts/approval_kit.py` finds it in the session log by the ad id
(the link works without login for about a day). Don't use `ads_get_ad_preview_screenshot` (app-only).

## Rounds

Calls that don't depend on each other go in one message (all the uploads together, all the creatives
together, all the ads together, all the previews together). Never one creative at a time.
