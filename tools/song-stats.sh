#!/usr/bin/env bash
# Job-song stats from noamyg.com's CloudFront access logs.
#   tools/song-stats.sh                      # per song: page_hits, previews, opens, plays, first/last seen
#   tools/song-stats.sh --daily              # same, per song per day (UTC)
#   tools/song-stats.sh --slug <slug> --raw  # every request for one song: time, URL, status, referrer, user agent
#   tools/song-stats.sh --since 2026-12-01
# Needs AWS credentials that can read s3://noamyg-logs-874285848382 (e.g. AWS CloudShell in the noamyg project).
set -euo pipefail
BUCKET="${LOGS_BUCKET:-noamyg-logs-874285848382}"
CACHE="${SONG_STATS_CACHE:-$HOME/.cache/noamyg-cf-logs}"
mkdir -p "$CACHE"
aws s3 sync "s3://$BUCKET/cloudfront/" "$CACHE/" --only-show-errors --region eu-north-1
python3 "$(cd "$(dirname "$0")" && pwd)/song_stats.py" "$CACHE" "$@"
