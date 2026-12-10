#!/usr/bin/env bash
# noamyg.com hosting setup: private S3 + CloudFront (OAC) + ACM + GitHub OIDC deploy role.
# Re-runnable. Prints a summary at the end and saves it to ~/noamyg-setup.txt
set -uo pipefail
REGION=eu-north-1
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET="noamyg-site-${ACCOUNT}"
REPO="noamyg/noamyg"
ROLE="noamyg-github-deploy"
OUT=~/noamyg-setup.txt
log(){ echo "== $*"; }

log "account $ACCOUNT region $REGION bucket $BUCKET"

# 1. Bucket (private)
if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  aws s3api create-bucket --bucket "$BUCKET" --region $REGION --create-bucket-configuration LocationConstraint=$REGION >/dev/null && log "bucket created"
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-ownership-controls --bucket "$BUCKET" --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
aws s3api put-bucket-encryption --bucket "$BUCKET" --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
log "bucket private: $(aws s3api get-public-access-block --bucket $BUCKET --query 'PublicAccessBlockConfiguration.RestrictPublicBuckets' --output text)"

# 2. ACM certificate in us-east-1 (required by CloudFront)
CERT=$(aws acm list-certificates --region us-east-1 --query "CertificateSummaryList[?DomainName=='www.noamyg.com'].CertificateArn | [0]" --output text 2>&1)
if [[ "$CERT" == "None" || -z "$CERT" ]]; then
  CERT=$(aws acm request-certificate --region us-east-1 --domain-name www.noamyg.com --subject-alternative-names noamyg.com --validation-method DNS --query CertificateArn --output text 2>&1)
  log "cert requested"; sleep 8
fi
log "cert: $CERT"

# 3. CloudFront OAC + distribution
OAC=$(aws cloudfront list-origin-access-controls --query "OriginAccessControlList.Items[?Name=='noamyg-site-oac'].Id | [0]" --output text)
if [[ "$OAC" == "None" || -z "$OAC" ]]; then
  OAC=$(aws cloudfront create-origin-access-control --origin-access-control-config Name=noamyg-site-oac,SigningProtocol=sigv4,SigningBehavior=always,OriginAccessControlOriginType=s3 --query OriginAccessControl.Id --output text)
  log "oac created"
fi
DIST=$(aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='noamyg.com site'].Id | [0]" --output text)
if [[ "$DIST" == "None" || -z "$DIST" ]]; then
  cat > /tmp/dist.json <<JSON
{
  "CallerReference": "noamyg-$(date +%s)",
  "Comment": "noamyg.com site",
  "Enabled": true,
  "DefaultRootObject": "index.html",
  "HttpVersion": "http2and3",
  "IsIPV6Enabled": true,
  "PriceClass": "PriceClass_All",
  "Origins": {"Quantity": 1, "Items": [{
    "Id": "s3-site",
    "DomainName": "${BUCKET}.s3.${REGION}.amazonaws.com",
    "OriginAccessControlId": "${OAC}",
    "S3OriginConfig": {"OriginAccessIdentity": ""}
  }]},
  "DefaultCacheBehavior": {
    "TargetOriginId": "s3-site",
    "ViewerProtocolPolicy": "redirect-to-https",
    "AllowedMethods": {"Quantity": 2, "Items": ["GET","HEAD"], "CachedMethods": {"Quantity": 2, "Items": ["GET","HEAD"]}},
    "Compress": true,
    "CachePolicyId": "658327ea-f89d-4fab-a63d-7e88639e58f6"
  },
  "CustomErrorResponses": {"Quantity": 2, "Items": [
    {"ErrorCode": 403, "ResponsePagePath": "/index.html", "ResponseCode": "404", "ErrorCachingMinTTL": 60},
    {"ErrorCode": 404, "ResponsePagePath": "/index.html", "ResponseCode": "404", "ErrorCachingMinTTL": 60}
  ]}
}
JSON
  DIST=$(aws cloudfront create-distribution --distribution-config file:///tmp/dist.json --query Distribution.Id --output text) && log "distribution created"
fi
DOMAIN=$(aws cloudfront get-distribution --id "$DIST" --query Distribution.DomainName --output text)
log "distribution $DIST $DOMAIN"

# 4. Bucket policy: only this distribution may read
cat > /tmp/policy.json <<JSON
{"Version":"2012-10-17","Statement":[{"Sid":"CloudFrontRead","Effect":"Allow","Principal":{"Service":"cloudfront.amazonaws.com"},"Action":"s3:GetObject","Resource":"arn:aws:s3:::${BUCKET}/*","Condition":{"StringEquals":{"AWS:SourceArn":"arn:aws:cloudfront::${ACCOUNT}:distribution/${DIST}"}}}]}
JSON
aws s3api put-bucket-policy --bucket "$BUCKET" --policy file:///tmp/policy.json && log "bucket policy set"

# 5. GitHub OIDC provider + deploy role
OIDC_ARN="arn:aws:iam::${ACCOUNT}:oidc-provider/token.actions.githubusercontent.com"
if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$OIDC_ARN" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com --client-id-list sts.amazonaws.com >/dev/null && log "oidc provider created"
fi
cat > /tmp/trust.json <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"${OIDC_ARN}"},"Action":"sts:AssumeRoleWithWebIdentity","Condition":{"StringEquals":{"token.actions.githubusercontent.com:aud":"sts.amazonaws.com","token.actions.githubusercontent.com:sub":"repo:${REPO}:ref:refs/heads/master"}}}]}
JSON
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document file:///tmp/trust.json >/dev/null && log "role created"
else
  aws iam update-assume-role-policy --role-name "$ROLE" --policy-document file:///tmp/trust.json
fi
cat > /tmp/perm.json <<JSON
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["s3:ListBucket"],"Resource":"arn:aws:s3:::${BUCKET}"},
 {"Effect":"Allow","Action":["s3:PutObject","s3:DeleteObject","s3:GetObject"],"Resource":"arn:aws:s3:::${BUCKET}/*"},
 {"Effect":"Allow","Action":["cloudfront:CreateInvalidation","cloudfront:GetInvalidation"],"Resource":"arn:aws:cloudfront::${ACCOUNT}:distribution/${DIST}"}]}
JSON
aws iam put-role-policy --role-name "$ROLE" --policy-name deploy-site --policy-document file:///tmp/perm.json && log "role policy set"
ROLE_ARN=$(aws iam get-role --role-name "$ROLE" --query Role.Arn --output text)

# 6. Summary
{
echo "ACCOUNT=$ACCOUNT"
echo "BUCKET=$BUCKET"
echo "DIST=$DIST"
echo "DOMAIN=$DOMAIN"
echo "ROLE_ARN=$ROLE_ARN"
echo "CERT=$CERT"
aws acm describe-certificate --region us-east-1 --certificate-arn "$CERT" --query "Certificate.[Status, DomainValidationOptions[].ResourceRecord.[Name,Value]]" --output text 2>&1
} | tee $OUT
