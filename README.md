# StorageIQ

StorageIQ is an Indian portable SSD market intelligence and business feasibility project. The Streamlit dashboard reads production evidence and keeps market sizing and launch scenarios separate. A fresh database starts empty.

## Run locally or in Codex Cloud

Use Python 3.12. From the checkout root:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --no-input -r requirements.txt
.venv/bin/python -m database.init_db
.venv/bin/python -m database.init_db --validate
.venv/bin/python -m pytest -q
.venv/bin/python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

The default database is `data/storageiq.sqlite3`. Export `STORAGEIQ_DB_PATH` to override it. Relative paths in this variable resolve from the checkout root. The shell example is in [.env.example](.env.example). The application does not automatically load dotenv files. Initialization applies additive migrations to recognized schemas and refuses unidentified or unsupported versions.

See the [roadmap](PROJECT_PLAN.md), [progress ledger](PROGRESS.md), [data dictionary](docs/data-dictionary.md) and [candidate source registry](docs/source-registry.md).


## Import search evidence

Use the Google Trends links in Search & Demand and select **Download CSV** on the relevant Explore cards. Keep the exact query URL and period. For related queries, retain both TOP and RISING sections when the export provides them. For city exports, first register the parent state through the state import. Supply a JSON crosswalk mapping the displayed region labels to canonical India region codes.

```bash
.venv/bin/python -m collectors.trends --help
.venv/bin/python -m collectors.trends_batch --collected YYYY-MM-DD /path/to/companion-exports/*.csv
.venv/bin/python -m collectors.ahrefs --collected YYYY-MM-DD /path/to/StorageIQ_Ahrefs_Keywords.csv
```

The companion batch command expects India files from one reporting window. It validates the dated companion headers and deduplicates byte-identical files. Ahrefs preserves reported volume thresholds and flags geography as unverified. Use the CLI receipt date for these uploaded files, since original download times are unavailable. See [the data audit](DATA_AUDIT.md) and [collection plan](DATA_COLLECTION_PLAN.md).

## Import reviewed catalog and retail evidence

The retailer checklist is in [RETAIL_MANUAL_CHECKLIST.md](RETAIL_MANUAL_CHECKLIST.md). CSV headers and validation rules are defined in [collectors/retail.py](collectors/retail.py). Each retail row must reference the exact brand and manufacturer SKU already present in the catalog. Import a new catalog and accompanying offers in one transaction:

```bash
.venv/bin/python -m collectors.retail --catalog data/raw/catalog-2026-12-11.csv --retail data/raw/retail-2026-12-11.csv
```

Matching same-day reimports create zero additional observations. Different dates preserve history. Conflicting same-day prices for the same source page, SKU and seller are rejected for review. Competitor charts separate GST bases, and the launch simulator only loads evidence from latest in-stock offers with verified GST-inclusive pricing.

Import the separate WD manufacturer capture with `.venv/bin/python -m collectors.retail --catalog data/raw/catalog-wd-2026-12-11.csv`.

## Dashboard modules

Use the sidebar to switch between the ten modules. Brand, capacity and GST filters apply to retail and catalog views. Source and refresh details are in **Sources & Data Quality**. The active module renders on demand. Conservative, base and optimistic launch cases are calculated from editable planning assumptions. The Croma captures can be reimported using `--catalog data/raw/catalog-croma-2026-12-11.csv --retail data/raw/retail-croma-2026-12-11.csv`.

## Rebuild the included research dataset

After installing dependencies, these commands import the original exports and reviewed price/specification CSVs into the configured SQLite database. The collection date for these uploads is the date documented in the data audit.

```bash
.venv/bin/python -m database.init_db
.venv/bin/python -m collectors.trends_batch --collected 2026-12-11 data/raw/trends/*.csv
.venv/bin/python -m collectors.ahrefs --collected 2026-12-11 data/raw/ahrefs/StorageIQ_Ahrefs_Keywords.csv
.venv/bin/python -m collectors.retail --catalog data/raw/catalog-2026-12-11.csv --retail data/raw/retail-2026-12-11.csv
.venv/bin/python -m collectors.retail --catalog data/raw/catalog-wd-2026-12-11.csv
.venv/bin/python -m collectors.retail --catalog data/raw/catalog-croma-2026-12-11.csv --retail data/raw/retail-croma-2026-12-11.csv
.venv/bin/python -m database.init_db --validate
```

A full rebuild yields 1,677 research observations, 16 retail observations, and 42 catalog SKUs. Both original Top/Rising file pairs are retained, and the Trends importer skips byte-identical exports.
