#!/usr/bin/env bash
###############################################################################
# PII REDACTION GATEWAY - TYPESCRIPT/NODE SDK DEMO
#
# Installs Node 22+ (if needed), builds the TypeScript SDK, then runs
# samples/typescript/sample.ts natively (Node 22.18+ runs .ts directly).
#
# Prereqs:
#   - stack deployed (docker compose up -d, all containers healthy)
#   - repo on this machine (this script lives in demo/typescript/)
#
# Usage:
#   chmod +x run-demo.sh
#   export GATEWAY_API_KEY=<your-key>          # default: dev-local-key-change-me
#   export GATEWAY_URL=http://localhost:8080   # or http://<ec2-ip>:8080
#   ./run-demo.sh
###############################################################################

set -euo pipefail
cd "$(dirname "$0")"
REPO_ROOT="$(cd ../.. && pwd)"

GATEWAY_URL="${GATEWAY_URL:-http://localhost:8080}"
export GATEWAY_URL
export GATEWAY_API_KEY="${GATEWAY_API_KEY:-dev-local-key-change-me}"

banner() { echo; echo "============================================================"; echo "  $1"; echo "============================================================"; }

banner "0. Health check"
curl -s "${GATEWAY_URL}/v1/health" || { echo "gateway not reachable at ${GATEWAY_URL}"; exit 1; }
echo

banner "1. Node toolchain (need 22.18+ to run .ts natively)"
NODE_MAJOR=0
if command -v node >/dev/null 2>&1; then
  NODE_MAJOR=$(node -p "process.versions.node.split('.')[0]")
fi
if [ "$NODE_MAJOR" -lt 22 ]; then
  echo "node ${NODE_MAJOR} too old or missing - installing Node 22 via NodeSource"
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi
node --version

banner "2. Build the TypeScript SDK"
cd "${REPO_ROOT}/sdks/typescript"
npm install
npm run build

banner "3. Run the demo (9 steps)"
cd "${REPO_ROOT}/samples/typescript"
node sample.ts

echo
echo "Done. The same 9-step output is produced by every language sample."
