# StorageIQ project roadmap

The decision is whether an Indian portable SSD entrant can reach commercially viable margins, break-even volumes and cash requirements under defensible demand and cost scenarios.

| Phase | Deliverables and acceptance criteria |
| --- | --- |
| 1. Architecture | Create the documented Python scaffold, versioned SQLite schema, data dictionary and candidate registry. A fresh database initializes empty and validates, repeat initialization preserves data, and automated checks reject invalid provenance and references. |
| 2. Collection | Implement permitted collectors and documented CSV imports. Aim for 10–15 brands, ≥50 unique product SKUs, ≥100 retail price observations, ≥40 keywords, ≥300 reviews where permitted, and ≥10 supplier leads. Report actual coverage and every shortfall. Each accepted sourced record has full provenance. Reimporting identical inputs creates zero duplicates. |
| 3. Cleaning and analysis | Validate units, dates, provenance, natural keys and GST basis. Reconcile each input batch to accepted, duplicate and quarantined row counts. Publish coverage and missingness by source, year and geography for available 2022–2026 data. |
| 4. Intelligence and forecasts | Produce competitor pricing/specification summaries, search geography, purchasing themes and market sizing ranges. Produce annual 2027–2031 forecasts with uncertainty and a documented baseline comparison where data supports backtesting. Surface unsupported estimates or forecasts as unavailable. |
| 5. Feasibility | Implement downside, base and upside scenarios with auditable per-unit economics, monthly cash flow, break-even and sensitivity. Reconcile model totals and test at least one manually calculated case plus zero-sales and negative-margin cases. |
| 6. Dashboard | Deliver all ten modules below. Validate filters, provenance drill-through, GST display, empty states and interactive scenarios with representative end-to-end checks. |
| 7. Automation | Run validation in CI and configure scheduled refresh for permitted sources only. Demonstrate idempotent reruns, coverage reporting, and recoverable failure handling without overwriting the last validated data. Document operating procedures and data refresh cadence. |

## Dashboard modules

1. Executive Market Overview
2. Search Demand and Geographical Intelligence
3. Competitor and Brand Intelligence
4. Product Specifications and Retail Pricing
5. Customer Sentiment and Purchasing Behaviour
6. Market Size and Five-Year Forecasting
7. Financial Feasibility and Profitability Simulator
8. Supplier, Procurement and Regulatory Intelligence
9. Market Entry Strategy
10. Data Sources and Quality

## Decision gates

Establish whether collection coverage supports market analysis before sizing the market. Record proxy and extrapolation assumptions with sensitivity ranges. Define the entry recommendation against scenario-specific contribution margin, break-even volume and cash requirements, and make confidence and gaps visible.
