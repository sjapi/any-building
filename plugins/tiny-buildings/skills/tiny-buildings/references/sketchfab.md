# Sketchfab upload (optional)

Only when the user asks. Uploading publishes their model on a third-party site.

1. The user creates an API token: https://sketchfab.com/settings/password (section "API token").
2. They export it in their shell: `export SKETCHFAB_TOKEN=...` (never paste it into chat or files; the script reads
   the environment variable only and never prints it).
3. Preview what will be sent:
   `uv run <skill>/scripts/upload_sketchfab.py <slug> --dry-run`
   Show the user the name, tags, licence and description (it lists every credit from credits.json and `limits`).
4. After they confirm: `uv run <skill>/scripts/upload_sketchfab.py <slug>` (add `--draft` to upload unpublished,
   `--private` for private models on paid plans, `--license by-sa` etc. to change the licence).
5. The script waits for processing and writes `<slug>/sketchfab.json` with the uid and URL.

Defaults: licence CC BY 4.0 (`by`), category architecture, tags `tiny-buildings, lowpoly, architecture, building,
stylized, <city>, <grammar>`, inspectable. Requests back off on 429/5xx.

The OSM attribution must stay in the description (ODbL). If a photo the model relied on is CC BY-SA, the model is
not a derivative of it (it was used by eye), but keep the credit anyway.
