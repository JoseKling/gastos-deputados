import unittest

from app.data.patrimony import build_evolution, match_candidate, normalize_name


def candidate(candidate_id, year, name, uf="SP", party="ABC"):
    return {
        "id": candidate_id,
        "ano": year,
        "nome": name,
        "nome_urna": name,
        "nome_normalizado": normalize_name(name),
        "partido": party,
        "uf": uf,
        "situacao": "ELEITO",
    }


def asset(candidate_id, value, description="Imóvel"):
    return {
        "candidato_id": candidate_id,
        "ordem": 1,
        "tipo": "Imóveis",
        "descricao": description,
        "valor": value,
        "data_atualizacao": "01/01/2022",
        "hora_atualizacao": "12:00:00",
    }


class PatrimonyTests(unittest.TestCase):
    def test_normalizes_accents_and_punctuation(self):
        self.assertEqual(normalize_name("  José da-Silva, Filho "), "JOSE DA SILVA Filho".upper())

    def test_builds_totals_and_asset_rows_for_each_election(self):
        source = candidate("new", 2022, "José da Silva")
        old = candidate("old", 2018, "JOSE DA SILVA")
        elections = [
            {
                "ano": 2022,
                "candidatos": [source],
                "bens": [asset("new", 200.0, "Conta")],
            },
            {
                "ano": 2018,
                "candidatos": [old],
                "bens": [asset("old", 100.5), asset("old", 50.25, "Veículo")],
            },
        ]

        rows = build_evolution(source, elections)

        self.assertEqual([row["ano"] for row in rows], [2018, 2022])
        self.assertEqual(rows[0]["patrimonio"], 150.75)
        self.assertEqual(rows[0]["quantidade_bens"], 2)
        self.assertEqual(rows[0]["bens"][1]["descricao"], "Veículo")
        self.assertEqual(rows[1]["candidato_id"], "new")
        self.assertEqual(rows[1]["patrimonio"], 200.0)

    def test_unmatched_election_is_not_treated_as_zero(self):
        source = candidate("new", 2022, "José da Silva")
        other = candidate("other", 2018, "Outra Pessoa")
        rows = build_evolution(
            source,
            [{"ano": 2018, "candidatos": [other], "bens": []}],
        )

        self.assertIsNone(rows[0]["patrimonio"])
        self.assertIsNone(rows[0]["quantidade_bens"])
        self.assertEqual(rows[0]["status"], "nao_localizado")
        self.assertEqual(rows[0]["bens"], [])

    def test_flags_changed_uf_and_ambiguous_names(self):
        source = candidate("new", 2022, "José da Silva", uf="SP")
        changed_uf = candidate("old", 2018, "José da Silva", uf="RJ")
        match, status = match_candidate(source, [changed_uf], election_year=2018)
        self.assertEqual(match["id"], "old")
        self.assertEqual(status, "uf_alterada")

        duplicate = candidate("duplicate", 2018, "José da Silva", uf="RJ")
        match, status = match_candidate(source, [changed_uf, duplicate], election_year=2018)
        self.assertIsNone(match)
        self.assertEqual(status, "ambiguo")


if __name__ == "__main__":
    unittest.main()
