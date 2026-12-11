# StorageIQ data collection and refresh

| Dataset | Authorized intake | Current gap |
| --- | --- | --- |
| Google Trends | Download Explore CSV exports for interest over time, state/UT interest, city interest where provided, and related queries. Use the dashboard's India query links and preserve original files and query settings. | India timeline, state/UT and related queries imported. Obtain city exports separately when Google provides them. Keep separate export scales separate. |
| Ahrefs | Import authorized exports from the free Keyword Generator. Preserve the provider labels, update text and seeds. For future exports, capture selected geography and export/reporting metadata from the source interface. | Current batch imported. Geography and reporting period remain unverified. |
| Product specifications | Use official manufacturer pages and public datasheets, retaining exact variant identifiers and source URLs. | No accessible verified catalog in this workspace. |
| Retail offers and reviews | Use authorized files or manual capture permitted by the retailer. Preserve observation dates, SKU, seller, tax basis and availability, and keep every valid historical price. | No retailer export connected. |
| Market size | Review public publisher definitions and methodology. Check Indian trade categories before using TradeStat as a contextual proxy. | No India-specific portable external SSD sales or revenue series verified. |
| Procurement and regulation | Use official distributor directories and documented quotes. Verify applicability against current CBIC, BIS, CPCB and Department of Consumer Affairs documents. | No verified vendor quotations or model-specific regulatory determinations in production. |

The Trends and Ahrefs importers run on demand and record timestamped success or failure in SQLite. A permanent machine can invoke these commands through its existing scheduler after an authorized export is deposited. GitHub Actions validates the code with isolated fixtures. This cloud workspace has no live source refresh schedule and direct Trends access returned a cloud proxy denial.

## Portfolio release evidence priorities

1. Confirm at least three live, GST-comparable offers across independent retailers for the same priority SKU. Current Croma and Vedant rows support historical listing analysis only.
2. Obtain authorized exports or continue permitted manual captures using the retailer checklist. Prioritize capacity gaps and new brands before additional color variants.
3. Request written supplier quotations with product IDs, tax basis, minimum order quantity and warranty terms. Retain sourcing as unavailable until documented.
4. Evaluate the launch with the conservative, base and optimistic cases. The case adjustments are explicit planning inputs. Google Trends and Ahrefs never enter the sales volume assumptions automatically.
