import unittest

import pandas as pd

from app.data.anomalies import analyze_deputy_totals, analyze_expense_type


class AnomalyAnalysisTests(unittest.TestCase):
    def test_selected_type_has_its_own_distribution_and_upper_tail(self):
        df = pd.DataFrame(
            [
                {"tipoDespesa": "Combustível", "valorLiquido": 10},
                {"tipoDespesa": "Combustível", "valorLiquido": 20},
                {"tipoDespesa": "Combustível", "valorLiquido": 30},
                {"tipoDespesa": "Combustível", "valorLiquido": 1000},
                {"tipoDespesa": "Alimentação", "valorLiquido": 1000000},
            ]
        )

        selected, anomalies, mean, std = analyze_expense_type(
            df, "Combustível", 1.0
        )

        self.assertEqual(len(selected), 4)
        self.assertEqual(selected["tipoDespesa"].unique().tolist(), ["Combustível"])
        self.assertAlmostEqual(mean, 265.0)
        self.assertGreater(std, 0)
        self.assertEqual(anomalies["valorLiquido"].tolist(), [1000])
        self.assertTrue((anomalies["z_score"] > 1.0).all())

    def test_lower_tail_is_not_listed_as_above_threshold(self):
        df = pd.DataFrame(
            {
                "tipoDespesa": ["Transporte"] * 4,
                "valorLiquido": [-100, 10, 11, 12],
            }
        )

        _, anomalies, _, _ = analyze_expense_type(df, "Transporte", 1.0)

        self.assertTrue(anomalies.empty)

    def test_constant_values_have_no_anomalies(self):
        df = pd.DataFrame(
            {
                "tipoDespesa": ["Telefonia"] * 3,
                "valorLiquido": [50, 50, 50],
            }
        )

        selected, anomalies, _, std = analyze_expense_type(
            df, "Telefonia", 1.0
        )

        self.assertEqual(std, 0)
        self.assertTrue(selected["z_score"].isna().all())
        self.assertTrue(anomalies.empty)

    def test_deputy_mode_aggregates_category_totals_before_z_scores(self):
        df = pd.DataFrame(
            [
                {
                    "deputado_id": 1,
                    "deputado_label": "Maria (ABC-DF)",
                    "nome": "Maria",
                    "tipoDespesa": "Combustível",
                    "valorLiquido": 100,
                },
                {
                    "deputado_id": 1,
                    "deputado_label": "Maria (ABC-DF)",
                    "nome": "Maria",
                    "tipoDespesa": "Combustível",
                    "valorLiquido": 50,
                },
                {
                    "deputado_id": 2,
                    "deputado_label": "José (XYZ-SP)",
                    "nome": "José",
                    "tipoDespesa": "Combustível",
                    "valorLiquido": 200,
                },
                {
                    "deputado_id": 3,
                    "deputado_label": "Ana (DEF-DF)",
                    "nome": "Ana",
                    "tipoDespesa": "Combustível",
                    "valorLiquido": 300,
                },
                {
                    "deputado_id": 4,
                    "deputado_label": "João (GHI-RJ)",
                    "nome": "João",
                    "tipoDespesa": "Combustível",
                    "valorLiquido": 1000,
                },
                {
                    "deputado_id": 2,
                    "deputado_label": "José (XYZ-SP)",
                    "nome": "José",
                    "tipoDespesa": "Alimentação",
                    "valorLiquido": 9999,
                },
            ]
        )

        selected, anomalies, mean, _ = analyze_deputy_totals(
            df, "Combustível", 1.0
        )

        self.assertEqual(len(selected), 4)
        totals = selected.set_index("deputado_id")["valorLiquido"].to_dict()
        self.assertEqual(totals, {1: 150, 2: 200, 3: 300, 4: 1000})
        maria = selected.loc[selected["deputado_id"] == 1].iloc[0]
        self.assertEqual(maria["quantidade"], 2)
        self.assertAlmostEqual(mean, 412.5)
        self.assertEqual(anomalies["deputado_id"].tolist(), [4])
        self.assertEqual(anomalies["valorLiquido"].tolist(), [1000])


if __name__ == "__main__":
    unittest.main()
