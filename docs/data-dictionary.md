# Data dictionary

`database/schema.sql` defines the canonical schema. All IDs are SQLite integer surrogate keys unless the table grain below specifies a composite key. Foreign keys are enabled by the connection factory. Dates use ISO 8601 calendar dates and reporting intervals include both endpoints.

| Entity | Grain and important fields |
| --- | --- |
| `sources` | Publisher or internal methodology registry entry. Name and homepage identify the publisher. |
| `evidence` | Provenance and classification shared by facts from the same observation context. Source, exact source URL and collection date are mandatory together for sourced facts. Reporting period and methodology are always required. |
| `brands` | One canonical brand name. |
| `products` | One manufacturer SKU per brand. Capacity in decimal GB, and advertised sequential read/write in MB/s when available. |
| `retailers` | One named retailer or marketplace. |
| `retail_observations` | One product, retailer, seller and evidence combination. Price in integer INR paise, explicit GST basis and availability. Blank seller means unspecified. |
| `keywords` | One query term and language tag, such as `en-IN`. |
| `geographies` | One canonical country, state/union territory or city code, with optional parent. Use ISO 3166 codes where available and a documented unique city code otherwise. |
| `search_series` | One measurement scope and evidence context. Settings describe comparison set, Google Trends property/category, geography/time window and provider filters as applicable. |
| `search_demand` | One series, keyword, geography and interval from a consistent extraction. Values are nonnegative; interest indices are capped at 100. |
| `geographical_demand` | Read-only geography-enriched view of search demand at the original grain. |
| `reviews` | One permitted source review per publisher external ID, linked to a product. Optional published date, permitted text and normalized 1–5 rating. |
| `market_estimates` | One geography, segment, metric and evidence context. Values are integer units or INR paise; revenue carries a GST basis. |
| `suppliers` | One organization per name and country code. A lead's existence carries no implication about qualification. |
| `supplier_offerings` | One evidence-backed supplier offering, optionally linked to a catalog SKU. Minimum order quantity and documented unit price are nullable. |
| `financial_scenarios` | One named scenario with a description. |
| `financial_assumptions` | One metric and evidence context per scenario. Unit is INR paise, units, fraction or months. Currency inputs carry a GST basis. |

## Classifications

- **ACTUAL** is directly observed or explicitly reported. A listed price is an actual observation of an offer.
- **ESTIMATE** is an approximation with a documented method and assumptions.
- **PROXY** is an indirect indicator, such as a relative Google Trends index.
- **FORECAST** is a projection for a future reporting period, with method and horizon recorded.
- **ASSUMPTION** is a scenario input. Record rationale and period, even for unsourced inputs.
- **UNAVAILABLE** documents an evidence gap. Leave unknown numeric values null where supported, and document gaps separately when a table requires a value.

Use the publisher/export interval for reporting dates and the retrieval date for collection. A single-day price observation uses the same start and end date. Record transformations and units in methodology. Distinct evidence can capture revisions or independent methodologies. Importers must enforce batch identity, period alignment, classification-to-value consistency, and consistent geography hierarchies. The schema has no market data seed and test values live only in temporary databases.

Monetary values use INR with 100 paise per rupee. GST basis is inclusive, exclusive or unknown. Use verified tax rules to convert between bases. Keep unknown values out of comparable aggregates unless the methodology explicitly accommodates them.
