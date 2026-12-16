#!/usr/bin/env python3
"""Deploy step: rebuild every song's landing page (s/<slug>) from the current index.html,
so song pages always match the site. Songs themselves are read from the bucket, not git.
Usage (in the workflow): python3 tools/build_song_pages.py --out _songpages
"""
import argparse, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from songlib import BUCKET, SLUG, meta_errors, render  # noqa: E402


def aws(*args):
    return subprocess.run(["aws", *args], check=True, capture_output=True, text=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--index", default="index.html")
    args = ap.parse_args()
    index = open(args.index, encoding="utf-8").read()
    listing = json.loads(aws("s3api", "list-objects-v2", "--bucket", BUCKET, "--prefix", "songs/", "--output", "json") or "{}")
    keys = {o["Key"] for o in listing.get("Contents", [])}
    os.makedirs(os.path.join(args.out, "s"), exist_ok=True)
    n = 0
    for key in sorted(keys):
        name = key[len("songs/"):]
        if not name.endswith(".mp3") or not SLUG.match(name[:-4]):
            continue
        slug = name[:-4]
        meta = {}
        if f"songs/{slug}.json" in keys:
            try:
                meta = json.loads(aws("s3", "cp", f"s3://{BUCKET}/songs/{slug}.json", "-"))
            except Exception as e:  # noqa: BLE001
                print(f"::warning::songs/{slug}.json unreadable ({e}); using defaults")
            if meta_errors(meta):
                print(f"::warning::songs/{slug}.json: {'; '.join(meta_errors(meta))}; using defaults")
                meta = {}
        with open(os.path.join(args.out, "s", slug), "w", encoding="utf-8") as f:
            f.write(render(index, slug, meta))
        n += 1
    print(f"{n} song page(s) rebuilt")


if __name__ == "__main__":
    main()
