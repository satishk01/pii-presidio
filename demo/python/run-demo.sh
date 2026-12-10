#!/usr/bin/env bash
###############################################################################
# PII REDACTION GATEWAY - PYTHON SDK DEMO
#
# Installs a Python toolchain (if needed) and runs samples/python/sample.py,
# which exercises the typed presidio-client SDK end to end.
#
# Prereqs:
#   - stack deployed (docker compose up -d, all containers healthy)
#   - repo on this machine (this script lives in demo/python/)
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

banner "1. Python toolchain"
if ! command -v python3 >/dev/null 2>&1; then
  echo "installing python3..."
  sudo apt-get update -qq && sudo apt-get install -y python3 python3-pip python3-venv
fi
python3 --version

VENV="${TMPDIR:-/tmp}/pii-demo-venv"
if [ ! -d "$VENV" ]; then
  echo "creating venv at $VENV"
  python3 -m venv "$VENV"
fi
# shellcheck disable=SC1091
source "$VENV/bin/activate"

echo "installing SDK deps (httpx, pydantic)"
pip install -q httpx pydantic

banner "2. Run the demo (9 steps)"
cd "${REPO_ROOT}/samples/python"
python sample.py

echo
echo "Done. The same 9-step output is produced by every language sample."
