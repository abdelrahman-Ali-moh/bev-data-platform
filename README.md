# bev-data-platform
# Beverage Distribution Data Platform

A practice project built on public Iowa Liquor Sales data (CC BY 4.0, State of Iowa).

## Architecture
HTTP source → Azure Data Factory → ADLS Gen2 → Databricks (bronze / silver / gold, Unity Catalog) → ML models and AI agent

## What it does
- **Ingestion:** ADF downloads a ZIP file, stages it and unzips it.
- **Pipeline:** PySpark medallion layers over ~4.7M sales lines (2025 to Nov 2026), with reconciliation checks.
- **Operations:** Databricks Job with failure email; pytest runs in GitHub Actions on every push.
- **Demand forecasting:** weekly forecast for the top 100 items. WAPE 22.9% vs 25.6% for a 4-week average baseline; bias -1.3%.
- **Store monitoring:** rules plus Isolation Forest to list stores that stopped or sharply changed ordering.
- **AI agent:** LLM with read-only tools over gold tables.

## Lessons learned
- The source served a ZIP file named `.csv`.
- `invoice_id` is not a unique key; deduplicating on it would have dropped real sales.
- Absolute-error loss under-forecast demand by about 9%.

## Limitations
- Not a production system. ADF and the Databricks Job are not chained (workspace ingress policy).
- The data is store orders, not consumer sales. Only one holiday season is available for training.
- The agent was checked on four questions only.
