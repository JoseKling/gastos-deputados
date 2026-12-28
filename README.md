# Gastos Deputados

A Streamlit dashboard for exploring Brazilian federal deputies' CEAP expenses using the [Câmara dos Deputados open-data API](https://dadosabertos.camara.leg.br/).

## Run locally

From the repository root, with Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app/main.py
```

Open the local URL printed by Streamlit (normally <http://localhost:8501>). On Windows, activate the environment with `.venv\Scripts\activate` instead.

The application is split into:

- `app/main.py` — sidebar, data-loading workflow, and view routing;
- `app/data/` — API requests, persistent caching, and DataFrame preparation;
- `app/views/` — the individual dashboard sections.

## Local cache

API responses are stored as JSON payloads in the SQLite database
`.cache/gastos-deputados/cache.sqlite3` (ignored by Git). The cache survives
Streamlit restarts and is keyed by the complete request URL. The same database
contains metadata and indexes for lookup by deputy, year, and month. Existing
JSON cache files are imported once and left in place as a backup:

- only selected deputies and the selected months are requested;
- every pagination page is cached separately, so a missing page does not require re-downloading earlier pages;
- deputies are refreshed after 6 hours;
- historical deputy/month responses are reused indefinitely;
- the current or a future month is refreshed after 15 minutes.

Enable **Forçar download (ignorar cache)** in the sidebar to bypass cached responses and download fresh data. Set the `GASTOS_CACHE_DIR` environment variable to use a different cache directory.

## Evolução patrimonial (TSE)

A aba **💼 Patrimônio** consulta os arquivos públicos oficiais do TSE
(`consulta_cand_YYYY.zip` e `bem_candidato_YYYY.zip`) para deputados federais.
Ela permite:

- selecionar vários candidatos para comparar a evolução do patrimônio em um gráfico;
- selecionar um único candidato para inspecionar a lista de bens de cada eleição;
- filtrar a lista por UF, nome ou partido e escolher as eleições da comparação.

Os dados processados são mantidos no cache local por 24 horas. O botão **Forçar
download (ignorar cache)** da sidebar também atualiza estas consultas. Os valores
representam os bens declarados em cada eleição, não uma série anual contínua. Como
os identificadores sequenciais do TSE mudam entre eleições, a correspondência usa
nome normalizado, UF e, quando necessário, partido; revise os alertas exibidos na
tela antes de interpretar a série.

## Tests

```bash
python -m unittest discover -s tests
```
