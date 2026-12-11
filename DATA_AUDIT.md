# StorageIQ data audit

## Current portfolio release

The frozen snapshot has 1,677 demand observations (1,522 Google Trends and 155 Ahrefs), 30 retail offers, 51 exact SKUs and 60 unresolved candidate transcriptions. The offer sample spans three retailers on one collection date: 14 Reliance Digital, nine Vedant Computers and seven Croma. All 30 GST bases are unknown. Twenty-one stock readings are unknown and nine are out of stock. There are zero verified in-stock, GST-inclusive launch-price anchors, and zero supplier quotations.

The sample median is ₹17,999 per listed offer and ₹16.72 per GB. There are 17 offers at 1 TB, 11 at 2 TB and one each at 500 GB and 4 TB. Retailer and performance-tier comparisons are descriptive and often sparse. No dataset was added or changed for this release.

## Workspace and historical reconciliation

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

At that stage coverage was 42 catalog SKUs across four brands and 16 dated retail rows across two retailers, 1,522 Trends rows and 155 Ahrefs rows. The earlier nine Vedant listings are out of stock. All seven Croma stock readings are unknown. There are zero qualified current purchase-price anchors in this sample and no recorded supplier quotes. The 400-offer and 100-SKU targets remain open. The original 1,677 search observations remain intact.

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

### Phase 2 staging status

At the time of the staging test, the consolidated candidate file had not arrived. The reported source queue is 25 Amazon India, 24 Flipkart, seven Croma and 23 Reliance Digital candidates. No candidate rows were reviewed or imported. Existing retail coverage is still 16 observations across two retailers, with seven Croma and nine Vedant Computers listings. The 1,677 existing search observations and 42 exact catalog SKUs remain intact. All existing retail GST bases are unknown. Seven stock statuses are unknown and nine are out of stock, leaving no verified launch price anchor.

### Results for the 81-candidate master

The unmodified screenshot-transcription CSV is archived in [data/review/storageiq_retail_master.csv](data/review/storageiq_retail_master.csv). It holds 27 Amazon, 24 Flipkart, seven Croma and 23 Reliance Digital candidates. The referenced screenshot images were absent. The [row-level reconciliation](data/review/retail_master_disposition.csv) keeps the original screenshot prices, separate live prices where verified, and the disposition and reason for each candidate.

| Publisher | Candidates | Newly verified public offers | Existing duplicates | Unresolved |
| --- | ---: | ---: | ---: | ---: |
| Amazon | 27 | 0 | 0 | 27 |
| Flipkart | 24 | 0 | 0 | 24 |
| Croma | 7 | 0 | 7 | 0 |
| Reliance Digital | 23 | 14 | 0 | 9 |
| Total | 81 | 14 | 7 | 60 |

The Reliance capture checked the exact part-number field, variant capacity, and the directly displayed INR selling price against the product offer metadata. For RET-064, the original ₹18,699 remains in the screenshot column and the observed public price is ₹11,199. The tax label was attached to the MRP block. Delivery location was unverified. GST and stock are therefore UNKNOWN for all 14 new offers. Catalog records from these pages retain retailer provenance, including any missing performance specifications.

Amazon returned HTTP 503 during review. Flipkart candidates lack retailer URLs and marketplace sellers, and the retailer prohibits automated page acquisition. Remaining Reliance cases include conflicting HDD/SSD title labels combined with ambiguous screenshot identity, conflicting prices for what may be the same T7 variant, mismatched color, and unclear HP manufacturer part numbers. The grey Samsung T7 page for RET-066 has a legacy URL slug mentioning HDD, but its current displayed title and product metadata both identify a portable SSD, and its exact SKU matches the existing catalog. That is distinct from candidates whose current product titles remain disputed.

Production now holds **30 verified listed-price observations** across Reliance Digital (14), Vedant Computers (9) and Croma (7), plus **51 exact catalog SKUs** and all **1,677 previous demand records**. No purchasable GST-inclusive price anchor is verified. Automated tests cover replay, exclusion, reconstruction and candidate reconciliation.
