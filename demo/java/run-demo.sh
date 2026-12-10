#!/usr/bin/env bash
###############################################################################
# PII REDACTION GATEWAY - JAVA SDK DEMO
#
# Installs a JDK (if needed), downloads the Jackson dependency jars, compiles
# the SDK + sample, and runs it.
#
# Prereqs:
#   - stack deployed (docker compose up -d, all containers healthy)
#   - repo on this machine (this script lives in demo/java/)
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

banner "1. JDK toolchain (need 11+)"
if ! command -v javac >/dev/null 2>&1; then
  echo "installing openjdk-17..."
  sudo apt-get update -qq && sudo apt-get install -y openjdk-17-jdk-headless
fi
javac -version

banner "2. Compile + run the demo (9 steps)"
cd "${REPO_ROOT}/samples/java"
bash run.sh

echo
echo "Done. The same 9-step output is produced by every language sample."
