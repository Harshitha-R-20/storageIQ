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

The initial rebuild commands yield 1,677 research observations, 16 retail observations, and 42 catalog SKUs before the additional Reliance capture below. Both original Top/Rising file pairs are retained, and the Trends importer skips byte-identical exports.

## Business question and current findings

StorageIQ evaluates whether a portable SSD launch in India can achieve a defensible price, adequate contribution margin, and acceptable cash payback. Python and Pandas calculate the metrics, SQLite and SQLAlchemy preserve provenance, Streamlit serves the dashboard, Plotly renders charts, and pytest validates the model and imports.

The current dataset has 1,522 Google Trends proxy rows, 155 Ahrefs estimate rows, 42 exact-SKU specifications, and 16 dated retail offers. The current offers provide no verified in-stock price anchor. Addressable-market and profitability outputs are editable planning scenarios. See the [data quality audit](DATA_AUDIT.md), [methodology and formulas](docs/methodology.md), and [retail collection checklist](RETAIL_MANUAL_CHECKLIST.md).

## Consolidated retail intake

Download [the exact CSV header](templates/retail_intake.csv). Keep the listed column order. Use the exact catalog `brand`, manufacturer `sku` and decimal `capacity_gb`. The `product_category` must be `PORTABLE_EXTERNAL_SSD` after you independently verify the listing category. Import a reviewed catalog record first if the SKU is missing. Use Amazon India, Flipkart, Croma, Reliance Digital or Vedant Computers as `publisher`. Amazon is accepted as an alias. Use canonical HTTPS product URLs, collection dates in YYYY-MM-DD, and positive listed INR prices without currency symbols or commas. Strip referral path suffixes in Amazon URLs; the canonical `/dp/ASIN` form is supported. Provide the marketplace seller. Leave warranty months blank if unknown and use `UNKNOWN` for missing stock or GST basis.

```bash
.venv/bin/python -m collectors.retail_intake /path/to/consolidated-retail.csv > /tmp/retail-review.json
.venv/bin/python -m collectors.retail_intake /path/to/consolidated-retail.csv --apply
```

The first command reports accepted rows, duplicates, and line-numbered rejections without committing data. Apply commits only when no row is rejected. The duplicate check compares exact SKU, retailer, seller and date across the existing database and the incoming batch. Different dates retain history. Changed same-day facts are flagged for manual reconciliation. MDComputers and unverified product categories are excluded. The 79 candidates are pending delivery.

## Deploy on Streamlit Community Cloud

1. In Streamlit Community Cloud, connect a GitHub account with access to this repository. Keep deployment access aligned with the private research repository.
2. Choose `Harshitha-R-20/storageIQ`, branch `storageiq-portfolio`, main file `app.py`, and Python 3.12 in advanced settings.
3. Deploy using the checked-in `requirements.txt` and `.streamlit/config.toml`. Leave `STORAGEIQ_DB_PATH` unset for the default startup behavior. A fresh checkout builds its SQLite evidence from the bundled CSVs. An existing database is preserved.
4. Check **Sources & Data Quality** for the expected counts. Streamlit Community Cloud local disk can be replaced at redeploy, so keep durable research as reviewed source files or in a separately managed database. This repository publishes no credentials or database binaries.

For a local preflight of a clean evidence build, run `.venv/bin/python -m database.bootstrap --db /tmp/storageiq-deploy.sqlite3` and `.venv/bin/python -m database.init_db --db /tmp/storageiq-deploy.sqlite3 --validate`.

### Review and stage Phase 2 candidates

```bash
.venv/bin/python -m collectors.retail_intake /path/to/consolidated-retail.csv --reports /tmp/storageiq-retail-review
.venv/bin/python -m collectors.retail_intake /path/to/consolidated-retail.csv --apply-qualified --reports /tmp/storageiq-retail-import
```

Review writes four separate CSVs into a new directory. `verified.csv` contains only the exact ten native retail import columns. `needs_evidence.csv` retains missing fields, unmatched exact SKUs, and conflicting observations with original row numbers and reasons. `rejected.csv` contains excluded retailers and out-of-scope product categories. `duplicate.csv` records matching historical or repeated input rows. The 12-column intake validates category and capacity against the catalog before dropping the two intake-only fields. Blank GST and availability become `UNKNOWN`. An “Add to Cart” label also becomes `UNKNOWN`.

Dry runs leave SQLite unchanged. The standard `--apply` option remains all-or-nothing for review exceptions. `--apply-qualified` rechecks duplicates in the same transaction as the insert, imports only qualified new offers, and requires a report directory. Contradictory new facts for the same SKU, retailer, seller and day are all held for evidence. For an observation already in the database, an exact match is a duplicate and a disagreement is held for review. Use new output directory names for each run.

### Consolidated master evidence

The [master screenshot transcription](data/review/storageiq_retail_master.csv) and [candidate reconciliation](data/review/retail_master_disposition.csv) are archived separately from the evidence imports. To reproduce the 14 live Reliance Digital observations in an existing research database:

```bash
.venv/bin/python -m collectors.retail --catalog data/raw/catalog-reliance-2026-12-11.csv
.venv/bin/python -m collectors.retail_intake data/raw/retail-reliance-2026-12-11.csv --apply
```

Clean checkout bootstrap includes this evidence automatically. The verified snapshot contains 30 retail observations across three retailers and 51 exact catalog SKUs.
