"""Shared rules and page builder for job songs (publish_song.py on claude-box, and the deploy workflow).

Songs live only in the site bucket, never in git:
  s3://noamyg-site-874285848382/songs/<slug>.mp3   audio/mpeg, cached 1 year (never overwrite a slug)
  s3://noamyg-site-874285848382/songs/<slug>.json  optional metadata
  s3://noamyg-site-874285848382/s/<slug>           landing page: index.html + the song's title/OG tags
"""
import html, json, re

SITE = "https://www.noamyg.com"
BUCKET = "noamyg-site-874285848382"
DISTRIBUTION = "E3G0L0QCPDXSNO"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SLUG = 80
MAX_MP3 = 15 * 1024 * 1024
KEYS = {"title": 120, "lang": 20, "dir": 3, "description": 200}


def slug_error(slug):
    if not SLUG.match(slug or "") or len(slug) > MAX_SLUG:
        return f"slug '{slug}': use lowercase a-z, 0-9 and single hyphens, at most {MAX_SLUG} characters"
    return None


def meta_errors(meta):
    errs = []
    if not isinstance(meta, dict):
        return ["metadata must be a JSON object"]
    for k, v in meta.items():
        if k not in KEYS:
            errs.append(f"unknown key '{k}' (allowed: {', '.join(KEYS)})")
        elif not isinstance(v, str) or not v.strip():
            errs.append(f"'{k}' must be a non-empty string")
        elif len(v) > KEYS[k]:
            errs.append(f"'{k}' is longer than {KEYS[k]} characters")
    if meta.get("dir") not in (None, "ltr", "rtl"):
        errs.append("'dir' must be 'ltr' or 'rtl'")
    return errs


def mp3_error(data):
    if len(data) > MAX_MP3:
        return f"MP3 is {len(data)/1048576:.1f} MB, the limit is {MAX_MP3//1048576} MB"
    if len(data) < 1024:
        return "MP3 is empty or too small"
    if data[:3] != b"ID3" and not (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "file does not look like an MP3"
    return None


def _sub_once(pattern, repl, text, what):
    new, n = re.subn(pattern, lambda _m: repl, text, count=1)
    if n != 1:
        raise ValueError(f"index.html: could not find {what}; update tools/songlib.py")
    return new


def render(index, slug, meta):
    """index.html with the song's title, link preview tags, noindex and embedded metadata."""
    title = (meta.get("title") or "").strip() or "A song for you"
    lang = meta.get("lang") or "en"
    desc = meta.get("description") or "A short song from Noam Gherson. Tap play to listen."
    url = f"{SITE}/s/{slug}"
    a = lambda s: html.escape(s, quote=True)  # noqa: E731
    out = index
    out = _sub_once(r"<title>[^<]*</title>", f"<title>{a(title)} · Noam Gherson</title>", out, "<title>")
    out = _sub_once(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{a(desc)}">\n<meta name="robots" content="noindex">', out, "meta description")
    out = _sub_once(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{a(url)}">', out, "canonical link")
    out = _sub_once(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{a(url)}">', out, "og:url")
    out = _sub_once(r'<meta property="og:title" content="[^"]*">',
                    f'<meta property="og:title" content="{a(title)}">\n<meta name="twitter:title" content="{a(title)}">', out, "og:title")
    out = _sub_once(r'<meta property="og:description" content="[^"]*">',
                    f'<meta property="og:description" content="{a(desc)}">\n<meta name="twitter:description" content="{a(desc)}">\n'
                    f'<meta property="og:audio" content="{SITE}/songs/{slug}.mp3">\n<meta property="og:audio:type" content="audio/mpeg">', out, "og:description")
    out = _sub_once(r'<meta property="og:type" content="[^"]*">',
                    f'<meta property="og:type" content="website">\n<meta property="og:locale" content="{a(lang.replace("-", "_"))}">', out, "og:type")
    data = {"slug": slug, "title": title, "lang": lang}
    if meta.get("dir"):
        data["dir"] = meta["dir"]
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return _sub_once(r"</body>", f'<script type="application/json" id="song-meta">{blob}</script>\n</body>', out, "</body>")
