#!/usr/bin/env python3
"""Publish or remove a job song on noamyg.com. Runs on claude-box (its AWS role may write songs/* and s/*).

  publish-song <slug> <mp3-path-or-https-url> [--title T] [--lang en|he|...] [--dir ltr|rtl] [--description D]
  publish-song --remove <slug>

Publishing uploads songs/<slug>.mp3, songs/<slug>.json and the landing page s/<slug>, checks the live
links, and prints the link to send. It refuses a slug that already exists (browsers cache MP3s for a
year, so a new or changed song always gets a new slug).
"""
import argparse, json, os, subprocess, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from songlib import BUCKET, DISTRIBUTION, SITE, meta_errors, mp3_error, render, slug_error  # noqa: E402

UA = {"User-Agent": "publish-song/1 (noamyg.com)"}


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def aws(*args, check=True):
    return subprocess.run(["aws", "--region", "eu-north-1", *args], check=check, capture_output=True, text=True)


def exists(key):
    return aws("s3api", "head-object", "--bucket", BUCKET, "--key", key, check=False).returncode == 0


def fetch(url, method="GET"):
    req = urllib.request.Request(url, headers=UA, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.headers, (r.read() if method == "GET" else b"")


def remove(slug):
    keys = [f"songs/{slug}.mp3", f"songs/{slug}.json", f"s/{slug}"]
    for k in keys:
        aws("s3", "rm", f"s3://{BUCKET}/{k}", check=False)
    aws("cloudfront", "create-invalidation", "--distribution-id", DISTRIBUTION, "--paths", *["/" + k for k in keys])
    print(f"Removed {slug}. Within a few minutes {SITE}/s/{slug} shows just the normal site.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("source", nargs="?")
    ap.add_argument("--title"); ap.add_argument("--lang"); ap.add_argument("--dir"); ap.add_argument("--description")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    if slug_error(a.slug):
        die(slug_error(a.slug))
    if a.remove:
        return remove(a.slug)
    if not a.source:
        die("give the MP3 as a file path on this machine or an https URL")
    meta = {k: v for k, v in {"title": a.title, "lang": a.lang, "dir": a.dir, "description": a.description}.items() if v}
    if meta_errors(meta):
        die("; ".join(meta_errors(meta)))
    if exists(f"songs/{a.slug}.mp3") or exists(f"s/{a.slug}"):
        die(f"slug '{a.slug}' already exists. Never reuse a slug: pick a new one (e.g. add -v2).")

    if a.source.startswith(("http://", "https://")):
        st, _, data = fetch(a.source)
        if st != 200:
            die(f"download failed: HTTP {st}")
    else:
        data = open(a.source, "rb").read()
    if mp3_error(data):
        die(mp3_error(data))

    st, _, index = fetch(f"{SITE}/index.html?publish={int(time.time())}")
    page = render(index.decode("utf-8"), a.slug, meta)

    with tempfile.TemporaryDirectory() as d:
        mp3p, jsonp, pagep = (os.path.join(d, n) for n in ("song.mp3", "song.json", "page.html"))
        open(mp3p, "wb").write(data)
        open(pagep, "w", encoding="utf-8").write(page)
        aws("s3", "cp", mp3p, f"s3://{BUCKET}/songs/{a.slug}.mp3", "--content-type", "audio/mpeg",
            "--cache-control", "public, max-age=31536000, immutable")
        if meta:
            open(jsonp, "w", encoding="utf-8").write(json.dumps(meta, ensure_ascii=False, indent=2))
            aws("s3", "cp", jsonp, f"s3://{BUCKET}/songs/{a.slug}.json", "--content-type", "application/json; charset=utf-8",
                "--cache-control", "public, max-age=600")
        aws("s3", "cp", pagep, f"s3://{BUCKET}/s/{a.slug}", "--content-type", "text/html; charset=utf-8",
            "--cache-control", "public, max-age=600")

    # Verify through CloudFront (a not-found answer can be cached for ~10 s, so retry briefly).
    link, mp3url = f"{SITE}/s/{a.slug}", f"{SITE}/songs/{a.slug}.mp3"
    for attempt in range(8):
        try:
            s1, _, body = fetch(link)
            s2, h2, _ = fetch(mp3url, "HEAD")
            if s1 == 200 and b'id="song-meta"' in body and s2 == 200 and h2.get("Content-Type") == "audio/mpeg":
                print(f"Published and verified.\nLink to send: {link}\nRaw MP3:      {mp3url}")
                return
        except Exception:  # noqa: BLE001
            pass
        time.sleep(5)
    die(f"uploaded, but {link} did not verify yet; check it again in a minute")


if __name__ == "__main__":
    main()
