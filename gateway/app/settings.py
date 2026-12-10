"""Environment-driven settings for the gateway."""

import json
import os
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    def __init__(self) -> None:
        self.analyzer_url = os.environ.get(
            "ANALYZER_URL", "http://localhost:3001"
        ).rstrip("/")
        self.anonymizer_url = os.environ.get(
            "ANONYMIZER_URL", "http://localhost:3002"
        ).rstrip("/")
        self.image_redactor_url = os.environ.get(
            "IMAGE_REDACTOR_URL", "http://localhost:3003"
        ).rstrip("/")

        self.api_keys = {
            k.strip()
            for k in os.environ.get("GATEWAY_API_KEYS", "").split(",")
            if k.strip()
        }

        self.max_body_bytes = int(os.environ.get("MAX_BODY_BYTES", "5242880"))
        self.max_text_chars = int(os.environ.get("MAX_TEXT_CHARS", "100000"))

        self.upstream_timeout = float(
            os.environ.get("UPSTREAM_TIMEOUT_SECONDS", "60")
        )
        self.upstream_retries = int(os.environ.get("UPSTREAM_RETRIES", "2"))

        self.policies_file = os.environ.get(
            "POLICIES_FILE", str(Path(__file__).resolve().parent.parent.parent / "config" / "policies.yaml")
        )

        self.allow_inline_keys = _bool("ALLOW_INLINE_KEYS", True)
        self.deanon_keyring = self._load_keyring()

        self.enable_docs = _bool("ENABLE_DOCS", True)
        self.enable_demo = _bool("ENABLE_DEMO", True)
        self.log_level = os.environ.get("LOG_LEVEL", "INFO").upper()

    def _load_keyring(self) -> dict:
        """Load deanonymize keyring from file first, then DEANON_KEYRING env."""
        keyring_file = os.environ.get("KEYRING_FILE")
        if keyring_file and Path(keyring_file).is_file():
            with open(keyring_file, encoding="utf-8") as fh:
                return json.load(fh)
        raw = os.environ.get("DEANON_KEYRING", "").strip()
        if raw:
            return json.loads(raw)
        return {}


settings = Settings()
