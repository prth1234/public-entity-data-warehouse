CREATE SCHEMA IF NOT EXISTS raw_staging;
CREATE SCHEMA IF NOT EXISTS warehouse;

CREATE TABLE IF NOT EXISTS warehouse.dim_state (
    gst_state_code VARCHAR PRIMARY KEY,
    iso_state_code VARCHAR NOT NULL,
    state_name VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_bank_branch (
    ifsc VARCHAR PRIMARY KEY,
    bank_code VARCHAR NOT NULL,
    bank_name VARCHAR,
    branch_name VARCHAR,
    address VARCHAR,
    city VARCHAR,
    district VARCHAR,
    state_name VARCHAR,
    gst_state_code VARCHAR,
    pincode VARCHAR,
    pincode_source VARCHAR,
    micr VARCHAR,
    neft BOOLEAN,
    rtgs BOOLEAN,
    imps BOOLEAN,
    upi BOOLEAN,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_company (
    company_sk VARCHAR PRIMARY KEY,
    cin VARCHAR NOT NULL,
    company_name VARCHAR,
    company_status VARCHAR,
    listing_status VARCHAR,
    industry_code VARCHAR,
    cin_state_code VARCHAR,
    incorporation_year INTEGER,
    ownership_type VARCHAR,
    registration_number VARCHAR,
    roc_code VARCHAR,
    company_category VARCHAR,
    company_class VARCHAR,
    industrial_classification VARCHAR,
    authorized_capital DOUBLE,
    paidup_capital DOUBLE,
    registration_date VARCHAR,
    registered_address VARCHAR,
    state_name VARCHAR,
    gst_state_code VARCHAR,
    pincode VARCHAR,
    record_hash VARCHAR NOT NULL,
    valid_from VARCHAR NOT NULL,
    valid_to VARCHAR NOT NULL,
    is_current BOOLEAN NOT NULL,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_llp (
    llpin VARCHAR PRIMARY KEY,
    llp_name VARCHAR,
    llp_status VARCHAR,
    roc_code VARCHAR,
    registration_date VARCHAR,
    registered_address VARCHAR,
    state_name VARCHAR,
    gst_state_code VARCHAR,
    pincode VARCHAR,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_gstin (
    gstin VARCHAR PRIMARY KEY,
    gst_state_code VARCHAR NOT NULL,
    pan_segment VARCHAR NOT NULL,
    entity_number VARCHAR NOT NULL,
    checksum_char VARCHAR NOT NULL,
    checksum_valid BOOLEAN NOT NULL,
    legal_name VARCHAR,
    registration_status VARCHAR,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_hsn_sac (
    code_type VARCHAR NOT NULL,
    tariff_code VARCHAR NOT NULL,
    description VARCHAR,
    chapter_or_group VARCHAR,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL,
    PRIMARY KEY (code_type, tariff_code)
);

CREATE TABLE IF NOT EXISTS warehouse.dim_lei (
    lei VARCHAR PRIMARY KEY,
    legal_name VARCHAR,
    entity_status VARCHAR,
    registration_authority_id VARCHAR,
    registered_as VARCHAR,
    city VARCHAR,
    country VARCHAR,
    pincode VARCHAR,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.bridge_lei_identifier (
    lei VARCHAR NOT NULL,
    identifier_type VARCHAR NOT NULL CHECK (identifier_type IN ('PAN', 'GSTIN')),
    identifier_value VARCHAR NOT NULL,
    extraction_method VARCHAR NOT NULL,
    source_field VARCHAR NOT NULL,
    registration_authority_id VARCHAR,
    gstin_checksum_valid BOOLEAN,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL,
    PRIMARY KEY (lei, identifier_type, identifier_value, extraction_method)
);

CREATE TABLE IF NOT EXISTS warehouse.bridge_lei_registry_reference (
    lei VARCHAR NOT NULL,
    authority_id VARCHAR NOT NULL,
    identifier_type VARCHAR NOT NULL,
    identifier_value VARCHAR NOT NULL,
    source_field VARCHAR NOT NULL,
    pan_value VARCHAR,
    gstin_checksum_valid BOOLEAN,
    corroboration_level VARCHAR,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL,
    source_artifact VARCHAR NOT NULL,
    PRIMARY KEY (lei, authority_id, identifier_value, source_field)
);

CREATE TABLE IF NOT EXISTS warehouse.dim_pincode (
    pincode VARCHAR PRIMARY KEY,
    state_name VARCHAR,
    district VARCHAR,
    office_name VARCHAR,
    office_count INTEGER,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.fact_company_status_snapshot (
    snapshot_date VARCHAR NOT NULL,
    cin VARCHAR NOT NULL,
    gst_state_code VARCHAR,
    company_status VARCHAR,
    authorized_capital DOUBLE,
    paidup_capital DOUBLE,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL,
    PRIMARY KEY (snapshot_date, cin)
);

CREATE TABLE IF NOT EXISTS warehouse.fact_gst_registration (
    gstin VARCHAR NOT NULL,
    gst_state_code VARCHAR NOT NULL,
    pan_segment VARCHAR NOT NULL,
    registration_status VARCHAR NOT NULL,
    checksum_valid BOOLEAN NOT NULL,
    snapshot_date VARCHAR NOT NULL,
    source VARCHAR NOT NULL,
    ingested_at VARCHAR NOT NULL,
    source_version VARCHAR NOT NULL,
    PRIMARY KEY (snapshot_date, gstin)
);

-- Source-attributed registry and tax identities, even when MCA master enrichment is pending.
CREATE OR REPLACE VIEW warehouse.v_gleif_mca_tax_reference AS
WITH registry_ids AS (
    SELECT DISTINCT lei, identifier_type AS registry_id_type, identifier_value AS registry_id
    FROM warehouse.bridge_lei_registry_reference
    WHERE authority_id = 'RA000394' AND identifier_type IN ('CIN', 'LLPIN')
), unambiguous AS (
    SELECT * FROM registry_ids QUALIFY count(*) OVER (PARTITION BY lei) = 1
), tax_refs AS (
    SELECT DISTINCT lei, authority_id, identifier_type, identifier_value, pan_value
    FROM warehouse.bridge_lei_registry_reference
    WHERE pan_value IS NOT NULL
      AND (identifier_type IN ('PAN', 'IEC') OR (identifier_type = 'GSTIN' AND gstin_checksum_valid))
)
SELECT m.registry_id_type, m.registry_id, m.lei,
       t.authority_id, t.identifier_type, t.identifier_value, t.pan_value,
       CASE WHEN t.identifier_type='GSTIN' THEN 'reported_not_verified' END AS gstin_status
FROM unambiguous m JOIN tax_refs t USING (lei)
WHERE (m.registry_id_type = 'CIN' AND substr(t.pan_value, 4, 1) = 'C')
   OR (m.registry_id_type = 'LLPIN' AND substr(t.pan_value, 4, 1) = 'F');

-- The independently matched subset also has a record in the loaded MCA master.
CREATE OR REPLACE VIEW warehouse.v_mca_tax_identifier_link AS
SELECT r.registry_id_type, r.registry_id, c.company_name AS mca_name, c.source AS mca_source,
       r.lei, r.authority_id, r.identifier_type, r.identifier_value, r.pan_value,
       CASE WHEN c.source='mca_company_datagovin' THEN 'direct_official' WHEN c.source='mca_company_datagovin_via_companies_directory' THEN 'bulk_copy' ELSE 'unknown' END AS mca_source_type, r.gstin_status
FROM warehouse.v_gleif_mca_tax_reference r
JOIN warehouse.dim_company c ON r.registry_id_type = 'CIN' AND r.registry_id = c.cin AND c.is_current
UNION ALL
SELECT r.registry_id_type, r.registry_id, p.llp_name, p.source,
       r.lei, r.authority_id, r.identifier_type, r.identifier_value, r.pan_value,
       CASE WHEN p.source='mca_company_datagovin' THEN 'direct_official' WHEN p.source='mca_company_datagovin_via_companies_directory' THEN 'bulk_copy' ELSE 'unknown' END, r.gstin_status
FROM warehouse.v_gleif_mca_tax_reference r
JOIN warehouse.dim_llp p ON r.registry_id_type = 'LLPIN' AND r.registry_id = p.llpin;

CREATE OR REPLACE VIEW warehouse.v_mca_gstin_pan_links AS
WITH registry_pan_counts AS (
    SELECT registry_id_type, registry_id, count(DISTINCT pan_value) AS distinct_pans
    FROM warehouse.v_mca_tax_identifier_link
    GROUP BY ALL
), pan_registry_counts AS (
    SELECT pan_value, count(DISTINCT registry_id) AS distinct_registries
    FROM warehouse.v_mca_tax_identifier_link
    GROUP BY pan_value
), corroboration AS (
    SELECT registry_id, lei, pan_value,
           bool_or(identifier_type = 'PAN') AS income_tax_pan_agrees,
           bool_or(identifier_type = 'IEC') AS dgft_iec_agrees
    FROM warehouse.v_mca_tax_identifier_link
    GROUP BY ALL
)
SELECT g.registry_id_type, g.registry_id, g.mca_name, g.mca_source, g.lei,
       g.identifier_value AS gstin, g.pan_value AS pan, g.mca_source_type,
       'reported_not_verified' AS gstin_status,
       c.income_tax_pan_agrees, c.dgft_iec_agrees,
       r.distinct_pans > 1 AS conflicting_pans_for_registry,
       p.distinct_registries > 1 AS pan_shared_across_registries
FROM warehouse.v_mca_tax_identifier_link g
JOIN corroboration c USING (registry_id, lei, pan_value)
JOIN registry_pan_counts r USING (registry_id_type, registry_id)
JOIN pan_registry_counts p USING (pan_value)
WHERE g.identifier_type = 'GSTIN';
