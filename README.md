# Public Entity Data Sourcing & Enrichment Pipeline

Compliance-first, end-to-end data sourcing and warehousing pipeline built on **public, free, and legitimately accessible** Indian entity-level datasets:
1. **RBI IFSC / Bank Branch Master** (`razorpay/ifsc` `v2.0.62`, MIT License — **183,214** branches)
2. **MCA Company Master Data** (`api.data.gov.in` Resource `4dbe5667-7b6b-41d7-82af-211562424d9a`, GODL License)
3. **GST HSN/SAC Master & GSTIN Mod-36 Validator** (CBIC MIT/Apache-2.0 mirrors + structural/checksum parser)

## Deliverables
- [`APPROACH.md`](file:///Users/parthsingh/Documents/data-mine/APPROACH.md) — Final submission report, architecture diagram, metrics, risks, and land-records comparison
- [`SOURCE_DECISION_LOG.md`](file:///Users/parthsingh/Documents/data-mine/SOURCE_DECISION_LOG.md) — Detailed discovery, upstream tracing, `robots.txt` / license audits, and mode decisions
- [`CATALOG_INVENTORY.csv`](file:///Users/parthsingh/Documents/data-mine/CATALOG_INVENTORY.csv) — 612 Surepass.io & Perfios APIs classified and filtered to entity-level public data
- [`docs/sample_query_outputs.txt`](file:///Users/parthsingh/Documents/data-mine/docs/sample_query_outputs.txt) — Captured cross-source DuckDB SQL query outputs

## Quickstart

```bash
# 1. Create virtual environment and install dependencies
python3 -m venv .venv
.venv/bin/pip install -e . pytest

# 2. Run live ingestion (respects robots.txt, rate limits, and writes SHA-256 .meta.json)
.venv/bin/python -m src.ingest.ifsc_ingest
export DATA_GOV_IN_API_KEY="your_free_datagovin_key"  # optional; defaults to public sample key
.venv/bin/python -m src.ingest.mca_ingest
.venv/bin/python -m src.ingest.gst_ingest

# 3. Clean, validate, and load DuckDB warehouse (idempotent SCD Type 2)
.venv/bin/python -m warehouse.load_warehouse

# 4. Run unit & warehouse idempotency tests
.venv/bin/pytest -v
```

## Exact CIN enrichment

To land additional GLEIF records under the Indian MCA registry authority, run
`.venv/bin/python -m src.ingest.gleif_ingest --registered-at-mca --max-pages 50`.
For a smaller independently checkpointed slice, add
`--registration-dates 2020-01-01..2020-12-31`. The loader combines these
supplemental pages with the main GLEIF dataset and deduplicates on LEI.
The REST API limits each query to 10,000 results, so choose registration-date
ranges with fewer records when complete slice coverage is needed.

After the warehouse load, run `.venv/bin/python -m src.ingest.mca_exact` to query the MCA OGD resource for CIN-shaped GLEIF references missing from the current company dimension. The command records successful responses, including exact misses, and can resume after an API limit. Set `DATA_GOV_IN_API_KEY` for a registered API key. Load the warehouse again to apply the saved results.

The same command accepts `--registry-export PATH` for the [pinned Companies.Directory export of MCA OGD data](https://huggingface.co/datasets/companies-directory/india-companies-official/tree/ccc0be439c3dd2631babe4a25efdd6c86833aebb). The export is a Companies.Directory CC BY 4.0 compilation of MCA data published through OGD under GODL India. Only rows with exact candidate CINs are landed. Direct MCA records take precedence over the compilation. The mirror supplies name, status, and state, and unavailable fields remain null.

`warehouse.dim_llp` uses LLPINs from the MCA feed. `warehouse.bridge_lei_identifier` stores PAN- and GSTIN-shaped GLEIF source references and labels PAN segments derived from checksum-passing GSTINs. Its checksum field describes local format validation. GST registration verification requires credentials for an authorized provider.
