import unittest

from app.data.loader import build_dataframe, iter_months, load_despesas


class FakeApi:
    def __init__(self):
        self.calls = []

    def get_despesas(self, deputy_id, year, month):
        self.calls.append((deputy_id, year, month))
        return [
            {
                "id": f"{deputy_id}-{year}-{month}",
                "valorLiquido": -10 if month == 1 else 20,
                "dataDocumento": f"{year}-{month:02d}-15",
            }
        ]


class LoaderTests(unittest.TestCase):
    def test_iter_months_crosses_year_boundary(self):
        self.assertEqual(
            list(iter_months(2023, 12, 2024, 2)),
            [(2023, 12), (2024, 1), (2024, 2)],
        )
        with self.assertRaises(ValueError):
            list(iter_months(2024, 2, 2024, 1))

    def test_loads_only_requested_months_and_normalizes_values(self):
        api = FakeApi()
        deputy = {
            "id": 7,
            "nome": "Maria",
            "siglaPartido": "ABC",
            "siglaUf": "DF",
        }
        records = load_despesas(api, deputy, 2024, 1, 2024, 2)
        self.assertEqual(api.calls, [(7, 2024, 1), (7, 2024, 2)])
        self.assertEqual(records[0]["nome"], "Maria")
        self.assertEqual(records[0]["partido"], "ABC")
        self.assertEqual(records[0]["uf"], "DF")

        df = build_dataframe(records)
        self.assertEqual(df["valorLiquido"].tolist(), [-10, 20])
        self.assertEqual(
            df["data"].dt.strftime("%Y-%m-%d").tolist(),
            ["2024-01-01", "2024-02-01"],
        )

    def test_applies_official_formula_without_erasing_valid_negatives(self):
        records = [
            {
                "tipoDespesa": "DIVULGAÇÃO DA ATIVIDADE PARLAMENTAR.",
                "valorDocumento": 51750,
                "valorGlosa": 0,
                "valorLiquido": -51750,
            },
            {
                "tipoDespesa": "COMBUSTÍVEIS E LUBRIFICANTES.",
                "valorDocumento": 200,
                "valorGlosa": 20,
                "valorLiquido": -180,
            },
            {
                "tipoDespesa": "PASSAGEM AÉREA - SIGEPA",
                "valorDocumento": -2176.45,
                "valorGlosa": 0,
                "valorLiquido": -2176.45,
            },
            {
                "tipoDespesa": "OUTRA DESPESA",
                "valorDocumento": -5000,
                "valorGlosa": 0,
                "valorLiquido": -5000,
            },
            {
                "tipoDespesa": "TELEFONIA",
                "valorDocumento": 100,
                "valorGlosa": 100,
                "valorLiquido": 0,
            },
            {
                "tipoDespesa": "OUTRA DESPESA",
                "valorDocumento": 80,
                "valorGlosa": 10,
                "valorLiquido": None,
            },
            {
                "tipoDespesa": "OUTRA DESPESA",
                "valorDocumento": 100,
                "valorGlosa": 9.5,
                "valorLiquido": 90.5,
            },
        ]

        df = build_dataframe(records)
        self.assertEqual(
            df["valorLiquido"].tolist(),
            [51750, 180, -2176.45, -5000, 0, 70, 90.5],
        )
        divulgation_total = df.groupby("tipoDespesa")["valorLiquido"].sum()[
            "DIVULGAÇÃO DA ATIVIDADE PARLAMENTAR."
        ]
        self.assertEqual(divulgation_total, 51750)


if __name__ == "__main__":
    unittest.main()
