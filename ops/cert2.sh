#!/usr/bin/env bash
# www.noamyg.com is still a CNAME to GitHub, whose CAA blocks Amazon. A wildcard cert is CAA-checked at noamyg.com, which passed.
set -uo pipefail
DIST=E3G0L0QCPDXSNO
OLD=arn:aws:acm:us-east-1:874285848382:certificate/3942f16a-9259-4f4d-972c-0abcc699c8db
CERT=$(aws acm list-certificates --region us-east-1 --certificate-statuses PENDING_VALIDATION ISSUED --query "CertificateSummaryList[?DomainName=='noamyg.com'].CertificateArn | [0]" --output text)
if [[ "$CERT" == "None" || -z "$CERT" ]]; then
  CERT=$(aws acm request-certificate --region us-east-1 --domain-name noamyg.com --subject-alternative-names '*.noamyg.com' --validation-method DNS --query CertificateArn --output text)
  echo "== requested $CERT"; sleep 10
fi
aws acm describe-certificate --region us-east-1 --certificate-arn "$CERT" --query "Certificate.DomainValidationOptions[].[DomainName,ResourceRecord.Name,ResourceRecord.Value]" --output text
aws acm delete-certificate --region us-east-1 --certificate-arn "$OLD" 2>/dev/null && echo "== old failed cert deleted"
echo "== waiting for certificate"
aws acm wait certificate-validated --region us-east-1 --certificate-arn "$CERT" && echo "== certificate ISSUED" || { aws acm describe-certificate --region us-east-1 --certificate-arn $CERT --query 'Certificate.[Status,FailureReason]' --output text; exit 1; }
aws cloudfront get-distribution-config --id $DIST > /tmp/cfg.json
ETAG=$(jq -r .ETag /tmp/cfg.json)
jq --arg cert "$CERT" '.DistributionConfig
  | .Aliases = {"Quantity":2,"Items":["www.noamyg.com","noamyg.com"]}
  | .ViewerCertificate = {"ACMCertificateArn":$cert,"SSLSupportMethod":"sni-only","MinimumProtocolVersion":"TLSv1.2_2021","CloudFrontDefaultCertificate":false}' /tmp/cfg.json > /tmp/new.json
aws cloudfront update-distribution --id $DIST --if-match "$ETAG" --distribution-config file:///tmp/new.json --query 'Distribution.[Status,DistributionConfig.Aliases.Items]' --output text && echo "== aliases attached"
aws cloudfront wait distribution-deployed --id $DIST && echo "== DEPLOYED"
