# Warehouse ER diagram

Observed table names and keys. The relationships depict logical join paths; optional and inferred links are labeled. Source-specific exact links, candidates and vendor lookups have separate physical tables.

```mermaid
erDiagram
    staging_stg_gstin {
        string gstin
        string pan_segment
        string source
        string gstin_status
    }
    staging_stg_hsn_sac {
        string tariff_code
        string code_type
        string source
    }
    staging_stg_ifsc {
        string ifsc
        string pincode
        string source
        string pincode_source
    }
    staging_stg_lei {
        string lei
        string pincode
        string source
    }
    staging_stg_lei_identifier {
        string lei
        string identifier_type
        string identifier_value
        string extraction_method
        string source
        string gstin_status
    }
    staging_stg_lei_registry_reference {
        string lei
        string authority_id
        string identifier_value
        string source_field
        string source
        string source_artifact
        string gstin_status
    }
    staging_stg_llp {
        string llpin
        string pincode
        string source
        string source_type
    }
    staging_stg_mca {
        string cin
        string pincode
        string source
        string source_type
    }
    staging_stg_pincode {
        string pincode
        string source
    }
    bridge_entity_pan_gstin {
        string entity_key UK
        string registry_id UK
        string lei UK
        string pan UK
        string gstin UK
        string mca_source_type
        string gstin_status
    }
    bridge_lei_identifier {
        string lei PK
        string identifier_type PK
        string identifier_value PK
        string extraction_method PK
        string source
        string gstin_status
    }
    bridge_lei_mca_bulk_exact {
        string lei UK
        string identifier_type UK
        string identifier_value UK
        string mca_source_type
        string link_quality
    }
    bridge_lei_mca_direct_exact {
        string lei UK
        string identifier_type UK
        string identifier_value UK
        string mca_source_type
        string link_quality
    }
    bridge_lei_registry_reference {
        string lei PK
        string authority_id PK
        string identifier_value PK
        string source_field PK
        string source
        string source_artifact
        string gstin_status
    }
    cin_candidate_review {
        string reported_cin
        string lei
    }
    cin_history {
        string entity_key
        string cin PK
        string valid_from
        string valid_to
        string confidence
        string source_type
    }
    cin_prior_candidate_audit {
        int previous_pairs
    }
    dim_bank_branch {
        string ifsc PK
        string pincode
        string source
        string pincode_source
    }
    dim_company {
        string company_sk PK
        string cin
        string pincode
        string record_hash
        string valid_from
        string valid_to
        string source
        string source_type
        string entity_key
    }
    dim_gstin {
        string gstin PK
        string pan_segment
        string source
        string gstin_status
    }
    dim_hsn_sac {
        string code_type PK
        string tariff_code PK
        string source
    }
    dim_lei {
        string lei PK
        string pincode
        string source
    }
    dim_llp {
        string llpin PK
        string pincode
        string source
        string source_type
        string entity_key
    }
    dim_pincode {
        string pincode PK
        string source
    }
    dim_state {
        string gst_state_code PK
    }
    fact_company_status_snapshot {
        string snapshot_date PK
        string cin PK
        string source
        string source_type
    }
    fact_gst_registration {
        string gstin PK
        string pan_segment
        string snapshot_date PK
        string source
        string gstin_status
    }
    gleif_landing_audit {
        date run_date PK
    }
    gleif_partition_gap_check {
        date start_date PK
        date end_date PK
    }
    gstin_integrity {
        string lei
        string gstin
        string source_field
        string source_artifact
        string source
        string gstin_status
    }
    lei_details {
        string lei UK
        string source
        string source_artifact
    }
    lei_relationship {
        string child_lei PK
        string parent_lei
        string relationship_type PK
        string source
    }
    mca_bulk_inventory {
        int total_rows
    }
    mca_official_lookup_evidence {
        string identifier_value
        string source_artifact
        string lookup_batch
        string source_type
    }
    mca_source_comparison {
        string cin
    }
    pan_conflict_detail {
        string registry_id
        string lei
        string mca_source_type
        string authority_id
        string identifier_value
        string source_field
        string source_artifact
        string pan
    }
    pan_type_integrity {
        string lei
        string registry_type
        string registry_id
        string authority_id
        string identifier_value
        string source_field
        string source_artifact
        string pan
    }
    registry_gap_reason {
        string lei
        string identifier_value
        string reason_code
    }
    source_metadata {
        string source PK
        string source_type
        date snapshot_date
    }
    vendor_gstin_lookup {
        string gstin PK
        string provider PK
        string response_id PK
    }
    staging_stg_ifsc o|--o{ dim_bank_branch : "IFSC load"
    staging_stg_mca o|--o{ dim_company : "CIN load"
    staging_stg_llp o|--o{ dim_llp : "LLPIN load"
    staging_stg_lei o|--o{ dim_lei : "LEI load"
    staging_stg_lei_registry_reference o|--o{ bridge_lei_registry_reference : "source reference load"
    staging_stg_lei_identifier o|--o{ bridge_lei_identifier : "identifier load"
    staging_stg_pincode o|--o{ dim_pincode : "postal load"
    staging_stg_hsn_sac o|--o{ dim_hsn_sac : "tariff load"
    staging_stg_gstin o|--o{ fact_gst_registration : "fixture load"
    staging_stg_gstin o|--o{ dim_gstin : "fixture load"
    dim_company o|--o{ fact_company_status_snapshot : "snapshot CIN"
    dim_gstin o|--o{ fact_gst_registration : "synthetic GSTIN"
    dim_company o|--o{ cin_history : "entity key and CIN"
    dim_lei o|--o{ lei_details : "LEI"
    dim_lei o|--o{ bridge_lei_registry_reference : "LEI"
    dim_lei o|--o{ bridge_lei_identifier : "LEI"
    dim_lei o|--o{ bridge_lei_mca_direct_exact : "LEI"
    dim_lei o|--o{ bridge_lei_mca_bulk_exact : "LEI"
    dim_company o|--o{ bridge_lei_mca_direct_exact : "CIN conditional"
    dim_llp o|--o{ bridge_lei_mca_direct_exact : "LLPIN conditional"
    dim_company o|--o{ bridge_lei_mca_bulk_exact : "CIN conditional"
    dim_llp o|--o{ bridge_lei_mca_bulk_exact : "LLPIN conditional"
    dim_lei o|--o{ bridge_entity_pan_gstin : "LEI"
    dim_company o|--o{ bridge_entity_pan_gstin : "entity key conditional"
    dim_llp o|--o{ bridge_entity_pan_gstin : "entity key conditional"
    dim_gstin o|--o{ bridge_entity_pan_gstin : "GSTIN evidence"
    dim_lei o|--o{ gstin_integrity : "LEI"
    gstin_integrity o|--o{ dim_gstin : "structural GSTIN"
    bridge_lei_registry_reference o|--o{ pan_type_integrity : "source reference"
    bridge_lei_registry_reference o|--o{ pan_conflict_detail : "source evidence"
    dim_lei o|--o{ registry_gap_reason : "LEI"
    dim_lei o|--o{ cin_candidate_review : "reported LEI only"
    cin_candidate_review o|--o{ cin_prior_candidate_audit : "prior review overlap"
    dim_lei o|--o{ lei_relationship : "child LEI"
    dim_lei o|--o{ lei_relationship : "optional parent exists in cohort"
    dim_gstin o|--o{ vendor_gstin_lookup : "authorized exact GSTIN"
    dim_company o|--o{ mca_source_comparison : "CIN"
    mca_bulk_inventory o|--o{ mca_source_comparison : "pinned copy audit"
    mca_bulk_inventory o|--o{ cin_candidate_review : "pinned copy review"
    dim_llp o|--o{ mca_official_lookup_evidence : "LLPIN query evidence"
    dim_company o|--o{ mca_official_lookup_evidence : "CIN query evidence"
    gleif_landing_audit o|--o{ gleif_partition_gap_check : "snapshot boundary audit"
    dim_state o|--o{ dim_bank_branch : "state code"
    dim_state o|--o{ dim_company : "state code"
    dim_state o|--o{ dim_llp : "state code"
    dim_state o|--o{ dim_gstin : "state code"
    dim_state o|--o{ fact_company_status_snapshot : "state code"
    dim_state o|--o{ fact_gst_registration : "state code"
    dim_pincode o|--o{ dim_bank_branch : "recorded or approximate postal code"
    dim_pincode o|--o{ dim_company : "recorded or approximate postal code"
    dim_pincode o|--o{ dim_llp : "recorded or approximate postal code"
    dim_pincode o|--o{ dim_lei : "recorded or approximate postal code"
    source_metadata o|--o{ dim_company : "source label"
    source_metadata o|--o{ dim_llp : "source label"
    source_metadata o|--o{ fact_company_status_snapshot : "source label"
    source_metadata o|--o{ mca_source_comparison : "source label"
```

Full column definitions and the physical/unique key inventory are in the [data dictionary](data_dictionary.md).
