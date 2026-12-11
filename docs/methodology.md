# Analytical methodology

| Measure | Calculation and limitation |
| --- | --- |
| Retail price and price per GB | Price in INR is integer paise divided by 100. Divide by manufacturer-rated decimal GB for price per GB. Compare values within one GST basis. Unknown GST rows retain displayed listing prices and cannot anchor a GST-inclusive launch price. |
| Offer availability | Keep the latest dated record per SKU, retailer and seller for availability views. Ignore conflicting same-day latest records. Use only known in-stock, GST-inclusive listings of the selected capacity and rated performance tier for a launch price anchor. Historical charts may include unavailable stock. |
| Assortment share and listing visibility | Catalog share is a brand's distinct SKUs divided by selected catalog SKUs. Listing share uses distinct SKU–retailer–seller combinations divided by collected listings. Both measure the sample's coverage. |
| Search and seasonality | Roll up the relative index within one normalized Trends export using day-weighted means, excluding blank or censored values. Seasonality uses at least two month-year values, each at least 80% covered. Geographic comparison shares remain separate from relative index scores. |
| Ahrefs | Display exact reported thresholds as categorical vendor estimates. Neither geographic scope nor period is confirmed. Thresholds cannot be added or used as a count of customers. |
| TAM, SAM, SOM | TAM units = eligible buyers × annual purchase probability × units per buyer. SAM applies the reachable fraction. SOM applies the attainable fraction to SAM. Growth compounds from the 2027 base through 2031. Scenario revenue uses the modelled GST-exclusive unit price. |
| Launch COGS and margins | GST-exclusive selling price = gross price ÷ (1 + GST rate). Landed COGS = procurement × (1 + effective duty). Gross margin = net selling price less landed COGS. Contribution deducts channel fees, warranty reserve, logistics and marketing. |
| Operating profit and break-even | Monthly operating profit = unit contribution × monthly units less fixed costs. Break-even units = fixed costs divided by positive contribution, rounded up. |
| Cash flow and ROI | Initial cash use equals startup cost plus initial working capital. Annual cash flow equals modelled operating profit less incremental working capital. Working capital covers inventory and receivables and remains invested at year five. Five-year cash ROI equals cumulative cash after the initial investment divided by that investment. Payback is interpolated within the modelled year. |
| Sensitivity and decision | Sensitivity varies price, procurement or volume ±10% one at a time. Conservative and optimistic scenarios vary all three relative to base. Conditional go requires positive contribution, nonnegative monthly operating profit, three independent retailer comparisons, payback within 36 months, and price at or below the comparable median. |

Scenario outputs are forecasts conditional on assumptions. National sales, revenue, sales market share, procurement costs and validated customer segments require independent evidence.


The release benchmark groups rows by capacity, exact advertised read/write performance pair, retailer and GST basis. It reports offer count, distinct SKU count, median and range of price, and median INR/GB. A missing read or write speed is classified as Unspecified. Cohort medians describe products present in each cohort; different SKU mixes, unavailable stock and single-day coverage limit comparisons. The release contains 30 offer rows, 51 SKUs and no qualified launch-price anchor.

The payback KPI is unavailable when there is no initial cash investment. Unit economics separates landed COGS, marketplace fees, warranty, logistics and marketing. The TAM/SAM/SOM views and three launch cases use only the entered assumptions and remain independent of the retail, Trends and Ahrefs observations.
