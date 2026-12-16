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

## Known drift (Dec 2026)
- claude-box was resized outside CloudFormation to **m7i-flex.large** (the stack parameter still says t3.micro).
  Do not redeploy `claude-box.yaml` until the template is brought in line: changing the type or the
  CreditSpecification through CloudFormation can replace the machine and wipe its setup.
