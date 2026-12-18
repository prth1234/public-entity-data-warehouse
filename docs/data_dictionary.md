# Warehouse data dictionary

Observed catalog of the finished DuckDB database. Primary and unique keys are enforced where indicated; logical keys describe join grain for staging and audit tables. The joins are analytical relationships. Key columns and source provenance are listed with each table.

## Provenance and link semantics

- `source`, `source_version`, `ingested_at`, `source_artifact`, `source_url`, `fetched_at` and `published_at` identify supplier, version, artifact and observation timestamps.
- `source_type` / `mca_source_type`: `direct_official` or `bulk_copy`. Exact live lookup evidence is available in `mca_official_lookup_evidence`.
- `entity_key` is the persistent MCA company/LLP surrogate. `company_sk` is a version identifier, and CIN changes require authoritative adjudication.
- `gstin_status=reported_not_verified` labels GLEIF claims and synthetic fixtures. Authorized vendor responses occupy a separate table.
- `link_quality` and `tax_link_quality` are review flags. Candidate scores are inferred heuristics. `pincode_source=inferred_from_district` indicates approximate postal linkage.

See [ER diagram](er_diagram.md), [MCA provenance](mca_provenance.md), [CIN history](cin_history.md), [link quality](link_quality.md), and [tax integrity](tax_integrity.md).

## Tables

### `raw_staging.stg_gstin`

Transformed input staging table; retained for reproducibility.

**Key:** gstin

| Column | Type | Nullable |
|---|---|---|
| `gstin` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |
| `pan_segment` | `VARCHAR` | YES |
| `entity_number` | `VARCHAR` | YES |
| `checksum_char` | `VARCHAR` | YES |
| `checksum_valid` | `BOOLEAN` | YES |
| `legal_name` | `VARCHAR` | YES |
| `registration_status` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `gstin_status` | `VARCHAR` | YES |

### `raw_staging.stg_hsn_sac`

Transformed input staging table; retained for reproducibility.

**Key:** code_type, tariff_code

| Column | Type | Nullable |
|---|---|---|
| `tariff_code` | `VARCHAR` | YES |
| `code_type` | `VARCHAR` | YES |
| `description` | `VARCHAR` | YES |
| `chapter_or_group` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |

### `raw_staging.stg_ifsc`

Transformed input staging table; retained for reproducibility.

**Key:** ifsc

| Column | Type | Nullable |
|---|---|---|
| `ifsc` | `VARCHAR` | YES |
| `bank_code` | `VARCHAR` | YES |
| `bank_name` | `VARCHAR` | YES |
| `branch_name` | `VARCHAR` | YES |
| `address` | `VARCHAR` | YES |
| `city` | `VARCHAR` | YES |
| `district` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `micr` | `VARCHAR` | YES |
| `neft` | `BOOLEAN` | YES |
| `rtgs` | `BOOLEAN` | YES |
| `imps` | `BOOLEAN` | YES |
| `upi` | `BOOLEAN` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `pincode_source` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |

### `raw_staging.stg_lei`

Transformed input staging table; retained for reproducibility.

**Key:** lei

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `legal_name` | `VARCHAR` | YES |
| `entity_status` | `VARCHAR` | YES |
| `registration_authority_id` | `VARCHAR` | YES |
| `registered_as` | `VARCHAR` | YES |
| `city` | `VARCHAR` | YES |
| `country` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |

### `raw_staging.stg_lei_identifier`

Transformed input staging table; retained for reproducibility.

**Key:** lei, identifier_type, identifier_value, extraction_method

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `extraction_method` | `VARCHAR` | YES |
| `source_field` | `VARCHAR` | YES |
| `registration_authority_id` | `VARCHAR` | YES |
| `gstin_checksum_valid` | `BOOLEAN` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `gstin_status` | `VARCHAR` | YES |

### `raw_staging.stg_lei_registry_reference`

Transformed input staging table; retained for reproducibility.

**Key:** lei, authority_id, identifier_value, source_field

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `authority_id` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `source_field` | `VARCHAR` | YES |
| `pan_value` | `VARCHAR` | YES |
| `gstin_checksum_valid` | `BOOLEAN` | YES |
| `corroboration_level` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `gstin_status` | `VARCHAR` | YES |

### `raw_staging.stg_llp`

Transformed input staging table; retained for reproducibility.

**Key:** llpin

| Column | Type | Nullable |
|---|---|---|
| `llpin` | `VARCHAR` | YES |
| `llp_name` | `VARCHAR` | YES |
| `llp_status` | `VARCHAR` | YES |
| `roc_code` | `VARCHAR` | YES |
| `registration_date` | `VARCHAR` | YES |
| `registered_address` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `source_type` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |

### `raw_staging.stg_mca`

Transformed input staging table; retained for reproducibility.

**Key:** cin

| Column | Type | Nullable |
|---|---|---|
| `cin` | `VARCHAR` | YES |
| `company_name` | `VARCHAR` | YES |
| `company_status` | `VARCHAR` | YES |
| `listing_status` | `VARCHAR` | YES |
| `cin_listing_flag` | `VARCHAR` | YES |
| `industry_code` | `VARCHAR` | YES |
| `cin_state_code` | `VARCHAR` | YES |
| `incorporation_year` | `BIGINT` | YES |
| `ownership_type` | `VARCHAR` | YES |
| `registration_number` | `VARCHAR` | YES |
| `roc_code` | `VARCHAR` | YES |
| `company_category` | `VARCHAR` | YES |
| `company_class` | `VARCHAR` | YES |
| `industrial_classification` | `VARCHAR` | YES |
| `authorized_capital` | `DOUBLE` | YES |
| `paidup_capital` | `DOUBLE` | YES |
| `registration_date` | `VARCHAR` | YES |
| `registered_address` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |
| `source_type` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |

### `raw_staging.stg_pincode`

Transformed input staging table; retained for reproducibility.

**Key:** pincode

| Column | Type | Nullable |
|---|---|---|
| `pincode` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `district` | `VARCHAR` | YES |
| `office_name` | `VARCHAR` | YES |
| `office_count` | `BIGINT` | YES |
| `source` | `VARCHAR` | YES |
| `ingested_at` | `VARCHAR` | YES |
| `source_version` | `VARCHAR` | YES |

### `warehouse.bridge_entity_pan_gstin`

Exact registry-linked entity/LEI/PAN/GSTIN one-to-many source-reported crosswalk.

**Key:** entity_key, registry_id, lei, pan, gstin (unique index)

| Column | Type | Nullable |
|---|---|---|
| `entity_key` | `VARCHAR` | YES |
| `registry_id_type` | `VARCHAR` | YES |
| `registry_id` | `VARCHAR` | YES |
| `lei` | `VARCHAR` | YES |
| `pan` | `VARCHAR` | YES |
| `gstin` | `VARCHAR` | YES |
| `income_tax_pan_agrees` | `BOOLEAN` | YES |
| `dgft_iec_agrees` | `BOOLEAN` | YES |
| `mca_source` | `VARCHAR` | YES |
| `mca_source_type` | `VARCHAR` | YES |
| `pan_conflict` | `BOOLEAN` | YES |
| `tax_link_quality` | `VARCHAR` | YES |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.bridge_lei_identifier`

Primary GLEIF identifier extraction and checksum-based PAN segment derivation.

**Key:** lei, identifier_type, identifier_value, extraction_method (primary key)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | NO |
| `identifier_type` | `VARCHAR` | NO |
| `identifier_value` | `VARCHAR` | NO |
| `extraction_method` | `VARCHAR` | NO |
| `source_field` | `VARCHAR` | NO |
| `registration_authority_id` | `VARCHAR` | YES |
| `gstin_checksum_valid` | `BOOLEAN` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.bridge_lei_mca_bulk_exact`

Exact GLEIF registry reference pairs with pinned third-party MCA copy rows.

**Key:** lei, identifier_type, identifier_value (unique index)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `mca_name` | `VARCHAR` | YES |
| `mca_status` | `VARCHAR` | YES |
| `mca_pincode` | `VARCHAR` | YES |
| `mca_state` | `VARCHAR` | YES |
| `mca_source` | `VARCHAR` | YES |
| `mca_source_type` | `VARCHAR` | YES |
| `gleif_name` | `VARCHAR` | YES |
| `gleif_status` | `VARCHAR` | YES |
| `gleif_pincode` | `VARCHAR` | YES |
| `gleif_region` | `VARCHAR` | YES |
| `gleif_state` | `VARCHAR` | YES |
| `pan_conflict` | `BOOLEAN` | YES |
| `name_exact` | `BOOLEAN` | YES |
| `name_normalized` | `BOOLEAN` | YES |
| `status_agrees` | `BOOLEAN` | YES |
| `pincode_agrees` | `BOOLEAN` | YES |
| `state_agrees` | `BOOLEAN` | YES |
| `link_quality` | `VARCHAR` | YES |

### `warehouse.bridge_lei_mca_direct_exact`

Exact GLEIF registry reference pairs with directly obtained official MCA rows.

**Key:** lei, identifier_type, identifier_value (unique index)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `mca_name` | `VARCHAR` | YES |
| `mca_status` | `VARCHAR` | YES |
| `mca_pincode` | `VARCHAR` | YES |
| `mca_state` | `VARCHAR` | YES |
| `mca_source` | `VARCHAR` | YES |
| `mca_source_type` | `VARCHAR` | YES |
| `gleif_name` | `VARCHAR` | YES |
| `gleif_status` | `VARCHAR` | YES |
| `gleif_pincode` | `VARCHAR` | YES |
| `gleif_region` | `VARCHAR` | YES |
| `gleif_state` | `VARCHAR` | YES |
| `pan_conflict` | `BOOLEAN` | YES |
| `name_exact` | `BOOLEAN` | YES |
| `name_normalized` | `BOOLEAN` | YES |
| `status_agrees` | `BOOLEAN` | YES |
| `pincode_agrees` | `BOOLEAN` | YES |
| `state_agrees` | `BOOLEAN` | YES |
| `link_quality` | `VARCHAR` | YES |

### `warehouse.bridge_lei_registry_reference`

Source-attested typed primary/secondary registry identifiers, authority and artifact.

**Key:** lei, authority_id, identifier_value, source_field (primary key)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | NO |
| `authority_id` | `VARCHAR` | NO |
| `identifier_type` | `VARCHAR` | NO |
| `identifier_value` | `VARCHAR` | NO |
| `source_field` | `VARCHAR` | NO |
| `pan_value` | `VARCHAR` | YES |
| `gstin_checksum_valid` | `BOOLEAN` | YES |
| `corroboration_level` | `VARCHAR` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `source_artifact` | `VARCHAR` | NO |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.cin_candidate_review`

Unresolved CIN and name-matched alternate candidates or no-candidate reason; review only.

**Key:** reported_cin, lei, candidate_cin (nullable for no candidate)

| Column | Type | Nullable |
|---|---|---|
| `reported_cin` | `VARCHAR` | YES |
| `lei` | `VARCHAR` | YES |
| `legal_name` | `VARCHAR` | YES |
| `candidate_cin` | `VARCHAR` | YES |
| `candidate_name` | `VARCHAR` | YES |
| `classification` | `VARCHAR` | YES |
| `score` | `DECIMAL(2,1)` | YES |
| `reason` | `VARCHAR` | YES |
| `candidate_source_type` | `VARCHAR` | YES |

### `warehouse.cin_history`

Persistent entity identity, observed CIN interval and evidence for any approved change.

**Key:** cin (primary key)

| Column | Type | Nullable |
|---|---|---|
| `entity_key` | `VARCHAR` | NO |
| `cin` | `VARCHAR` | NO |
| `valid_from` | `VARCHAR` | NO |
| `valid_to` | `VARCHAR` | YES |
| `evidence_source` | `VARCHAR` | NO |
| `confidence` | `VARCHAR` | NO |
| `source_type` | `VARCHAR` | YES |

### `warehouse.cin_prior_candidate_audit`

Previous candidate inventory overlap with expanded review.

**Key:** singleton

| Column | Type | Nullable |
|---|---|---|
| `previous_pairs` | `BIGINT` | YES |
| `retained_pairs` | `BIGINT` | YES |

### `warehouse.dim_bank_branch`

IFSC bank branch, payment rails and recorded or district-inferred postal code.

**Key:** ifsc (primary key)

| Column | Type | Nullable |
|---|---|---|
| `ifsc` | `VARCHAR` | NO |
| `bank_code` | `VARCHAR` | NO |
| `bank_name` | `VARCHAR` | YES |
| `branch_name` | `VARCHAR` | YES |
| `address` | `VARCHAR` | YES |
| `city` | `VARCHAR` | YES |
| `district` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `micr` | `VARCHAR` | YES |
| `neft` | `BOOLEAN` | YES |
| `rtgs` | `BOOLEAN` | YES |
| `imps` | `BOOLEAN` | YES |
| `upi` | `BOOLEAN` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `pincode_source` | `VARCHAR` | YES |

### `warehouse.dim_company`

SCD2 MCA company versions; company_sk is version key and entity_key is persistent.

**Key:** company_sk (primary key)

| Column | Type | Nullable |
|---|---|---|
| `company_sk` | `VARCHAR` | NO |
| `cin` | `VARCHAR` | NO |
| `company_name` | `VARCHAR` | YES |
| `company_status` | `VARCHAR` | YES |
| `listing_status` | `VARCHAR` | YES |
| `industry_code` | `VARCHAR` | YES |
| `cin_state_code` | `VARCHAR` | YES |
| `incorporation_year` | `INTEGER` | YES |
| `ownership_type` | `VARCHAR` | YES |
| `registration_number` | `VARCHAR` | YES |
| `roc_code` | `VARCHAR` | YES |
| `company_category` | `VARCHAR` | YES |
| `company_class` | `VARCHAR` | YES |
| `industrial_classification` | `VARCHAR` | YES |
| `authorized_capital` | `DOUBLE` | YES |
| `paidup_capital` | `DOUBLE` | YES |
| `registration_date` | `VARCHAR` | YES |
| `registered_address` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `record_hash` | `VARCHAR` | NO |
| `valid_from` | `VARCHAR` | NO |
| `valid_to` | `VARCHAR` | NO |
| `is_current` | `BOOLEAN` | NO |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `source_type` | `VARCHAR` | YES |
| `entity_key` | `VARCHAR` | YES |

### `warehouse.dim_gstin`

Structurally shaped source-reported GSTINs and separately sourced synthetic fixtures.

**Key:** gstin (primary key)

| Column | Type | Nullable |
|---|---|---|
| `gstin` | `VARCHAR` | NO |
| `gst_state_code` | `VARCHAR` | NO |
| `pan_segment` | `VARCHAR` | NO |
| `entity_number` | `VARCHAR` | NO |
| `checksum_char` | `VARCHAR` | NO |
| `checksum_valid` | `BOOLEAN` | NO |
| `legal_name` | `VARCHAR` | YES |
| `registration_status` | `VARCHAR` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.dim_hsn_sac`

Tariff master keyed by code type and tariff code.

**Key:** code_type, tariff_code (primary key)

| Column | Type | Nullable |
|---|---|---|
| `code_type` | `VARCHAR` | NO |
| `tariff_code` | `VARCHAR` | NO |
| `description` | `VARCHAR` | YES |
| `chapter_or_group` | `VARCHAR` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |

### `warehouse.dim_lei`

Unique latest GLEIF legal entity identifier and core fields.

**Key:** lei (primary key)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | NO |
| `legal_name` | `VARCHAR` | YES |
| `entity_status` | `VARCHAR` | YES |
| `registration_authority_id` | `VARCHAR` | YES |
| `registered_as` | `VARCHAR` | YES |
| `city` | `VARCHAR` | YES |
| `country` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |

### `warehouse.dim_llp`

Current official LLP master keyed by LLPIN; persistent entity_key.

**Key:** llpin (primary key)

| Column | Type | Nullable |
|---|---|---|
| `llpin` | `VARCHAR` | NO |
| `llp_name` | `VARCHAR` | YES |
| `llp_status` | `VARCHAR` | YES |
| `roc_code` | `VARCHAR` | YES |
| `registration_date` | `VARCHAR` | YES |
| `registered_address` | `VARCHAR` | YES |
| `state_name` | `VARCHAR` | YES |
| `gst_state_code` | `VARCHAR` | YES |
| `pincode` | `VARCHAR` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `source_type` | `VARCHAR` | YES |
| `entity_key` | `VARCHAR` | YES |

### `warehouse.dim_pincode`

India Post postal code master with district/state attributes.

**Key:** pincode (primary key)

| Column | Type | Nullable |
|---|---|---|
| `pincode` | `VARCHAR` | NO |
| `state_name` | `VARCHAR` | YES |
| `district` | `VARCHAR` | YES |
| `office_name` | `VARCHAR` | YES |
| `office_count` | `INTEGER` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |

### `warehouse.dim_state`

GST state code, canonical state and ISO mapping.

**Key:** gst_state_code (primary key)

| Column | Type | Nullable |
|---|---|---|
| `gst_state_code` | `VARCHAR` | NO |
| `iso_state_code` | `VARCHAR` | NO |
| `state_name` | `VARCHAR` | NO |

### `warehouse.fact_company_status_snapshot`

Company state/capital snapshot keyed by input snapshot date and CIN.

**Key:** snapshot_date, cin (primary key)

| Column | Type | Nullable |
|---|---|---|
| `snapshot_date` | `VARCHAR` | NO |
| `cin` | `VARCHAR` | NO |
| `gst_state_code` | `VARCHAR` | YES |
| `company_status` | `VARCHAR` | YES |
| `authorized_capital` | `DOUBLE` | YES |
| `paidup_capital` | `DOUBLE` | YES |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `source_type` | `VARCHAR` | YES |

### `warehouse.fact_gst_registration`

Synthetic GSTIN validator fixture snapshot, not a live registration fact.

**Key:** snapshot_date, gstin (primary key)

| Column | Type | Nullable |
|---|---|---|
| `gstin` | `VARCHAR` | NO |
| `gst_state_code` | `VARCHAR` | NO |
| `pan_segment` | `VARCHAR` | NO |
| `registration_status` | `VARCHAR` | NO |
| `checksum_valid` | `BOOLEAN` | NO |
| `snapshot_date` | `VARCHAR` | NO |
| `source` | `VARCHAR` | NO |
| `ingested_at` | `VARCHAR` | NO |
| `source_version` | `VARCHAR` | NO |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.gleif_landing_audit`

Immutable full-run plan and page checksum audit evidence.

**Key:** run_date (primary key)

| Column | Type | Nullable |
|---|---|---|
| `run_date` | `DATE` | NO |
| `reported_total` | `INTEGER` | YES |
| `planned_rows` | `INTEGER` | YES |
| `landed_rows` | `INTEGER` | YES |
| `unique_leis` | `INTEGER` | YES |
| `duplicate_leis` | `INTEGER` | YES |
| `midnight_boundary_duplicates` | `INTEGER` | YES |
| `partitions` | `INTEGER` | YES |
| `pages` | `INTEGER` | YES |
| `error_count` | `INTEGER` | YES |
| `errors` | `JSON` | YES |

### `warehouse.gleif_partition_gap_check`

Public API counts for uncovered date intervals.

**Key:** start_date, end_date (primary key)

| Column | Type | Nullable |
|---|---|---|
| `start_date` | `DATE` | NO |
| `end_date` | `DATE` | NO |
| `api_record_count` | `INTEGER` | YES |
| `published_at` | `TIMESTAMP WITH TIME ZONE` | YES |
| `fetched_at` | `TIMESTAMP WITH TIME ZONE` | YES |

### `warehouse.gstin_integrity`

All GST-authority refs, including invalid formats; checksum, state, PAN agreement and type flags.

**Key:** lei, gstin, source_field

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `gstin` | `VARCHAR` | YES |
| `source_field` | `VARCHAR` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `structure_valid` | `BOOLEAN` | YES |
| `checksum_valid` | `BOOLEAN` | YES |
| `gst_state_code` | `VARCHAR` | YES |
| `state_code_valid` | `BOOLEAN` | YES |
| `embedded_pan` | `VARCHAR` | YES |
| `income_tax_pan_values` | `VARCHAR[]` | YES |
| `income_tax_pan_agrees` | `BOOLEAN` | YES |
| `pan_type_agrees` | `BOOLEAN` | YES |
| `gstin_status` | `VARCHAR` | YES |

### `warehouse.lei_details`

Typed registration dates, available legal address and source authority/relationship metadata.

**Key:** lei (unique index)

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `initial_registration_date` | `TIMESTAMP WITH TIME ZONE` | YES |
| `last_update_date` | `TIMESTAMP WITH TIME ZONE` | YES |
| `next_renewal_date` | `TIMESTAMP WITH TIME ZONE` | YES |
| `creation_date` | `TIMESTAMP WITH TIME ZONE` | YES |
| `registration_status` | `VARCHAR` | YES |
| `entity_status_raw` | `VARCHAR` | YES |
| `legal_street` | `VARCHAR` | YES |
| `legal_region` | `VARCHAR` | YES |
| `postal_code_raw` | `VARCHAR` | YES |
| `jurisdiction` | `VARCHAR` | YES |
| `legal_form` | `VARCHAR` | YES |
| `other_validation_authorities` | `JSON` | YES |
| `direct_parent_links` | `JSON` | YES |
| `ultimate_parent_links` | `JSON` | YES |
| `source` | `VARCHAR` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `ingested_at` | `TIMESTAMP WITH TIME ZONE` | YES |

### `warehouse.lei_relationship`

Retrieved live GLEIF Level 2 parent or explicit reporting exception and response evidence.

**Key:** child_lei, relationship_type (primary key)

| Column | Type | Nullable |
|---|---|---|
| `child_lei` | `VARCHAR` | NO |
| `parent_lei` | `VARCHAR` | YES |
| `relationship_type` | `VARCHAR` | NO |
| `exception_reason` | `VARCHAR` | YES |
| `source_record_type` | `VARCHAR` | YES |
| `relationship_status` | `VARCHAR` | YES |
| `source_record_id` | `VARCHAR` | YES |
| `source_url` | `VARCHAR` | YES |
| `source` | `VARCHAR` | YES |
| `published_at` | `TIMESTAMP WITH TIME ZONE` | YES |
| `fetched_at` | `TIMESTAMP WITH TIME ZONE` | YES |

### `warehouse.mca_bulk_inventory`

Pinned third-party CSV counts, CIN/LLPIN shapes, struck-off status and postal completeness.

**Key:** singleton

| Column | Type | Nullable |
|---|---|---|
| `total_rows` | `BIGINT` | YES |
| `cin_rows` | `BIGINT` | YES |
| `llpin_rows` | `BIGINT` | YES |
| `strike_off_rows` | `BIGINT` | YES |
| `nonempty_zip_rows` | `BIGINT` | YES |

### `warehouse.mca_official_lookup_evidence`

Historical or checkpointed exact official query outcome and source artifact.

**Key:** identifier_value, lookup_batch, source_artifact

| Column | Type | Nullable |
|---|---|---|
| `identifier_value` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `found` | `BOOLEAN` | YES |
| `fetched_at` | `TIMESTAMP WITH TIME ZONE` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `lookup_batch` | `VARCHAR` | YES |
| `source_type` | `VARCHAR` | YES |

### `warehouse.mca_source_comparison`

Overlapping direct and bulk CIN values, comparator availability and disagreement.

**Key:** cin

| Column | Type | Nullable |
|---|---|---|
| `cin` | `VARCHAR` | YES |
| `official_name` | `VARCHAR` | YES |
| `bulk_name` | `VARCHAR` | YES |
| `official_status` | `VARCHAR` | YES |
| `bulk_status` | `VARCHAR` | YES |
| `official_address` | `VARCHAR` | YES |
| `bulk_city` | `VARCHAR` | YES |
| `official_pincode` | `VARCHAR` | YES |
| `bulk_pincode` | `VARCHAR` | YES |
| `name_agrees` | `BOOLEAN` | YES |
| `status_agrees` | `BOOLEAN` | YES |
| `address_agrees` | `BOOLEAN` | YES |
| `pincode_agrees` | `BOOLEAN` | YES |
| `official_source_type` | `VARCHAR` | YES |
| `bulk_source_type` | `VARCHAR` | YES |

### `warehouse.pan_conflict_detail`

Evidence rows for observed multiple/shared PAN conflicts and undetermined cause.

**Key:** registry_id, lei, authority_id, identifier_value, source_field

| Column | Type | Nullable |
|---|---|---|
| `registry_id_type` | `VARCHAR` | YES |
| `registry_id` | `VARCHAR` | YES |
| `lei` | `VARCHAR` | YES |
| `mca_name` | `VARCHAR` | YES |
| `mca_source_type` | `VARCHAR` | YES |
| `authority_id` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `source_field` | `VARCHAR` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `pan` | `VARCHAR` | YES |
| `conflicting_pans_for_registry` | `BOOLEAN` | YES |
| `pan_shared_across_registries` | `BOOLEAN` | YES |
| `observed_pattern` | `VARCHAR` | YES |
| `root_cause` | `VARCHAR` | YES |
| `investigation_note` | `VARCHAR` | YES |

### `warehouse.pan_type_integrity`

Reported PAN, IEC and GSTIN segment vs CIN/LLPIN entity-type consistency.

**Key:** registry_type, registry_id, lei, authority_id, identifier_value, source_field

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `registry_type` | `VARCHAR` | YES |
| `registry_id` | `VARCHAR` | YES |
| `authority_id` | `VARCHAR` | YES |
| `identifier_type` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `source_field` | `VARCHAR` | YES |
| `source_artifact` | `VARCHAR` | YES |
| `pan` | `VARCHAR` | YES |
| `expected_pan_type` | `VARCHAR` | YES |
| `type_agrees` | `BOOLEAN` | YES |

### `warehouse.registry_gap_reason`

Signed contribution rows reconciling distinct registry IDs and LEI record totals.

**Key:** lei, identifier_value, reason_code

| Column | Type | Nullable |
|---|---|---|
| `lei` | `VARCHAR` | YES |
| `identifier_value` | `VARCHAR` | YES |
| `reason_code` | `VARCHAR` | YES |
| `gap_delta` | `INTEGER` | YES |

### `warehouse.source_metadata`

MCA provenance, source type, license, snapshot and pinned artifact fingerprint.

**Key:** source (primary key)

| Column | Type | Nullable |
|---|---|---|
| `source` | `VARCHAR` | NO |
| `source_type` | `VARCHAR` | YES |
| `upstream` | `VARCHAR` | YES |
| `license` | `VARCHAR` | YES |
| `snapshot_date` | `DATE` | YES |
| `artifact_url` | `VARCHAR` | YES |
| `artifact_sha256` | `VARCHAR` | YES |
| `scope_note` | `VARCHAR` | YES |

### `warehouse.vendor_gstin_lookup`

Independent authorized live GSTN/GSP response export inventory; empty until available.

**Key:** gstin, provider, response_id (primary key)

| Column | Type | Nullable |
|---|---|---|
| `gstin` | `VARCHAR` | NO |
| `provider` | `VARCHAR` | NO |
| `response_id` | `VARCHAR` | NO |
| `taxpayer_status` | `VARCHAR` | YES |
| `queried_at` | `TIMESTAMP WITH TIME ZONE` | YES |
| `source_url` | `VARCHAR` | YES |
| `authority` | `VARCHAR` | YES |
| `evidence_artifact` | `VARCHAR` | YES |

## Analytical views

| View | Columns |
|---|---|
| `warehouse.v_bank_pincode_provenance` | `pincode_source`, `branch_count`, `district_inferred`, `caveat` |
| `warehouse.v_cin_candidate_classification` | `reported_cin`, `classification`, `score`, `candidate_count` |
| `warehouse.v_disagreement_patterns` | `identifier_type`, `name_normalized`, `status_agrees`, `pincode_agrees`, `state_agrees`, `pan_conflict`, `link_rows` |
| `warehouse.v_entity_pan_gstin` | `entity_key`, `registry_id_type`, `registry_id`, `lei`, `pan`, `gstin`, `income_tax_pan_agrees`, `dgft_iec_agrees`, `mca_source`, `mca_source_type`, `pan_conflict`, `tax_link_quality`, `gstin_status` |
| `warehouse.v_exact_agreement_rates` | `identifier_type`, `mca_source_type`, `link_rows`, `name_exact_comparable`, `name_exact_agrees`, `name_normalized_comparable`, `name_normalized_agrees`, `status_comparable`, `status_agrees`, `pincode_comparable`, `pincode_agrees`, `state_comparable`, `state_agrees` |
| `warehouse.v_exact_link_agreement` | `lei`, `identifier_type`, `identifier_value`, `mca_name`, `mca_status`, `mca_pincode`, `mca_state`, `mca_source`, `mca_source_type`, `gleif_name`, `gleif_status`, `gleif_pincode`, `gleif_region`, `gleif_state`, `pan_conflict`, `name_exact`, `name_normalized`, `status_agrees`, `pincode_agrees`, `state_agrees`, `link_quality` |
| `warehouse.v_gleif_mca_tax_reference` | `registry_id_type`, `registry_id`, `lei`, `authority_id`, `identifier_type`, `identifier_value`, `pan_value`, `gstin_status` |
| `warehouse.v_lei_bank_pincode` | `lei`, `pincode`, `recorded_branch_count`, `inferred_branch_count`, `pincode_caveat` |
| `warehouse.v_lei_check_digit` | `lei`, `registration_authority_id`, `checksum_valid` |
| `warehouse.v_level2_coverage` | `relationship_type`, `advertised_type`, `children`, `retrieved`, `parent_records`, `exception_records` |
| `warehouse.v_link_quality_distribution` | `identifier_type`, `mca_source_type`, `link_quality`, `link_rows`, `registry_ids` |
| `warehouse.v_linked_entity_breakdown` | `registry_type`, `dimension`, `category`, `source_type`, `registry_ids`, `population_caveat` |
| `warehouse.v_mca_exact_links` | `lei`, `identifier_type`, `identifier_value`, `mca_name`, `mca_status`, `mca_pincode`, `mca_state`, `mca_source`, `mca_source_type` |
| `warehouse.v_mca_gstin_pan_links` | `registry_id_type`, `registry_id`, `mca_name`, `mca_source`, `lei`, `gstin`, `pan`, `mca_source_type`, `gstin_status`, `income_tax_pan_agrees`, `dgft_iec_agrees`, `conflicting_pans_for_registry`, `pan_shared_across_registries` |
| `warehouse.v_mca_registry_references` | `lei`, `identifier_type`, `identifier_value` |
| `warehouse.v_mca_source_disagreements` | `cin`, `official_name`, `bulk_name`, `official_status`, `bulk_status`, `official_address`, `bulk_city`, `official_pincode`, `bulk_pincode`, `name_agrees`, `status_agrees`, `address_agrees`, `pincode_agrees`, `official_source_type`, `bulk_source_type` |
| `warehouse.v_mca_tax_identifier_link` | `registry_id_type`, `registry_id`, `mca_name`, `mca_source`, `lei`, `authority_id`, `identifier_type`, `identifier_value`, `pan_value`, `mca_source_type`, `gstin_status` |
| `warehouse.v_pan_conflicted_registry` | `registry_id_type`, `registry_id`, `conflicting_pans_for_registry`, `pan_shared_across_registries` |
| `warehouse.v_resolution_funnel` | `identifier_type`, `lei_records`, `resolved_leis`, `unresolved_leis`, `distinct_ids`, `resolved_ids`, `unresolved_ids` |
| `warehouse.v_vendor_gstin_latest` | `gstin`, `provider`, `response_id`, `taxpayer_status`, `queried_at`, `source_url`, `authority`, `evidence_artifact`, `gstin_status` |
