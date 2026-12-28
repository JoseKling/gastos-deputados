# Gastos Deputados

## Purpose
Streamlit dashboard for Brazilian federal deputies' CEAP expenses, using the Câmara dos Deputados open-data API. Requires Python 3.10+.

## Map
- `app/main.py`: Streamlit entry point; sidebar, data-loading workflow and view routing.
- `app/config.py`: API endpoints, cache location (`GASTOS_CACHE_DIR`) and cache TTLs.
- `app/data/api.py`: Câmara API requests and pagination; `cache.py`: persistent JSON cache; `loader.py`: monthly records and DataFrame preparation.
- `app/data/tse.py`: TSE ZIP downloads; `patrimony.py`: candidate matching and declared-asset totals.
- `app/views/`: sidebar sections. `patrimony.py` uses the TSE helpers and accepts `refresh`; the other views consume the loaded DataFrame.
- `app/utils.py`: shared formatting and aggregation helpers.
- `tests/`: `unittest` suites for API, cache, loaders, patrimony, TSE and utilities.

## Data flow
`main.py` -> `CamaraApi` / `load_despesas` -> `build_dataframe` -> `st.session_state["df"]` -> views.
Patrimony flow: `views/patrimony.py` -> `TseApi` + `build_evolution`.

## Commands
Run from the repository root, using the existing `.venv` when available:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app/main.py
python -m unittest discover -s tests
```

## Conventions
- Keep HTTP, caching and data transformation in `app/data/`; keep presentation in `app/views/`.
- Preserve cache/refresh behavior and the official CEAP/TSE data rules.
- `.cache/` and `.venv/` are ignored; do not commit them.
- Read relevant files before editing and run the test suite after changes.
