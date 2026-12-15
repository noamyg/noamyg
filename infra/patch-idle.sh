#!/bin/bash
# Push the idle-shutdown script from claude-box.yaml onto the running machine
# (user data only runs on first boot). Run in CloudShell from infra/.
set -euo pipefail
export AWS_REGION=eu-north-1
IID=$(aws cloudformation describe-stacks --stack-name claude-box --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text)
SECS=$(awk '/IdleSeconds:/{f=1} f&&/Default:/{print $2; exit}' claude-box.yaml)
B64=$(awk '/cat > \/usr\/local\/bin\/claude-box-idle/{f=1;next} /^          EOF/{if(f){f=0}} f' claude-box.yaml \
      | sed "s/^          //; s/\${IdleSeconds}/$SECS/g" | base64 -w0)
C=$(aws ssm send-command --instance-ids "$IID" --document-name AWS-RunShellScript \
  --parameters "commands=[\"echo $B64 | base64 -d > /usr/local/bin/claude-box-idle\",\"chmod 755 /usr/local/bin/claude-box-idle\",\"bash -n /usr/local/bin/claude-box-idle && grep -c orchestration /usr/local/bin/claude-box-idle\"]" \
  --query Command.CommandId --output text)
sleep 6
aws ssm get-command-invocation --command-id "$C" --instance-id "$IID" --query '[Status,StandardOutputContent]' --output text
