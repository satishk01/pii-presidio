import os
import sys
from pathlib import Path

import pytest

GATEWAY_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = GATEWAY_ROOT.parent

os.environ.setdefault("GATEWAY_API_KEYS", "test-key")
os.environ.setdefault("POLICIES_FILE", str(REPO_ROOT / "config" / "policies.yaml"))
os.environ.setdefault("ALLOW_INLINE_KEYS", "true")
os.environ.setdefault("DEANON_KEYRING", '{"default": "WmZq4t7w!z%C&F)J"}')

sys.path.insert(0, str(GATEWAY_ROOT))


@pytest.fixture()
def api_key_headers():
    return {"X-API-Key": "test-key"}
