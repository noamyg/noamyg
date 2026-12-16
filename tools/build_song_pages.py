#!/usr/bin/env python3
"""Build one landing page per job song, and refuse to deploy broken songs.

For every songs/<slug>.mp3 this writes <out>/s/<slug>: a copy of index.html whose
title and Open Graph tags name the song, plus the song's metadata embedded for
app.js. The deploy workflow uploads those files as text/html, so
https://www.noamyg.com/s/<slug> answers 200 with a proper link preview.

Exit code 1 (deploy stops) when a song breaks the rules in songs/README.md.
Usage: python3 tools/build_song_pages.py --out _songpages
"""
import argparse, html, json, os, re, sys

SITE = "https://www.noamyg.com"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SLUG = 80
MAX_MP3 = 15 * 1024 * 1024  # 15 MB
KEYS = {"title": 120, "lang": 20, "dir": 3, "description": 200}
RTL_LANGS = ("he", "iw", "ar", "fa", "ur", "yi")


def fail(errors):
    for e in errors:
        print(f"::error::{e}" if os.environ.get("GITHUB_ACTIONS") else f"ERROR: {e}", file=sys.stderr)
    sys.exit(1)


def load_meta(path, errors):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            meta = json.load(f)
    except Exception as e:  # noqa: BLE001
        errors.append(f"{path}: not valid UTF-8 JSON ({e})")
        return {}
    if not isinstance(meta, dict):
        errors.append(f"{path}: must be a JSON object")
        return {}
    for k, v in meta.items():
        if k not in KEYS:
            errors.append(f"{path}: unknown key '{k}' (allowed: {', '.join(KEYS)})")
        elif not isinstance(v, str) or not v.strip():
            errors.append(f"{path}: '{k}' must be a non-empty string")
        elif len(v) > KEYS[k]:
            errors.append(f"{path}: '{k}' is longer than {KEYS[k]} characters")
    if meta.get("dir") not in (None, "ltr", "rtl"):
        errors.append(f"{path}: 'dir' must be 'ltr' or 'rtl'")
    return meta


def sub_once(pattern, repl, text, what):
    new, n = re.subn(pattern, lambda _m: repl, text, count=1)
    if n != 1:
        fail([f"index.html: could not find {what}; update tools/build_song_pages.py"])
    return new


def page(index, slug, meta):
    title = meta.get("title", "").strip() or "A song for you"
    lang = meta.get("lang", "en")
    desc = meta.get("description") or "A short song from Noam Gherson. Tap play to listen."
    url = f"{SITE}/s/{slug}"
    a = lambda s: html.escape(s, quote=True)  # noqa: E731
    out = index
    out = sub_once(r"<title>[^<]*</title>", f"<title>{a(title)} · Noam Gherson</title>", out, "<title>")
    out = sub_once(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{a(desc)}">\n<meta name="robots" content="noindex">', out, "meta description")
    out = sub_once(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{a(url)}">', out, "canonical link")
    out = sub_once(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{a(url)}">', out, "og:url")
    out = sub_once(r'<meta property="og:title" content="[^"]*">',
                   f'<meta property="og:title" content="{a(title)}">\n<meta name="twitter:title" content="{a(title)}">', out, "og:title")
    out = sub_once(r'<meta property="og:description" content="[^"]*">',
                   f'<meta property="og:description" content="{a(desc)}">\n<meta name="twitter:description" content="{a(desc)}">\n'
                   f'<meta property="og:audio" content="{SITE}/songs/{slug}.mp3">\n<meta property="og:audio:type" content="audio/mpeg">', out, "og:description")
    if lang:
        out = sub_once(r'<meta property="og:type" content="[^"]*">',
                       f'<meta property="og:type" content="website">\n<meta property="og:locale" content="{a(lang.replace("-", "_"))}">', out, "og:type")
    data = {"slug": slug, "title": title, "lang": lang}
    if meta.get("dir"):
        data["dir"] = meta["dir"]
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = sub_once(r"</body>", f'<script type="application/json" id="song-meta">{blob}</script>\n</body>', out, "</body>")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    songs_dir = os.path.join(args.root, "songs")
    with open(os.path.join(args.root, "index.html"), encoding="utf-8") as f:
        index = f.read()
    errors, built = [], []
    names = sorted(os.listdir(songs_dir)) if os.path.isdir(songs_dir) else []
    mp3s = {n[:-4] for n in names if n.endswith(".mp3")}
    for n in names:
        p = os.path.join(songs_dir, n)
        if n == "README.md" or os.path.isdir(p):
            continue
        stem, ext = os.path.splitext(n)
        if ext not in (".mp3", ".json"):
            errors.append(f"songs/{n}: only <slug>.mp3 and <slug>.json belong in songs/")
            continue
        if not SLUG.match(stem) or len(stem) > MAX_SLUG:
            errors.append(f"songs/{n}: slug must be lowercase a-z, 0-9 and single hyphens, at most {MAX_SLUG} characters")
            continue
        if ext == ".json" and stem not in mp3s:
            errors.append(f"songs/{n}: has no matching songs/{stem}.mp3")
    for slug in sorted(mp3s):
        if not SLUG.match(slug) or len(slug) > MAX_SLUG:
            continue
        p = os.path.join(songs_dir, slug + ".mp3")
        size = os.path.getsize(p)
        if size > MAX_MP3:
            errors.append(f"songs/{slug}.mp3: {size/1048576:.1f} MB, the limit is {MAX_MP3//1048576} MB")
            continue
        with open(p, "rb") as f:
            head = f.read(3)
        if head != b"ID3" and not (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
            errors.append(f"songs/{slug}.mp3: does not look like an MP3 file")
            continue
        meta = load_meta(os.path.join(songs_dir, slug + ".json"), errors)
        built.append((slug, meta))
    if errors:
        fail(errors)
    os.makedirs(os.path.join(args.out, "s"), exist_ok=True)
    for slug, meta in built:
        with open(os.path.join(args.out, "s", slug), "w", encoding="utf-8") as f:
            f.write(page(index, slug, meta))
        print(f"built /s/{slug}")
    print(f"{len(built)} song page(s)")


if __name__ == "__main__":
    main()
