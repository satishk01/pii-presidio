#!/usr/bin/env bash
###############################################################################
# PII REDACTION GATEWAY - .NET SDK DEMO
#
# Installs the .NET 8 SDK (if needed), then `dotnet run`s samples/dotnet,
# which references the local Presidio.Client project.
#
# Prereqs:
#   - stack deployed (docker compose up -d, all containers healthy)
#   - repo on this machine (this script lives in demo/dotnet/)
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

banner "1. .NET toolchain (need SDK 8.0+)"
if ! command -v dotnet >/dev/null 2>&1; then
  echo "installing dotnet-sdk-8.0 (Ubuntu feed)..."
  sudo apt-get update -qq && sudo apt-get install -y dotnet-sdk-8.0
fi
dotnet --version

banner "2. Run the demo (9 steps)"
cd "${REPO_ROOT}/samples/dotnet"
dotnet run

echo
echo "Done. The same 9-step output is produced by every language sample."
