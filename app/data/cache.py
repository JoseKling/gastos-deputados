"""A small, persistent JSON cache for API responses."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any


class DiskCache:
    """Store JSON values under URL-based keys without external dependencies."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.directory / f"{digest}.json"

    def get(self, key: str, ttl_seconds: float | None = None, now: float | None = None):
        """Return a cached value, or None when it is missing or expired.

        A TTL of None means that the entry does not expire. This is useful for
        historical monthly responses, which are immutable for normal use.
        """
        try:
            with self._path(key).open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError, TypeError):
            return None

        if not isinstance(payload, dict) or payload.get("key") != key:
            return None

        try:
            fetched_at = float(payload["fetched_at"])
            if ttl_seconds is not None:
                current_time = time.time() if now is None else now
                if current_time - fetched_at >= ttl_seconds:
                    return None
            return payload["data"]
        except (KeyError, TypeError, ValueError):
            return None

    def set(self, key: str, data: Any) -> None:
        """Atomically write a value so concurrent Streamlit runs see valid JSON."""
        self.directory.mkdir(parents=True, exist_ok=True)
        payload = {
            "key": key,
            "fetched_at": time.time(),
            "data": data,
        }
        descriptor, temporary_path = tempfile.mkstemp(
            dir=self.directory,
            prefix=".tmp-",
            suffix=".json",
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, self._path(key))
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)
