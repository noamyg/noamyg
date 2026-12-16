#!/usr/bin/env python3
"""Per-song visit stats from CloudFront access logs (*.gz files in a folder).

Counts per slug:
  page_hits  GET /s/<slug> from real browsers (known bots and link-preview fetchers excluded)
  previews   GET /s/<slug> from bots/link-preview fetchers (WhatsApp, LinkedIn, Outlook, ...)
  opens      the player dialog was shown (beacon /e/p.gif?e=open&s=<slug>, needs JavaScript)
  plays      Play was clicked (beacon /e/p.gif?e=play&s=<slug>)

Usage: song_stats.py LOG_DIR [--daily] [--slug SLUG] [--since YYYY-MM-DD] [--raw]
  --raw  print every request for song pages/files/beacons: time, URL (path?query), status, referrer, user agent
"""
import argparse, collections, gzip, os, re, sys
from urllib.parse import parse_qs, unquote

SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
PAGE = re.compile(rf"^/s/({SLUG})/?$")
FILE = re.compile(rf"^/songs/({SLUG})\.(?:mp3|json)$")
BOT = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|slack|telegram|discord|linkedin|"
                 r"skype|teams|outlook|microsoft office|bingpreview|google-|googleother|embedly|iframely|vkshare|"
                 r"curl|wget|python|go-http|java/|okhttp|headless|lighthouse|pingdom|uptime|monitor", re.I)


def rows(log_dir):
    for root, _, files in os.walk(log_dir):
        for name in sorted(files):
            if not name.endswith(".gz"):
                continue
            fields = None
            try:
                with gzip.open(os.path.join(root, name), "rt", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if line.startswith("#Fields:"):
                            fields = line[len("#Fields:"):].split()
                        elif line.startswith("#") or not fields:
                            continue
                        else:
                            yield dict(zip(fields, line.rstrip("\n").split("\t")))
            except (OSError, EOFError):
                continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log_dir")
    ap.add_argument("--daily", action="store_true")
    ap.add_argument("--slug")
    ap.add_argument("--since")
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()

    keys = ("page_hits", "previews", "opens", "plays")
    stats = collections.defaultdict(lambda: dict({k: 0 for k in keys}, first="", last=""))
    raw = []
    for r in rows(a.log_dir):
        date, time, path = r.get("date", ""), r.get("time", ""), r.get("cs-uri-stem", "")
        if a.since and date < a.since:
            continue
        query = r.get("cs-uri-query", "-")
        ua = unquote(unquote(r.get("cs(User-Agent)", "-")))
        status = r.get("sc-status", "")
        slug, kind = None, None
        m = PAGE.match(path)
        if m:
            slug, kind = m.group(1), ("previews" if BOT.search(ua) else "page_hits")
        elif path == "/e/p.gif" and query != "-":
            q = parse_qs(query)
            s, e = (q.get("s") or [""])[0], (q.get("e") or [""])[0]
            if re.fullmatch(SLUG, s) and e in ("open", "play"):
                slug, kind = s, ("opens" if e == "open" else "plays")
        elif FILE.match(path):
            slug = FILE.match(path).group(1)
        if not slug or (a.slug and slug != a.slug):
            continue
        if a.raw:
            url = path + ("" if query == "-" else "?" + query)
            raw.append((f"{date} {time}", url, status, unquote(r.get("cs(Referer)", "-")), ua))
        if not kind or not status.startswith(("2", "3")):  # ignore unknown slugs (404) and errors
            continue
        k = (slug, date) if a.daily else (slug,)
        st = stats[k]
        st[kind] += 1
        ts = f"{date} {time}"
        st["first"] = min(st["first"] or ts, ts)
        st["last"] = max(st["last"], ts)

    if a.raw:
        for row in sorted(raw):
            print("\t".join(row))
        return
    head = ["slug"] + (["date"] if a.daily else []) + list(keys) + ["first_seen_utc", "last_seen_utc"]
    out = [head] + [list(k) + [str(v[x]) for x in keys] + [v["first"], v["last"]] for k, v in sorted(stats.items())]
    if len(out) == 1:
        print("No song visits in the logs yet (CloudFront delivers logs a few minutes to an hour late).", file=sys.stderr)
    widths = [max(len(row[i]) for row in out) for i in range(len(head))]
    for row in out:
        print("  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip())


if __name__ == "__main__":
    main()
