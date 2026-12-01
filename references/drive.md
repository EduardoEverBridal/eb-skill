# Client Drive folder (Playbook)

The ClickUp card's Drive Folder link opens the client's **Playbook** folder. Real layout (Sans Souci,
checked 2026-11-19):

```
Playbook/
  Element Selection for Success - <Venue>     (Google Sheet)
  Playbook - <Venue>                          (Google Doc: the primary texts, "Variation 1..10")
  Wedding/  Quinces/  Birthday/ ...           (one folder per event type = per campaign; small venues may have none)
    [APPROVED] V3 Creatives/                  (used batch, flagged)
      Launched/                               (creatives already live)
      2026_V3_Ad4.png ...                     (unlaunched = directly in the batch)
    V1 - Nov Playbook Weddings/               (newer batch)
    Not Approved/                             (never use)
```

- **Event-type folders:** when the client runs several campaigns (Weddings, Quinces, Events...), work in
  the folder that matches the campaign you're refreshing. Campaign names show the type
  (e.g. `[EBV-76CKBTV] SansSouciBallroom_Weddings_August20th2026`).
- Files are shared **EverBridal-domain only**, so Meta can't fetch them where they are. The skill copies
  each chosen creative into the **Meta Upload Staging** folder (`config.json > drive.staging_folder_id`,
  shared "anyone with the link"), lets Meta fetch it, then trashes the copy (meta.md > Upload). That
  folder is the only place `copy_file` / `trash_file` are used; client files are never moved or shared.

Tools: `search_files` with `parentId = '<folder id>'` lists direct children; `'<id>' in ancestors`
searches the whole tree (returns name, id, size, parent).

## Pick the batch

1. List the batches in the right event-type folder. A batch with a `Launched` subfolder (or named
   `[APPROVED] ...`) is confirmed approved.
2. Use up the unlaunched creatives of a confirmed batch before moving to a newer one.
   Unlaunched = image files directly in the batch folder, not inside `Launched`.
3. A batch with no `Launched` folder is not confirmed: check the Element Selection **Creatives** tab
   (Approved = TRUE) before using it.
4. Never pick from `Not Approved`.

## Element Selection sheet

`read_file_content` on it returns every tab as a table. Tabs:
- **Creatives**: creative name (= file name without extension, e.g. `2026_V2_Ad1`) | Approved | Used
- **Headlines**, one tab per event type (e.g. `luxury Headlines Venues`, `Quinceañeras headlines`,
  `Events headlines`): headline | Approved | Used
- **Body**: `Variation 1..10` | Approved | Used. The text of each variation is in the
  **Playbook - <Venue>** Google Doc (`read_file_content` on it).

Rules: only Approved = TRUE. Prefer Used = FALSE (fresh), and tell the buyer which you picked. If every
headline for that event type is unapproved (FALSE), stop and tell the buyer: copy needs approval first.
The connector can't edit the sheet: after launch, remind the buyer to tick **Used** for the creatives,
headline and body that went live.

## Move + rename (only after the CSR approves)

1. `Launched` folder missing: `create_file` with `mimeType: application/vnd.google-apps.folder`,
   `parentId` = the batch folder, title `Launched`.
2. Move each launched creative: `update_file` with `fileId` and `parentId` = the Launched folder id.
3. Batch folder not yet flagged: `update_file` title = `[APPROVED] <current name>`.
If a move is refused (permissions), tell the buyer which files to move by hand. If the folder itself is
not accessible, the buyer sends the link to the Head of Ads.

Never `download_file_content` an image (its bytes would fill the session) and never `share_file`
(the staging folder's sharing is set once by a person, not by the skill).
