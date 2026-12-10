#!/usr/bin/env bash
###############################################################################
# PII REDACTION GATEWAY - CURL DEMO
#
# Runs the full demo against a live gateway using only curl.
# No SDK, no language toolchain needed.
#
# Prereqs:
#   - stack deployed (docker compose up -d, all containers healthy)
#   - curl and jq installed:  sudo apt-get install -y curl jq
#   - API key: the value of GATEWAY_API_KEYS in .env
#
# Usage:
#   chmod +x run-demo.sh
#   export GATEWAY_API_KEY=<your-key>          # default: dev-local-key-change-me
#   export GATEWAY_URL=http://localhost:8080   # or http://<ec2-ip>:8080
#   ./run-demo.sh
###############################################################################

set -euo pipefail

GATEWAY_URL="${GATEWAY_URL:-http://localhost:8080}"
API_KEY="${GATEWAY_API_KEY:-dev-local-key-change-me}"
AUTH=(-H "X-API-Key: ${API_KEY}" -H "content-type: application/json")

banner() { echo; echo "============================================================"; echo "  $1"; echo "============================================================"; }

# jq is optional - fall back to cat so output still shows
jq_or_cat() { if command -v jq >/dev/null 2>&1; then jq "${1:-.}"; else cat; fi }

banner "0. Health check (no auth needed)"
curl -s "${GATEWAY_URL}/v1/health" | jq_or_cat
echo "NOTE: 'degraded' is OK if the image-redactor container is still starting."

banner "1. Policy profiles"
curl -s -H "X-API-Key: ${API_KEY}" "${GATEWAY_URL}/v1/policies" | jq_or_cat

banner "2. Redact a single text (policy: default)"
curl -s "${AUTH[@]}" \
  -d '{"text":"Hi, I am Priya Raman. Email priya.raman@acme-corp.com, phone +1-202-555-0173. SSN 449-72-1936, card 4111 1111 1111 1111.","policy":"default"}' \
  "${GATEWAY_URL}/v1/redact" | jq_or_cat '.text'

banner "3. Redact a batch (array in, array out)"
curl -s "${AUTH[@]}" \
  -d '{"text":["Contact Maria Garcia at maria.g@example.com","Server 10.0.0.254 failed at 14:32 UTC","Wire the funds to IBAN DE89370400440532013000"]}' \
  "${GATEWAY_URL}/v1/redact" | jq_or_cat '.texts'

banner "4. Redact a JSON document (every string scanned recursively)"
curl -s "${AUTH[@]}" \
  -d '{"data":{"customer":{"name":"Fatima Khan","email":"fatima.khan@shop.co"},"notes":"Called from 07700 900123 on Tuesday","order_total":149.99,"vip":true}}' \
  "${GATEWAY_URL}/v1/redact-json" | jq_or_cat '.data'

banner "5. Strict policy (max recall - also redacts dates/times)"
curl -s "${AUTH[@]}" \
  -d '{"text":"Q3 review on Friday for John Smith","policy":"strict"}' \
  "${GATEWAY_URL}/v1/redact" | jq_or_cat '.text'

banner "6. Reversible: encrypt -> deanonymize (server-side keyring)"
ENC=$(curl -s "${AUTH[@]}" \
  -d '{"text":"Patient John Smith, SSN 449-72-1936.","entities":["US_SSN"],"operators":{"US_SSN":{"type":"encrypt","key_ref":"default"}}}' \
  "${GATEWAY_URL}/v1/redact")
echo "encrypted: $(echo "$ENC" | jq_or_cat '.text')"
DEANON_BODY=$(echo "$ENC" | jq '{
  text: .text,
  deanonymizers: {"US_SSN":{"type":"decrypt","key_ref":"default"}},
  anonymizer_results: .results[0].items
}' 2>/dev/null || echo "")
if [ -n "$DEANON_BODY" ]; then
  curl -s "${AUTH[@]}" -d "$DEANON_BODY" "${GATEWAY_URL}/v1/deanonymize" | jq_or_cat '.text'
else
  echo "(jq required for the deanonymize step - install jq to run it)"
fi

banner "7. Redact an image (requires image-redactor backend 'up')"
HEALTH=$(curl -s "${GATEWAY_URL}/v1/health" || true)
if ! echo "$HEALTH" | grep -q '"image_redactor":"up"'; then
  echo "image-redactor backend is down - skipped (check /v1/health)"
elif [ -f ../../samples/data/pii-sample.png ]; then IMG=../../samples/data/pii-sample.png
elif [ -f samples/data/pii-sample.png ]; then IMG=samples/data/pii-sample.png
else IMG=""; fi
if [ -n "${IMG:-}" ]; then
  B64=$(base64 -w0 "$IMG" 2>/dev/null || base64 "$IMG")
  curl -s "${AUTH[@]}" -d "{\"image\":\"${B64}\"}" \
    "${GATEWAY_URL}/v1/redact-image" | jq_or_cat -r '.image' | base64 -d > /tmp/redacted.png \
    && echo "wrote /tmp/redacted.png" \
    || echo "image redaction call failed"
fi

banner "8. Discovery + auth enforcement"
echo -n "entities detectable: "
curl -s -H "X-API-Key: ${API_KEY}" "${GATEWAY_URL}/v1/entities?language=en" | jq_or_cat 'length'
echo -n "request without API key -> "
curl -s -o /dev/null -w "%{http_code}\n" -H "content-type: application/json" \
  -d '{"text":"hi"}' "${GATEWAY_URL}/v1/redact"

echo
echo "Demo complete. Browser UI: ${GATEWAY_URL}/  (paste the API key in the box)"
