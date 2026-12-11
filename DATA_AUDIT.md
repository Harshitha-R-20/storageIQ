# StorageIQ data audit

## Workspace and reconciliation

The mounted production SQLite database had zero rows before these imports. The previously reported production instance with 2,089 rows was not accessible from this workspace. A SQLite backup was made before migration. Schema v3 adds tables without replacing catalog, price, or demand records.

| Newly imported observation type | Rows | Classification and methodology |
| --- | ---: | --- |
| Weekly India search interest | 1,048 | PROXY. Four terms compared in a single Google Trends export. |
| State/UT single-term interest | 144 | PROXY. Four independently normalized exports with 43 blank cells. |
| State/UT comparison shares | 144 | PROXY. Percentages within the four-term comparison basket, with 36 blank cells. Stored separately from relative indices. |
| Top related queries | 100 | PROXY. Related-query normalized scores. |
| Rising related queries | 86 | PROXY. Growth percentages or the literal Breakout qualifier, which appears 45 times. |
| Ahrefs keyword thresholds | 155 | ESTIMATE. Seven `>1000`, 34 `>100`, and 114 `<100`. These are vendor labels, not mutually exclusive mathematical intervals. |

The first import added 1,677 observation rows. The 12 Trends attachments resolve to 10 unique byte-level exports. The portable SSD and external SSD Top and Rising copies are identical pairs. Each unique related-query file includes both sections. Immediate reimports added zero observation rows.

Google Trends companion metadata reports December 9, 2021 through December 9, 2026. The browser query URLs were reconstructed from the comparison keywords, geography and date window, with original click/download URLs unavailable. December 11, 2026 is the receipt date. The first and last weekly bins overlap the requested endpoints and are clipped at the reporting boundaries. Weekly, monthly and yearly means weight readings by covered days. Seasonality uses month-year values with at least 80% day coverage and requires two such years.

Ahrefs preserves all 155 distinct query strings, reported thresholds, seed keywords, difficulty and publisher update strings. Difficulty is blank for 66 rows, and update strings are blank for 148. The CSV describes India as absent from the screenshots, so every row is flagged geographically unverified. The reporting period remains unknown. Rule-based capacity, brand, model, intent and use-case tags support browsing. These tags carry no inference about actual customer behavior.

Source evidence is available in Search & Demand. Neither dataset supports a national search-volume total, distinct customer counts, retail sales, assortment market share in units sold, or market revenue. City interest, products/specifications, retail prices, suppliers, reviews and market-size evidence are still absent in the mounted database.

## Retail rebuild

The December 11, 2026 pilot preserved all 1,677 prior search observations and added 38 exact catalog SKUs across Kingston, Samsung, SanDisk and WD. Of the catalog records, 37 cite manufacturer product pages or a datasheet and one cites a retailer specification for the Samsung T7. Color variants are individual manufacturer SKUs. Covered capacities are 500 GB, 1 TB, 2 TB, 4 TB and 8 TB. The 256 GB and 512 GB bands remain unverified.

Nine dated Vedant Computers offer observations all showed out-of-stock and unknown GST treatment. The median displayed listing price is ₹14,240 and the median listed price per GB is ₹16.45. These describe the sample of historical offer records. They do not supply a purchase recommendation or a launch price anchor. Retail listing share describes coverage in the collected sources. Actual sales market share remains unavailable. See the [retail collection checklist](RETAIL_MANUAL_CHECKLIST.md).

## Portfolio dashboard upgrade

The follow-up Croma pilot added seven December 11, 2026 PDP selling-price observations and four retailer-sourced specifications. Croma prices come from each public product page's server-rendered selling-price field. Delivery stock depends on location and no PIN was selected. Both stock and GST basis are unknown. Where the retailer provides ambiguous transfer units, the normalized speed is left blank. Warranty for each offer is retained separately from the manufacturer's specification.

Current coverage is 42 catalog SKUs across four brands, 16 dated retail rows across two retailers, 1,522 Trends rows and 155 Ahrefs rows. The earlier nine Vedant listings are out of stock. All seven Croma stock readings are unknown. There are zero qualified current purchase-price anchors in this sample and no recorded supplier quotes. The 400-offer and 100-SKU targets remain open. The original 1,677 search observations remain intact.

## Integration readiness audit

Checked the committed CSVs, importer contracts, schema and migrations, source registry, dashboard calculations, and test suite on `storageiq-portfolio`. The mounted SQLite v4 database passes quick-check and foreign-key validation. Existing records trace to the included source captures. This is a provenance and consistency audit of the stored evidence, with no claim that listings remain live today.

| Dataset | Rows | Status |
| --- | ---: | --- |
| Google Trends | 1,522 | 1,048 weekly index rows, 144 state index rows, 144 state comparison-share rows and 186 related-query rows. All PROXY. |
| Ahrefs | 155 | 155 distinct normalized keyword strings. Vendor thresholds are ESTIMATE and geographic scope remains unverified. |
| Retail | 16 | ACTUAL listed-price observations, all December 11, 2026. Croma has seven unknown stock readings and Vedant has nine out-of-stock rows. All GST bases are unknown. |
| Product specifications | 42 | Four brands and 42 exact part numbers. 37 manufacturer-listed variants and five retailer-listed specifications. No category flags in recorded catalog names. |

The normalized fact tables contain zero exact duplicate payloads. Retail has zero repeats at SKU, retailer, seller and collection-date grain. Four repeated evidence metadata payloads belong to distinct Trends export contexts. Their series and facts remain separate. Twelve Trends input files contain two identical Top/Rising export pairs that the importer skips.

Two catalog SKUs lack verified normalized read and write speeds. There are 43 blank state index values and 36 blank state share values. The 45 rising-query numeric nulls carry the published Breakout qualifier. Ahrefs difficulty is missing for 66 rows and the publisher update text is missing for 148. Missing rule-based labels are expected for capacity (61), brand (59) and model (103). These fields are surfaced in the downloadable Data Quality audit.

Within the 16-row, unknown-GST sample, mean listed price is ₹26,400.44, median is ₹22,349, and median price per GB is ₹18.43. The sample has no verified in-stock price anchor. There are no supplier quotations, verified customer reviews, or category-specific India sales totals. The 79 reported candidate records have not been supplied and none were imported.

One calculation safeguard was tightened during the audit. A conditional launch recommendation now requires offers from three distinct retailers, so multiple marketplace sellers cannot satisfy the independent retailer threshold.
