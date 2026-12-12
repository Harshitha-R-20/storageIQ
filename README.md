# StorageIQ

Project by **Harshitha R.** · [Live portfolio dashboard](https://storageiq.streamlit.app/)

StorageIQ evaluates whether an Indian portable SSD launch can support a defensible price, contribution margin and cash payback. The app includes executive coverage metrics, search and geographic demand, competitor and exact-SKU pricing views, market scenarios, procurement evidence, launch economics, a decision brief and source quality.

## Release evidence

| Dataset | Verified release coverage |
| --- | --- |
| Google Trends | 1,522 relative-interest, geographic and related-query rows |
| Ahrefs | 155 keyword threshold estimates with geography unverified |
| Catalog | 51 exact SKUs across five brands |
| Retail | 30 offers from Reliance Digital (14), Vedant Computers (9) and Croma (7) |
| Candidate review | 60 unresolved candidates retained separately |

The offers were collected on December 11, 2026. All 30 have unknown GST treatment, nine are out of stock, and 21 have unknown availability. The sample median is ₹17,999 and the median listed price per GB is ₹16.72. The 1 TB and 2 TB capacities account for 28 offers. There is no verified in-stock, GST-inclusive launch-price anchor.

The release recommendation is a validation pilot before inventory commitment. Obtain current comparable offers, written landed-cost and warranty terms, and paid demand evidence including conversion, CAC and returns. The dashboard keeps search proxies, vendor estimates, and explicitly editable TAM/SAM/SOM and launch assumptions separate from the observed evidence.

See [methodology](docs/methodology.md), [data quality](DATA_AUDIT.md), [candidate reconciliation](data/review/retail_master_disposition.csv), and the [retail collection checklist](RETAIL_MANUAL_CHECKLIST.md).

## Try the planning tools

Choose **Load illustrative scenario** in **Market Size & Forecasting** or **Launch Economics**. The buttons populate hypothetical inputs for demonstration. Edit the market case growth rates or the launch base inputs and downside/upside price, cost and volume changes. The examples produce modeled contribution, break-even, cash flows and sensitivity. They are separate from verified evidence and do not modify SQLite. Supplier evidence gaps are documented under **Sources & Data Quality**.

## Run locally

Python 3.12, Pandas, NumPy and SQLite/SQLAlchemy provide the analysis and persistence. Streamlit serves the dashboard, Plotly renders the charts, and pytest verifies the application.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m database.bootstrap
.venv/bin/python -m database.init_db --validate
.venv/bin/python -m pytest -q
.venv/bin/python -m streamlit run app.py
```

The default database is `data/storageiq.sqlite3`. When it is missing, the app builds a fresh release database from `data/raw`. Existing databases stay intact. For an isolated clean reproduction, use a previously unused path:

```bash
.venv/bin/python -m database.bootstrap --db /tmp/storageiq-release-check.sqlite3
.venv/bin/python -m database.init_db --validate --db /tmp/storageiq-release-check.sqlite3
```

Export `STORAGEIQ_DB_PATH` to use a custom SQLite file. Relative values resolve from the checkout root. A custom path must be provisioned before launching the app. No credentials, database binaries or running services are required to rebuild the release.

## Publish on Streamlit Community Cloud

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) using an account that can access `Harshitha-R-20/storageIQ`. Authorize access to the private GitHub repository if requested.
2. Select **Create app** and enter repository `Harshitha-R-20/storageIQ`, branch `storageiq-portfolio`, and main file `app.py`.
3. In **Advanced settings**, select Python **3.12**. Leave secrets and `STORAGEIQ_DB_PATH` empty for the bundled evidence. Set the app's visibility for the intended audience. Then deploy.
4. Open **Sources & Data Quality** on the deployed app and verify 1,522 Trends rows, 155 Ahrefs rows, 30 retail offers, 51 SKUs, and 60 unresolved candidates. Check the retailer benchmark download and run a planning scenario before sharing the link.

Community Cloud's local filesystem can be recreated on redeploy. Bundled CSVs are the durable release inputs. Keep later research in reviewed source files or separately managed storage.

## Import reviewed evidence

The [retail CSV template](templates/retail_intake.csv) requires exact manufacturer SKU, retailer product URL, evidence date, verified category and capacity, and listed INR price. Put missing GST or stock details in `UNKNOWN`. Import new verified SKUs through `collectors.retail --catalog` before their offers.

```bash
.venv/bin/python -m collectors.retail_intake /path/to/retail.csv --reports /tmp/storageiq-retail-review
.venv/bin/python -m collectors.retail_intake /path/to/retail.csv --apply-qualified --reports /tmp/storageiq-retail-import
```

The dry run separates verified, duplicate, rejected and needs-evidence rows. Apply rechecks duplicates and commits only qualified offers. Use new report directory names. The [original master](data/review/storageiq_retail_master.csv) preserves the screenshot transcriptions separately from the verified Reliance observations. Google Trends Explore links in Search & Demand provide authorized CSV exports. See [the collection plan](DATA_COLLECTION_PLAN.md) for source details, and run `python -m collectors.trends --help` or `python -m collectors.ahrefs --help` for import options.
