# noamyg infrastructure (AWS account 874285848382, eu-north-1)

| Stack | Template | What it is |
|---|---|---|
| `noamyg-site` | `site.yaml` | Private S3 bucket, CloudFront (OAC, HTTPS, www + apex aliases), GitHub OIDC deploy role |
| `claude-box` | `claude-box.yaml` | Claude's own machine: no inbound ports, no SSH key, Systems Manager only, powers off after 5 idle minutes |
| `noamyg-guards` | `guards.yaml` | Stops claude-box every night at 02:00 Israel time (EventBridge Scheduler) |
| (no stack) | `budget.yaml` | Budget `noamyg-monthly`: email noamyg@gmail.com when the month's spend passes $10. The organization blocks CloudFormation in us-east-1, so it was created directly with the Budgets API; the template documents it. |

Not in CloudFormation: the ACM certificate (us-east-1, validated in GoDaddy DNS) and the GoDaddy DNS records.

## First-time setup (AWS CloudShell)

```bash
git clone --depth 1 https://github.com/noamyg/noamyg && cd noamyg/infra
./import-site.sh        # adopts the existing site resources; recreates nothing
./deploy-claude-box.sh  # builds claude-box, stores Claude's key in Parameter Store
```

## claude-box rules
- Only the IAM user `claude-box-operator` can start/stop it or run commands on it, and only on that one machine.
- Its key lives in Parameter Store `/noamyg/claude-box/operator-key` (SecureString) and in Claude's environment settings. Never in git.
- Idle = no Systems Manager session or command, and `/var/lib/claude-box/keepalive` older than 5 min. Long jobs touch that file.
- Backstop: a CloudWatch alarm stops it after 30 min under 2% CPU.
- Rotate the key: delete the parameter, delete the old key of `claude-box-operator`, rerun `deploy-claude-box.sh`.


## Job songs and access logs
- Job songs and email assets are NOT in git: they live only in the site bucket (see `tools/SONGS.md`).
  The deploy sync excludes `songs/*`, `s/*`, `email/*`, `assets/email/*`, so it never deletes them.
- CloudFront access logs: bucket `noamyg-logs-874285848382`, prefix `cloudfront/`, kept 365 days.
  The bucket and the distribution's logging setting were made with direct API calls (CloudFormation
  could not create/update S3 and CloudFront with the available sign-in); `site.yaml` already describes
  the logging setting, so the next CloudFormation deploy of `noamyg-site` is a no-op for it.
- Stats: `tools/song-stats.sh` (needs read access to the logs bucket, e.g. CloudShell).
- The `job-songs` inline policy on role `claude-box-instance` (in `claude-box.yaml`) was applied directly with
  IAM (CloudFormation's forwarded credentials failed on Dec 16). The template matches it.
