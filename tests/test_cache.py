import tempfile
import unittest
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

    def test_invalid_cache_file_is_a_miss(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = DiskCache(directory)
            cache.set("key", {"dados": []})
            path = next(cache.directory.glob("*.json"))
            path.write_text("not json", encoding="utf-8")
            self.assertIsNone(cache.get("key"))


if __name__ == "__main__":
    unittest.main()
