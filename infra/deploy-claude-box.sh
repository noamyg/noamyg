#!/bin/bash
# Run in AWS CloudShell (noamyg project, eu-north-1). Creates/updates claude-box,
# then creates Claude's access key and stores it ONLY in Parameter Store
# (SecureString /noamyg/claude-box/operator-key). The key is never printed.
set -euo pipefail
export AWS_REGION=eu-north-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
[ "$ACCT" = "874285848382" ] || { echo "Wrong account: $ACCT"; exit 1; }
aws cloudformation deploy --stack-name claude-box --template-file claude-box.yaml \
  --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
IID=$(aws cloudformation describe-stacks --stack-name claude-box --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text)
echo "Instance: $IID"
PARAM=/noamyg/claude-box/operator-key
if ! aws ssm get-parameter --name "$PARAM" >/dev/null 2>&1; then
  aws iam create-access-key --user-name claude-box-operator \
    --query '{AWS_ACCESS_KEY_ID:AccessKey.AccessKeyId,AWS_SECRET_ACCESS_KEY:AccessKey.SecretAccessKey}' --output json \
  | aws ssm put-parameter --name "$PARAM" --type SecureString --value file:///dev/stdin \
      --description "claude-box-operator key for Claude (start/stop/run on claude-box only)" >/dev/null
  echo "Access key created and stored in Parameter Store: $PARAM"
else
  echo "Access key already stored in $PARAM (not changed)"
fi
echo "Waiting for the machine to register with Systems Manager..."
for i in $(seq 1 30); do
  S=$(aws ssm describe-instance-information --filters Key=InstanceIds,Values=$IID --query 'InstanceInformationList[0].PingStatus' --output text 2>/dev/null || true)
  [ "$S" = "Online" ] && break; sleep 10
done
echo "Systems Manager: $S"
C=$(aws ssm send-command --instance-ids "$IID" --document-name AWS-RunShellScript \
  --parameters 'commands=["uname -sr","systemctl is-active claude-box-idle.timer","free -m | head -2"]' --query Command.CommandId --output text)
sleep 8
aws ssm get-command-invocation --command-id "$C" --instance-id "$IID" --query '[Status,StandardOutputContent]' --output text
