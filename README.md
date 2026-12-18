<div align="center">
  <img src="docs/assets/hero.svg" alt="Public Entity Data Warehouse" width="100%" />
</div>

Compliance-first, end-to-end data sourcing and warehousing pipeline built on **public, free, and legitimately accessible** Indian entity-level datasets.

## Pipeline architecture

<div align="center">
  <img src="docs/assets/pipeline.svg" alt="Four-stage data pipeline: Discovery, Compliance, Ingestion, DuckDB Warehouse" width="100%" />
</div>

## Data sources and provenance

The source diagram summarizes the original November intake. The current source counts follow it.

<div align="center">
  <img src="docs/assets/sources.svg" alt="Original source inventory" width="100%" />
</div>

<details>
<summary><b>Source registry, licenses &amp; record counts</b></summary>

<br/>

1. **RBI IFSC / Bank Branch Master** (`razorpay/ifsc` `v2.0.62`, MIT License — **183,214** branches)
2. **MCA Company Master Data** (`api.data.gov.in` Resource `4dbe5667-7b6b-41d7-82af-211562424d9a`, GODL License — **178,197** current company records across direct and bulk sources, plus **2,009** LLP records)
3. **GLEIF LEI** (`api.gleif.org`, CC0 — **204,690** Indian LEIs, including **198,462** MCA-authority LEIs)
4. **India Post Pincode Master** (MIT mirror — **19,300** unique pincodes)
5. **GST HSN/SAC Master &amp; GSTIN Mod-36 Validator** (CBIC MIT/Apache-2.0 mirrors + structural/checksum parser)

</details>

<details>
<summary><b>Deliverables &amp; audit artifacts</b></summary>

<br/>

- [APPROACH.md](APPROACH.md) — Final submission report, architecture diagram, metrics, risks, and land-records comparison
- [SOURCE_DECISION_LOG.md](SOURCE_DECISION_LOG.md) — Detailed discovery, upstream tracing, `robots.txt` and license audits, and mode decisions
- [CATALOG_INVENTORY.csv](CATALOG_INVENTORY.csv) — 612 Surepass.io and Perfios APIs classified and filtered to entity-level public data
- [docs/sample_query_outputs.txt](docs/sample_query_outputs.txt) — Captured cross-source DuckDB SQL query outputs
- [docs/pipeline_overview.png](docs/pipeline_overview.png) — Detailed architecture and results diagram

</details>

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

## Final linkage warehouse

The [completion report](docs/runs/2026-12-18_final.md) gives the reconciled counts, agreement checks, observed vs inferred evidence, blocked source access, and reproduction SQL. Use the [data dictionary](docs/data_dictionary.md), [Mermaid ER diagram](docs/er_diagram.md), [source provenance](docs/mca_provenance.md), and [blocked items](docs/blocked_items.md).

**Latest observed linkage (2026-12-18)**

- 170,807 of 175,234 distinct source CINs join the loaded MCA master by exact identifier.
- 455 of 23,094 distinct LLPINs join the official LLP master, including 55 additional exact public-API recoveries in the finishing run.
- The source-reported four-identifier crosswalk contains 30,838 distinct MCA registry IDs, with 30,824 free of observed PAN conflicts and 1,761 corroborated by a separate GLEIF Income Tax PAN reference.
- Source copies, direct official records, inferred CIN candidates, and live vendor evidence are separately identifiable. GSTINs remain source-reported. The bank postal-code metrics keep district-derived estimates separate.

The normal load refreshes the typed enrichment data, history, source and agreement audits, candidate review and final analytical views using the existing local landings and checkpoint cache. Run from the project root with the existing virtual environment:

```bash
.venv/bin/python -m warehouse.load_warehouse
.venv/bin/python -m warehouse.finishing.catalog_docs
.venv/bin/pytest -q
```

The immutable finishing inputs are `data/raw` plus the local `warehouse/lookup_cache/` checkpoints. Run the exact metrics in `warehouse/full_linkage_metrics.sql` and sample queries in `warehouse/sample_queries.sql`. The GLEIF population reflects LEI holders, which skew toward larger and finance-active entities. Use the counts as coverage for that cohort.

## Exact CIN enrichment

To land additional GLEIF records under the Indian MCA registry authority, run
`.venv/bin/python -m src.ingest.gleif_ingest --registered-at-mca --max-pages 50`.
For a smaller independently checkpointed slice, add
`--registration-dates 2020-01-01..2021-01-01`. The loader combines these
supplemental pages with the main GLEIF dataset and deduplicates on LEI.
The REST API limits each query to 10,000 results, so choose registration-date
ranges with fewer records when complete slice coverage is needed.

### Full MCA-authority LEI download

Run `.venv/bin/python -m src.ingest.gleif_full_mca --run-date YYYY-MM-DD`
to inventory the official GLEIF MCA-authority slice and land all reported
records in independently checkpointed initial-registration date ranges.
The API's upper date boundary ends at midnight. Exact-midnight records can be
returned by adjacent intervals and are deduplicated. Reuse the same run date to resume.
The saved plan records the initial API total and each partition's expected count.
Run the same command with `--verify-only` to check page checksums, partition
totals and unique LEI counts without network calls. Parallel workers share a
single request-start limiter for the GLEIF host.
The loader parses one raw page at a time and keeps the newest projected record
per LEI. The MCA mirror can be scanned locally for those registry IDs using
`src.ingest.mca_exact --registry-export`; the full mirror need not be loaded
into the warehouse.

For a new ingestion cycle, after the warehouse load, run `.venv/bin/python -m src.ingest.mca_exact` to query the MCA OGD resource for CIN-shaped GLEIF references missing from the current company dimension. The command records successful responses, including exact misses, and can resume after an API limit. Set `DATA_GOV_IN_API_KEY` for a registered API key. Load the warehouse again to apply the saved results.

The same command accepts `--registry-export PATH` for the [pinned Companies.Directory export of MCA OGD data](https://huggingface.co/datasets/companies-directory/india-companies-official/tree/ccc0be439c3dd2631babe4a25efdd6c86833aebb). The export is a Companies.Directory CC BY 4.0 compilation of MCA data published through OGD under GODL India. Only rows with exact candidate CINs are landed. Direct MCA records take precedence over the compilation. The mirror supplies name, status, and state, and unavailable fields remain null.

`warehouse.dim_llp` uses LLPINs from the MCA feed. `warehouse.bridge_lei_identifier` stores PAN- and GSTIN-shaped GLEIF source references and labels PAN segments derived from checksum-passing GSTINs. Its checksum field describes local format validation. GST registration verification requires credentials for an authorized provider.

For broader LLP coverage, the registered OGD API supports the empty
`CompanyClass` filter used by the LLP feed. Land it separately with
`.venv/bin/python -m src.ingest.mca_ingest --llp-only --page-size 500`
when your API key supports that page size. The loader selects exact GLEIF LLPIN
targets from those pages. The public sample key is limited to ten rows per
request; `.venv/bin/python -m src.ingest.mca_exact --llp-with-tax --limit 100`
supports a smaller, resumable lookup prioritized by tax identity evidence.

### MCA, LEI, GSTIN and PAN crosswalk

`warehouse.bridge_lei_registry_reference` preserves the source's primary and
secondary registration/validation authorities, raw identifier values and
checksum outcomes. `warehouse.v_gleif_mca_tax_reference` retains source-attributed
registry and tax chains even if the corresponding MCA master row is unavailable.
`warehouse.v_mca_tax_identifier_link` joins the
MCA-registered CIN or LLPIN to tax references on the same LEI, and
`warehouse.v_mca_gstin_pan_links` exposes the checksum-passing GSTIN and
embedded PAN with separate flags for agreement with an Income Tax PAN or IEC,
and for conflicting or shared PANs. These are evidence from the captured
registry records; live taxpayer-status verification uses an authorized provider.

To review unresolved CINs that have an exact normalized name and matching
state, incorporation year and registration-number components in the mirror,
run `.venv/bin/python -m src.ingest.mca_alias_review --registry-export PATH`.
Its output is stored as a separate candidate inventory and excluded from
exact joins. The measured full run is documented in
[the run report](docs/runs/2026-12-18_full_gleif_mca.md).


For the immutable finishing workflow, use `.venv/bin/python -m warehouse.finishing.mca_lookup --kind LLPIN --limit 50` and `.venv/bin/python -m warehouse.finishing.gleif_level2 --relationships 40 --exceptions 20` only when source access is permitted. Both checkpoint outside `data/raw`. The regular warehouse loader applies saved MCA records and refreshes all audits. `warehouse.finishing.run` refreshes derived tables without fetching new records. See the [blocked-items register](docs/blocked_items.md) for authorized bulk and vendor completion routes.
