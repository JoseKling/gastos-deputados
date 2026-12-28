import csv
import io
import tempfile
import unittest
import zipfile

from app.data.tse import TseApi


CANDIDATE_FIELDS = [
    "SQ_CANDIDATO",
    "NM_CANDIDATO",
    "NM_URNA_CANDIDATO",
    "DS_CARGO",
    "SG_PARTIDO",
    "SG_UF",
    "DS_SIT_TOT_TURNO",
    "NR_CPF_CANDIDATO",
]
ASSET_FIELDS = [
    "SQ_CANDIDATO",
    "NR_ORDEM_BEM_CANDIDATO",
    "DS_TIPO_BEM_CANDIDATO",
    "DS_BEM_CANDIDATO",
    "VR_BEM_CANDIDATO",
    "DT_ULT_ATUAL_BEM_CANDIDATO",
    "HH_ULT_ATUAL_BEM_CANDIDATO",
]


def make_zip(prefix, year, fields, rows):
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=fields,
        delimiter=";",
        quotechar='"',
        quoting=csv.QUOTE_ALL,
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            f"{prefix}_{year}_BRASIL.csv",
            output.getvalue().encode("latin1"),
        )
    return buffer.getvalue()


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self, files):
        self.files = files
        self.calls = []

    def get(self, url, timeout):
        self.calls.append(url)
        return FakeResponse(self.files[url])


class TseApiTests(unittest.TestCase):
    def setUp(self):
        self.base_url = "https://tse.test"
        self.candidate_url = (
            f"{self.base_url}/consulta_cand/consulta_cand_2022.zip"
        )
        self.asset_url = f"{self.base_url}/bem_candidato/bem_candidato_2022.zip"
        candidate_rows = [
            {
                "SQ_CANDIDATO": "1",
                "NM_CANDIDATO": "José da Silva",
                "NM_URNA_CANDIDATO": "JOSÉ",
                "DS_CARGO": "DEPUTADO FEDERAL",
                "SG_PARTIDO": "ABC",
                "SG_UF": "SP",
                "DS_SIT_TOT_TURNO": "ELEITO",
                "NR_CPF_CANDIDATO": "00000000000",
            },
            {
                "SQ_CANDIDATO": "2",
                "NM_CANDIDATO": "Maria Souza",
                "NM_URNA_CANDIDATO": "MARIA",
                "DS_CARGO": "DEPUTADO FEDERAL",
                "SG_PARTIDO": "XYZ",
                "SG_UF": "RJ",
                "DS_SIT_TOT_TURNO": "NÃO ELEITO",
            },
            {
                "SQ_CANDIDATO": "3",
                "NM_CANDIDATO": "Fora do Escopo",
                "DS_CARGO": "DEPUTADO ESTADUAL",
                "SG_UF": "SP",
            },
        ]
        asset_rows = [
            {
                "SQ_CANDIDATO": "1",
                "NR_ORDEM_BEM_CANDIDATO": "1",
                "DS_TIPO_BEM_CANDIDATO": "Imóveis",
                "DS_BEM_CANDIDATO": "Imóvel",
                "VR_BEM_CANDIDATO": "1.000,50",
                "DT_ULT_ATUAL_BEM_CANDIDATO": "01/01/2022",
                "HH_ULT_ATUAL_BEM_CANDIDATO": "12:00:00",
            },
            {
                "SQ_CANDIDATO": "1",
                "NR_ORDEM_BEM_CANDIDATO": "2",
                "DS_TIPO_BEM_CANDIDATO": "Aplicações",
                "DS_BEM_CANDIDATO": "Conta",
                "VR_BEM_CANDIDATO": "250,25",
            },
            {
                "SQ_CANDIDATO": "3",
                "NR_ORDEM_BEM_CANDIDATO": "1",
                "DS_BEM_CANDIDATO": "Não incluir",
                "VR_BEM_CANDIDATO": "9.999,99",
            },
        ]
        self.files = {
            self.candidate_url: make_zip(
                "consulta_cand", 2022, CANDIDATE_FIELDS, candidate_rows
            ),
            self.asset_url: make_zip(
                "bem_candidato", 2022, ASSET_FIELDS, asset_rows
            ),
        }

    def make_api(self, directory, session, refresh=False):
        return TseApi(
            cache_dir=directory,
            session=session,
            refresh=refresh,
            base_url=self.base_url,
        )

    def test_reads_federal_candidates_and_only_their_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            session = FakeSession(self.files)
            api = self.make_api(directory, session)
            payload = api.get_federal_election(2022)

            self.assertEqual(len(payload["candidatos"]), 2)
            self.assertEqual(
                {candidate["id"] for candidate in payload["candidatos"]},
                {"1", "2"},
            )
            self.assertEqual(len(payload["bens"]), 2)
            self.assertEqual(payload["bens"][0]["valor"], 1000.50)
            self.assertEqual(payload["bens"][1]["valor"], 250.25)
            self.assertNotIn("NR_CPF_CANDIDATO", payload["candidatos"][0])
            self.assertEqual(len(session.calls), 2)

    def test_processed_election_is_reused_from_disk_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            first_session = FakeSession(self.files)
            first_api = self.make_api(directory, first_session)
            expected = first_api.get_federal_election(2022)

            second_session = FakeSession({})
            second_api = self.make_api(directory, second_session)
            actual = second_api.get_federal_election(2022)

            self.assertEqual(actual, expected)
            self.assertEqual(second_session.calls, [])

    def test_refresh_bypasses_processed_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            session = FakeSession(self.files)
            api = self.make_api(directory, session)
            api.get_federal_election(2022)
            refreshing_api = self.make_api(directory, session, refresh=True)
            refreshing_api.get_federal_election(2022)

            self.assertEqual(len(session.calls), 4)


if __name__ == "__main__":
    unittest.main()
