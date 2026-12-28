"""A small, persistent SQLite cache for JSON API responses."""

from __future__ import annotations

import json
import math
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

_DATABASE_FILENAME = "cache.sqlite3"
_METADATA_FIELDS = ("kind", "deputy_id", "year", "month", "page")


def _integer(value):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _metadata_from_key(key: str) -> dict:
    """Extract the small amount of metadata used by the cache index."""
    metadata = {field: None for field in _METADATA_FIELDS}
    metadata["kind"] = "unknown"
    if not isinstance(key, str):
        return metadata

    # TSE uses two URLs separated by a pipe as one cache key.
    urls = key.split("|")
    if len(urls) == 2 and all(urls):
        years = []
        for url in urls:
            match = re.search(r"_(?P<year>\d{4})\.zip$", urlparse(url).path)
            if match:
                years.append(int(match.group("year")))
        if any(
            "consulta_cand" in url or "bem_candidato" in url for url in urls
        ):
            metadata["kind"] = "tse_election"
            metadata["year"] = years[0] if years else None
        return metadata

    parsed = urlparse(key)
    query = parse_qs(parsed.query)
    path = parsed.path.rstrip("/")
    expense_match = re.search(r"/deputados/([^/]+)/despesas$", path)
    deputies_match = re.search(r"/deputados$", path)
    if expense_match:
        metadata["kind"] = "camara_expense_page"
        metadata["deputy_id"] = _integer(expense_match.group(1))
    elif deputies_match:
        metadata["kind"] = "camara_deputados_page"
    else:
        return metadata

    metadata["year"] = _integer(query.get("ano", [None])[0])
    metadata["month"] = _integer(query.get("mes", [None])[0])
    page = _integer(query.get("pagina", [None])[0])
    metadata["page"] = 1 if page is None else page
    return metadata


class DiskCache:
    """Store JSON values under URL-based keys in a local SQLite database."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.database_path = self.directory / _DATABASE_FILENAME
        # Keep a short alias for callers that want to inspect the database.
        self.db_path = self.database_path
        self._initialize()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(str(self.database_path), timeout=30)
        try:
            connection.execute("PRAGMA busy_timeout = 30000")
            yield connection
        finally:
            connection.close()

    def _initialize(self):
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cache_entries (
                    key          TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    fetched_at   REAL NOT NULL,
                    kind         TEXT NOT NULL DEFAULT 'unknown',
                    deputy_id    INTEGER,
                    year         INTEGER,
                    month        INTEGER,
                    page         INTEGER
                );

                CREATE INDEX IF NOT EXISTS idx_cache_entries_deputy_period
                    ON cache_entries (deputy_id, year, month);

                CREATE INDEX IF NOT EXISTS idx_cache_entries_kind_period
                    ON cache_entries (kind, year, month);

                CREATE TABLE IF NOT EXISTS cache_meta (
                    name  TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

            # Serialize the one-time legacy import across processes. The JSON
            # files are left untouched as a backup.
            connection.execute("BEGIN IMMEDIATE")
            try:
                marker = connection.execute(
                    "SELECT value FROM cache_meta WHERE name = ?",
                    ("legacy_json_imported",),
                ).fetchone()
                if marker is None:
                    self._import_legacy(connection)
                    connection.execute(
                        "INSERT OR REPLACE INTO cache_meta (name, value) "
                        "VALUES (?, ?)",
                        ("legacy_json_imported", "1"),
                    )
                connection.commit()
            except Exception:
                connection.rollback()
                raise

    def _import_legacy(self, connection):
        """Import valid entries written by the previous JSON-file backend."""
        for path in sorted(self.directory.glob("*.json")):
            if path.name.startswith(".tmp-"):
                continue
            try:
                with path.open("r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                if not isinstance(payload, dict):
                    continue
                key = payload["key"]
                if not isinstance(key, str) or "data" not in payload:
                    continue
                fetched_at = float(payload["fetched_at"])
                if not math.isfinite(fetched_at):
                    continue
                payload_json = json.dumps(payload["data"], ensure_ascii=False)
            except (KeyError, OSError, TypeError, ValueError, OverflowError):
                continue

            metadata = _metadata_from_key(key)
            connection.execute(
                """
                INSERT INTO cache_entries (
                    key, payload_json, fetched_at, kind,
                    deputy_id, year, month, page
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    fetched_at = excluded.fetched_at,
                    kind = excluded.kind,
                    deputy_id = excluded.deputy_id,
                    year = excluded.year,
                    month = excluded.month,
                    page = excluded.page
                WHERE excluded.fetched_at > cache_entries.fetched_at
                """,
                (
                    key,
                    payload_json,
                    fetched_at,
                    metadata["kind"],
                    metadata["deputy_id"],
                    metadata["year"],
                    metadata["month"],
                    metadata["page"],
                ),
            )

    def get(self, key: str, ttl_seconds: float | None = None, now: float | None = None):
        """Return a cached value, or None when it is missing or expired.

        A TTL of None means that the entry does not expire. This is useful for
        historical monthly responses, which are immutable for normal use.
        """
        try:
            with self._connection() as connection:
                row = connection.execute(
                    "SELECT payload_json, fetched_at FROM cache_entries "
                    "WHERE key = ?",
                    (key,),
                ).fetchone()
        except (OSError, sqlite3.Error):
            return None

        if row is None:
            return None

        try:
            fetched_at = float(row[1])
            if ttl_seconds is not None:
                current_time = time.time() if now is None else now
                if current_time - fetched_at >= ttl_seconds:
                    return None
            return json.loads(row[0])
        except (TypeError, ValueError, OverflowError):
            return None

    def set(self, key: str, data: Any, metadata=None) -> None:
        """Insert or replace a value and its searchable metadata atomically."""
        payload_json = json.dumps(data, ensure_ascii=False)
        values = _metadata_from_key(key)
        if metadata:
            for field in _METADATA_FIELDS:
                if field in metadata:
                    values[field] = metadata[field]

        with self._connection() as connection:
            with connection:
                connection.execute(
                    """
                    INSERT INTO cache_entries (
                        key, payload_json, fetched_at, kind,
                        deputy_id, year, month, page
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        payload_json = excluded.payload_json,
                        fetched_at = excluded.fetched_at,
                        kind = excluded.kind,
                        deputy_id = excluded.deputy_id,
                        year = excluded.year,
                        month = excluded.month,
                        page = excluded.page
                    """,
                    (
                        key,
                        payload_json,
                        time.time(),
                        values["kind"],
                        values["deputy_id"],
                        values["year"],
                        values["month"],
                        values["page"],
                    ),
                )

    def find(self, *, kind=None, deputy_id=None, year=None, month=None, page=None):
        """Return metadata for entries matching the supplied index filters."""
        filters = {
            "kind": kind,
            "deputy_id": deputy_id,
            "year": year,
            "month": month,
            "page": page,
        }
        clauses = []
        params = []
        for column, value in filters.items():
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(value)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT key, fetched_at, kind, deputy_id, year, month, page "
                f"FROM cache_entries{where} ORDER BY key",
                params,
            ).fetchall()

        return [
            {
                "key": row[0],
                "fetched_at": row[1],
                "kind": row[2],
                "deputy_id": row[3],
                "year": row[4],
                "month": row[5],
                "page": row[6],
            }
            for row in rows
        ]
