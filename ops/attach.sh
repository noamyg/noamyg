#!/usr/bin/env bash
# Step 2: once the ACM certificate is issued, attach it and the noamyg.com names to CloudFront.
set -uo pipefail
DIST=E3G0L0QCPDXSNO
CERT=arn:aws:acm:us-east-1:874285848382:certificate/3942f16a-9259-4f4d-972c-0abcc699c8db
echo "== waiting for certificate (up to ~30 min)"
aws acm wait certificate-validated --region us-east-1 --certificate-arn "$CERT" && echo "== certificate ISSUED" || { echo "== certificate not issued yet"; aws acm describe-certificate --region us-east-1 --certificate-arn $CERT --query Certificate.Status --output text; exit 1; }
aws cloudfront get-distribution-config --id $DIST > /tmp/cfg.json
ETAG=$(jq -r .ETag /tmp/cfg.json)
jq --arg cert "$CERT" '.DistributionConfig
  | .Aliases = {"Quantity":2,"Items":["www.noamyg.com","noamyg.com"]}
  | .ViewerCertificate = {"ACMCertificateArn":$cert,"SSLSupportMethod":"sni-only","MinimumProtocolVersion":"TLSv1.2_2021","CloudFrontDefaultCertificate":false}' /tmp/cfg.json > /tmp/new.json
aws cloudfront update-distribution --id $DIST --if-match "$ETAG" --distribution-config file:///tmp/new.json --query 'Distribution.[Status,DistributionConfig.Aliases.Items]' --output text && echo "== aliases attached"
echo "== waiting for deployment"
aws cloudfront wait distribution-deployed --id $DIST && echo "== DEPLOYED"
