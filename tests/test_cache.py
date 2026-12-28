import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.data.cache import DiskCache


class DiskCacheTests(unittest.TestCase):
    def test_round_trip_and_expiration(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = DiskCache(directory)
            key = "https://api.test/deputados"
            value = {"dados": [{"id": 1}]}
            with patch("app.data.cache.time.time", return_value=1000):
                cache.set(key, value)

            self.assertEqual(cache.get(key, ttl_seconds=10, now=1005), value)
            self.assertIsNone(cache.get(key, ttl_seconds=10, now=1010))
            self.assertEqual(cache.get(key, ttl_seconds=None, now=9999), value)

    def test_invalid_database_payload_is_a_miss(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = DiskCache(directory)
            cache.set("key", {"dados": []})
            with sqlite3.connect(cache.database_path) as connection:
                connection.execute(
                    "UPDATE cache_entries SET payload_json = 'not json' "
                    "WHERE key = ?",
                    ("key",),
                )
            self.assertIsNone(cache.get("key"))

    def test_legacy_json_is_imported_and_kept(self):
        with tempfile.TemporaryDirectory() as directory:
            key = (
                "https://api.test/deputados/42/despesas?"
                "ano=2024&mes=1&itens=100&formato=json"
            )
            value = {"dados": [{"id": 1}]}
            legacy_path = Path(directory) / "legacy.json"
            legacy_path.write_text(
                json.dumps(
                    {"key": key, "fetched_at": 1000, "data": value}
                ),
                encoding="utf-8",
            )

            cache = DiskCache(directory)

            self.assertEqual(
                cache.get(key, ttl_seconds=10, now=1005), value
            )
            self.assertIsNone(cache.get(key, ttl_seconds=10, now=1010))
            self.assertTrue(legacy_path.exists())
            self.assertTrue(cache.database_path.exists())

    def test_invalid_legacy_json_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "broken.json").write_text(
                "not json", encoding="utf-8"
            )
            cache = DiskCache(directory)
            self.assertIsNone(cache.get("key"))

    def test_find_uses_cache_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = DiskCache(directory)
            key = (
                "https://api.test/deputados/42/despesas?"
                "ano=2024&mes=1&itens=100&formato=json&pagina=2"
            )
            cache.set(key, {"dados": []})

            matches = cache.find(
                deputy_id=42, year=2024, month=1, page=2
            )

            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]["key"], key)
            self.assertEqual(matches[0]["kind"], "camara_expense_page")


if __name__ == "__main__":
    unittest.main()
