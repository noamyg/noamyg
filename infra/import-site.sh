#!/bin/bash
# Run once in AWS CloudShell (noamyg project, eu-north-1). Adopts the existing
# site resources into the CloudFormation stack "noamyg-site". Nothing is recreated.
set -euo pipefail
export AWS_REGION=eu-north-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
[ "$ACCT" = "874285848382" ] || { echo "Wrong account: $ACCT"; exit 1; }
# Clean up a half-made stack from an earlier failed attempt.
ST=$(aws cloudformation describe-stacks --stack-name noamyg-site --query 'Stacks[0].StackStatus' --output text 2>/dev/null || true)
if [ "$ST" = "REVIEW_IN_PROGRESS" ]; then aws cloudformation delete-stack --stack-name noamyg-site; aws cloudformation wait stack-delete-complete --stack-name noamyg-site; fi
# An IMPORT may not add Outputs, so import a copy without them, then add them with a normal update.
sed '/^Outputs:/,$d' site.yaml > /tmp/site-import.yaml
OAC=$(aws cloudfront list-origin-access-controls --query "OriginAccessControlList.Items[?Name=='noamyg-site-oac'].Id" --output text)
OIDC="arn:aws:iam::$ACCT:oidc-provider/token.actions.githubusercontent.com"
cat > /tmp/import.json <<J
[
 {"ResourceType":"AWS::S3::Bucket","LogicalResourceId":"SiteBucket","ResourceIdentifier":{"BucketName":"noamyg-site-$ACCT"}},
 {"ResourceType":"AWS::CloudFront::OriginAccessControl","LogicalResourceId":"SiteOAC","ResourceIdentifier":{"Id":"$OAC"}},
 {"ResourceType":"AWS::CloudFront::Distribution","LogicalResourceId":"SiteDistribution","ResourceIdentifier":{"Id":"E3G0L0QCPDXSNO"}},
 {"ResourceType":"AWS::S3::BucketPolicy","LogicalResourceId":"SiteBucketPolicy","ResourceIdentifier":{"Bucket":"noamyg-site-$ACCT"}},
 {"ResourceType":"AWS::IAM::OIDCProvider","LogicalResourceId":"GitHubOIDCProvider","ResourceIdentifier":{"Arn":"$OIDC"}},
 {"ResourceType":"AWS::IAM::Role","LogicalResourceId":"DeployRole","ResourceIdentifier":{"RoleName":"noamyg-github-deploy"}}
]
J
aws cloudformation create-change-set --stack-name noamyg-site --change-set-name adopt-existing \
  --change-set-type IMPORT --resources-to-import file:///tmp/import.json \
  --template-body file:///tmp/site-import.yaml --capabilities CAPABILITY_NAMED_IAM >/dev/null
aws cloudformation wait change-set-create-complete --stack-name noamyg-site --change-set-name adopt-existing
aws cloudformation execute-change-set --stack-name noamyg-site --change-set-name adopt-existing
aws cloudformation wait stack-import-complete --stack-name noamyg-site
aws cloudformation deploy --stack-name noamyg-site --template-file site.yaml --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
echo "Imported. Checking that the template matches what is live..."
D=$(aws cloudformation detect-stack-drift --stack-name noamyg-site --query StackDriftDetectionId --output text)
sleep 20
aws cloudformation describe-stack-drift-detection-status --stack-drift-detection-id "$D" --query '[DetectionStatus,StackDriftStatus]' --output text
aws cloudformation describe-stack-resource-drifts --stack-name noamyg-site \
  --stack-resource-drift-status-filters MODIFIED DELETED \
  --query 'StackResourceDrifts[].[LogicalResourceId,PropertyDifferences[].PropertyPath]' --output json
