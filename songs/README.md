# Job songs

Each song is one MP3 (plus an optional JSON) in this folder. A push to `master`
publishes it at:

- Landing page: `https://www.noamyg.com/s/<slug>` (send this link)
- Raw audio:    `https://www.noamyg.com/songs/<slug>.mp3`

## Files
- `songs/<slug>.mp3`: required. MP3 only, at most 15 MB (aim for 1–5 MB: 128 kbps, under ~4 minutes).
- `songs/<slug>.json`: optional. UTF-8 JSON object, only these keys:
  - `title` (string, ≤120 chars): shown in the player and in link previews. Default: "A song for you".
  - `lang` (string, BCP-47 like `en` or `he`): default `en`.
  - `dir` (`"ltr"` or `"rtl"`): default `rtl` for he/ar/fa/ur/yi, otherwise `ltr`.
  - `description` (string, ≤200 chars): link-preview text.

## Rules (the deploy fails if one is broken, and nothing gets published)
- Slug: lowercase a–z, 0–9 and single hyphens, ≤80 chars, e.g. `abra-angular-dev-2026-12`.
- Nothing else in this folder (no other file types, no subfolders, no JSON without its MP3).
- Never reuse or overwrite a slug: browsers cache MP3s for a year. A changed song needs a new slug.
- Don't put personal data (names, phone numbers) in slugs. Slugs show up in links and logs.
- Deleting the files removes the song on the next deploy (the link then shows the normal site).

Stats: `tools/song-stats.sh` (see the top of that file).
