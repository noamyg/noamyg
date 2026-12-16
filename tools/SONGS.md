# Job songs (not in git)

Songs live only in the site bucket, `s3://noamyg-site-874285848382`:

| Object | What | Cache |
|---|---|---|
| `songs/<slug>.mp3` | the audio (`audio/mpeg`, range requests work) | 1 year, immutable |
| `songs/<slug>.json` | optional metadata | 10 min |
| `s/<slug>` | landing page: the home page plus the song's title, link-preview tags, `noindex` | 10 min |

Publish/remove with `publish-song` on claude-box (`tools/publish_song.py`; its AWS role may write
only `songs/*` and `s/*` in the site bucket and invalidate those paths). Every site deploy rebuilds
all `s/<slug>` pages from the new `index.html` (`tools/build_song_pages.py`) and never deletes songs.

Links: `https://www.noamyg.com/s/<slug>` (send this) and `https://www.noamyg.com/songs/<slug>.mp3`.
Always `www.`: the bare noamyg.com forwarder drops the path.

Metadata keys: `title` (≤120), `lang` (BCP-47, the language of the *title*, default `en`), `description` (≤200).
`dir` is accepted but ignored: the player reads right-to-left only when the title starts with Hebrew/Arabic
letters, so an English title on a Hebrew song stays left-to-right. Rules: slug = lowercase a-z, 0-9, single hyphens, ≤80 chars, no
personal data; MP3 ≤15 MB; never reuse a slug.

Stats: `song-stats` on claude-box, or `tools/song-stats.sh` in CloudShell.

Email assets (`email/*`, `assets/email/*`) are also bucket-only now; upload them with `aws s3 cp`.
