import unittest

import pandas as pd

from app.utils import (
    format_deputy_label,
    summarize_by_party,
    summarize_expense_types,
    with_deputy_labels,
)


class DeputyLabelTests(unittest.TestCase):
    def test_label_includes_party_and_state(self):
        self.assertEqual(
            format_deputy_label("Maria", "ABC", "DF"),
            "Maria (ABC-DF)",
        )

    def test_label_has_explicit_fallbacks(self):
        self.assertEqual(
            format_deputy_label(None, None, None),
            "Nome não informado (Sem partido-Sem UF)",
        )

    def test_dataframe_labels_do_not_change_source(self):
        df = pd.DataFrame(
            [
                {"nome": "Maria", "partido": "ABC", "uf": "DF"},
                {"nome": "José", "partido": None, "uf": None},
            ]
        )
        labelled = with_deputy_labels(df)
        self.assertEqual(
            labelled["deputado_label"].tolist(),
            ["Maria (ABC-DF)", "José (Sem partido-Sem UF)"],
        )
        self.assertNotIn("deputado_label", df.columns)


class PartySummaryTests(unittest.TestCase):
    def test_average_uses_distinct_parliamentarians(self):
        df = pd.DataFrame(
            [
                {"partido": "ABC", "deputado_id": 1, "valorLiquido": 100},
                {"partido": "ABC", "deputado_id": 1, "valorLiquido": 50},
                {"partido": "ABC", "deputado_id": 2, "valorLiquido": 150},
                {"partido": "XYZ", "deputado_id": 3, "valorLiquido": 200},
            ]
        )

        summary = summarize_by_party(df).set_index("Partido")
        self.assertEqual(summary.loc["ABC", "Parlamentares"], 2)
        self.assertEqual(summary.loc["ABC", "Valor Total"], 300)
        self.assertEqual(summary.loc["ABC", "Gasto médio por parlamentar"], 150)
        self.assertEqual(summary.loc["XYZ", "Gasto médio por parlamentar"], 200)


class ExpenseTypeSummaryTests(unittest.TestCase):
    def test_groups_totals_and_counts_by_type(self):
        df = pd.DataFrame(
            [
                {"tipoDespesa": "Combustível", "valorLiquido": 100},
                {"tipoDespesa": "Combustível", "valorLiquido": 50},
                {"tipoDespesa": "Alimentação", "valorLiquido": 200},
            ]
        )

        summary = summarize_expense_types(df).set_index("Tipo")
        self.assertEqual(summary.loc["Combustível", "Valor Total"], 150)
        self.assertEqual(summary.loc["Combustível", "Quantidade"], 2)
        self.assertEqual(summary.loc["Alimentação", "Valor Total"], 200)
        self.assertEqual(summary.loc["Alimentação", "Quantidade"], 1)


if __name__ == "__main__":
    unittest.main()
