import tempfile
import unittest

from app.data.api import CamaraApi


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def get(self, url, timeout):
        self.calls.append(url)
        return FakeResponse(self.handler(url))


class CamaraApiTests(unittest.TestCase):
    def test_month_is_downloaded_once_and_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            session = FakeSession(
                lambda url: {"dados": [{"url": url}], "links": []}
            )
            api = CamaraApi(
                cache_dir=directory,
                session=session,
                api_base="https://api.test",
            )

            first = api.get_despesas(42, 2024, 1)
            second = api.get_despesas(42, 2024, 1)
            self.assertEqual(first, second)
            self.assertEqual(len(session.calls), 1)

            api.get_despesas(42, 2024, 2)
            self.assertEqual(len(session.calls), 2)

    def test_cache_is_shared_between_api_instances(self):
        with tempfile.TemporaryDirectory() as directory:
            first_session = FakeSession(
                lambda url: {"dados": [{"id": "cached"}], "links": []}
            )
            first_api = CamaraApi(
                cache_dir=directory,
                session=first_session,
                api_base="https://api.test",
            )
            first_api.get_despesas(42, 2024, 1)

            second_session = FakeSession(
                lambda url: self.fail("A cached response should not be downloaded again")
            )
            second_api = CamaraApi(
                cache_dir=directory,
                session=second_session,
                api_base="https://api.test",
            )
            records = second_api.get_despesas(42, 2024, 1)
            self.assertEqual(records, [{"id": "cached"}])
            self.assertEqual(second_session.calls, [])

    def test_pagination_pages_are_cached_individually(self):
        next_url = (
            "https://api.test/deputados/42/despesas?"
            "ano=2024&mes=1&itens=100&formato=json&pagina=2"
        )

        def handler(url):
            if url == next_url:
                return {"dados": [{"id": 2}], "links": []}
            return {
                "dados": [{"id": 1}],
                "links": [{"rel": "next", "href": next_url}],
            }

        with tempfile.TemporaryDirectory() as directory:
            session = FakeSession(handler)
            api = CamaraApi(
                cache_dir=directory,
                session=session,
                api_base="https://api.test",
            )
            records = api.get_despesas(42, 2024, 1)
            self.assertEqual([record["id"] for record in records], [1, 2])
            self.assertEqual(len(session.calls), 2)

            records_again = api.get_despesas(42, 2024, 1)
            self.assertEqual(records_again, records)
            self.assertEqual(len(session.calls), 2)

    def test_refresh_bypasses_cached_response(self):
        with tempfile.TemporaryDirectory() as directory:
            session = FakeSession(lambda url: {"dados": [], "links": []})
            api = CamaraApi(
                cache_dir=directory,
                refresh=True,
                session=session,
                api_base="https://api.test",
            )
            api.get_despesas(42, 2024, 1)
            api.get_despesas(42, 2024, 1)
            self.assertEqual(len(session.calls), 2)


if __name__ == "__main__":
    unittest.main()
