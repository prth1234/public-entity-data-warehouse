# Full MCA-authority GLEIF linkage run

**Snapshot date** 2026-12-18 (UTC)

## Scope and completeness

The [GLEIF API](https://documenter.getpostman.com/view/7679680/SVYrrxuU?version=latest)
reported **198,462** LEI records for India with registration authority
`RA000394` (MCA). The download used 64 date partitions and 1,030 pages.
Registration-date ranges share midnight boundaries. Two records appeared in
adjacent partitions at midnight, so **198,464** landed rows produced exactly
**198,462 unique LEIs**. All page SHA-256 checks, source filters and partition
record counts passed. A final query returned the same 198,462-record population.

The ignored raw landing contains the plan and reconciliation results at
`data/raw/gleif_lei_mca/_full_plan_2026-12-18.json` and
`data/raw/gleif_lei_mca/_full_audit_2026-12-18.json`.
The warehouse also retains the earlier Indian GLEIF sample, giving 204,690
unique LEIs overall.

## Exact matching against MCA

| Registry ID | Distinct identifiers in GLEIF MCA references | Exact independently loaded MCA IDs | Match rate |
| --- | ---: | ---: | ---: |
| CIN | 175,234 | 170,807 | 97.47% |
| LLPIN | 23,094 | 400 | 1.73% |

The exact joined LEI counts are 170,854 CIN-linked and 400 LLPIN-linked.
Some registry IDs appear on multiple LEIs, which is why the CIN-linked LEI
count differs from the distinct CIN count.

The pinned [MCA OGD mirror by Companies.Directory](https://huggingface.co/datasets/companies-directory/india-companies-official)
contributed 154,160 new company rows during this run. Of 158,587 requested
CINs, 4,427 were absent in the mirror. The public sample key returned no
records for 75 further tax-prioritized exact CIN lookups.

The mirror contains no LLPIN rows. The
[official MCA API](https://data.gov.in/resource/registrars-companies-roc-wise-company-master-data)
returned 362 exact LLP records for tax-prioritized targets. Its public sample
key caps responses at ten rows and rate-limits requests. Full state CSV
downloads require a signed-in account. The LLP match count therefore
reflects the original and newly fetched public MCA rows.

## Source-attributed and independently matched tax chains

GLEIF MCA registration IDs are joined by LEI to GST and PAN validation
references in the three source fields `entity.registeredAs`,
`registration.validatedAs` and `registration.otherValidationAuthorities`.
Authority identifiers are interpreted using the
[GLEIF registration authority list](https://www.gleif.org/en/lei-data/code-lists/gleif-registration-authorities-list).

| Evidence | CINs with GSTIN | LLPINs with GSTIN | Total entities |
| --- | ---: | ---: | ---: |
| GLEIF source-attributed registry ID, LEI, GSTIN and embedded PAN | 30,856 | 4,524 | 35,380 |
| Independent MCA master match, LEI, GSTIN and embedded PAN | 30,412 | 372 | 30,784 |
| Independent MCA match with no observed PAN conflict or sharing across registry IDs | 30,398 | 372 | 30,770 |
| Independent MCA match where an Income Tax PAN reference agrees with the GSTIN PAN | 1,646 | 106 | 1,752 |

The independently matched subset has 31,129 CINs and 373 LLPINs with PAN
evidence from GSTIN, Income Tax PAN or a PAN-shaped IEC. The warehouse
retains 456,020 source registry references with authority, source field,
checksum result where applicable, and source artifact provenance. Fourteen
CINs have differing or shared PAN evidence and are flagged for review.
All linked GSTIN state codes in this run are in the warehouse state master.

GLEIF's tax references and checksum results establish linkage evidence.
Current taxpayer-status verification requires a live authorized GST source.

## Additional review candidates

The exact CIN residuals yielded 2,379 unique alternate-CIN candidates,
including 284 with GSTIN evidence. The candidates agree on normalized name,
CIN state and incorporation year, and registration number, while the full
CIN differs. The separate candidate file is
`data/raw/mca_cin_alias_review/2026-12-18/candidates_0fa5c0d53caa.json`.
These inferred aliases are excluded from exact-match totals.

## Laptop footprint

This run used a Mac with 16 GiB RAM and approximately 12 GiB available disk
space. The 1,030 planned raw API pages occupy 498.9 MiB. The verified MCA
gzip export is approximately 163 MiB and is cached locally. The resulting
DuckDB file is approximately 327 MiB.

The two warehouse loads plus bulk registry matching took 67.1 seconds
in the measured process, with a maximum resident set of 1.74 GiB.
The network landing runs separately. A shared request-start limiter
controls concurrent slices, and each slice has its own checkpoint.
The transformer reads raw pages individually and retains only projected
data for the latest version of each LEI.

The upgraded database is active at `warehouse/zintrl.duckdb`. All 12
tests passed, including the repeated-load and midnight-partition regressions.
The previous database is preserved at
`data/raw/.warehouse-backups/zintrl-before-full-gleif-2026-12-18.duckdb`.

## Reproduction

- `.venv/bin/python -m src.ingest.gleif_full_mca --run-date 2026-12-18 --verify-only`
- `warehouse/full_linkage_metrics.sql` reports exact registry counts and
  source-attributed versus independently matched tax chains.
- `warehouse.v_mca_gstin_pan_links` exposes the exact four-identifier
  crosswalk with direct PAN agreement and conflict flags.
- `src.ingest.mca_alias_review` generates the separate alternate-CIN
  candidate inventory against the pinned mirror.
