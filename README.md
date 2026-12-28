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

API responses are stored as JSON files in `.cache/gastos-deputados/` (ignored by Git). The cache survives Streamlit restarts and is keyed by the complete request URL:

- only selected deputies and the selected months are requested;
- every pagination page is cached separately, so a missing page does not require re-downloading earlier pages;
- deputies are refreshed after 6 hours;
- historical deputy/month responses are reused indefinitely;
- the current or a future month is refreshed after 15 minutes.

Enable **Forçar download (ignorar cache)** in the sidebar to bypass cached responses and download fresh data. Set the `GASTOS_CACHE_DIR` environment variable to use a different cache directory.

## Tests

```bash
python -m unittest discover -s tests
```
