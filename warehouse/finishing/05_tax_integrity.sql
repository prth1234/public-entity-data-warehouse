ALTER TABLE warehouse.dim_llp ADD COLUMN IF NOT EXISTS entity_key VARCHAR;
UPDATE warehouse.dim_llp SET entity_key=sha256('MCA:LLPIN:'||llpin) WHERE entity_key IS NULL;
ALTER TABLE warehouse.dim_gstin ADD COLUMN IF NOT EXISTS gstin_status VARCHAR DEFAULT 'reported_not_verified';
ALTER TABLE warehouse.fact_gst_registration ADD COLUMN IF NOT EXISTS gstin_status VARCHAR DEFAULT 'reported_not_verified';
UPDATE warehouse.dim_gstin SET gstin_status='reported_not_verified' WHERE gstin_status IS NULL;
UPDATE warehouse.fact_gst_registration SET gstin_status='reported_not_verified' WHERE gstin_status IS NULL;

CREATE OR REPLACE VIEW warehouse.v_pan_conflicted_registry AS
SELECT DISTINCT registry_id_type, registry_id, conflicting_pans_for_registry, pan_shared_across_registries
FROM warehouse.v_mca_gstin_pan_links
WHERE conflicting_pans_for_registry OR pan_shared_across_registries;

CREATE OR REPLACE TABLE warehouse.pan_conflict_detail AS
SELECT DISTINCT f.registry_id_type, f.registry_id, e.lei, e.mca_name, e.mca_source_type,
       r.authority_id, r.identifier_type, r.identifier_value, r.source_field, r.source_artifact,
       coalesce(r.pan_value,CASE WHEN r.identifier_type='GSTIN' THEN substr(r.identifier_value,3,10) END) AS pan,
       f.conflicting_pans_for_registry, f.pan_shared_across_registries,
       CASE WHEN f.conflicting_pans_for_registry THEN 'multiple_reported_pans_for_registry'
            ELSE 'reported_pan_shared_across_registries' END AS observed_pattern,
       'undetermined_source_conflict' AS root_cause,
       'Live issuer/registry evidence required to distinguish wrong entity, typo, issuer error, or data error' AS investigation_note
FROM warehouse.v_pan_conflicted_registry f JOIN warehouse.v_mca_exact_links e
 ON f.registry_id_type=e.identifier_type AND f.registry_id=e.identifier_value
JOIN warehouse.bridge_lei_registry_reference r ON r.lei=e.lei
WHERE r.authority_id IN ('RA000754','RA001095','RA000709','RA000394');

-- Keep every GST portal reference, even malformed or invalid-checksum claims.
CREATE OR REPLACE TABLE warehouse.gstin_integrity AS
WITH gst AS (
 SELECT r.*, regexp_full_match(identifier_value,'[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]') AS structure_valid,
        substr(identifier_value,1,2) AS gst_state_code, substr(identifier_value,3,10) AS embedded_pan
 FROM warehouse.bridge_lei_registry_reference r WHERE authority_id='RA000754'
), pan AS (
 SELECT lei, count(DISTINCT identifier_value) AS reported_pans,
        list(DISTINCT identifier_value ORDER BY identifier_value) AS pan_values
 FROM warehouse.bridge_lei_registry_reference WHERE authority_id='RA001095' AND identifier_type='PAN' GROUP BY lei
), types AS (
 SELECT lei, list(DISTINCT identifier_type) AS registry_types FROM warehouse.v_mca_registry_references GROUP BY lei
)
SELECT g.lei, g.identifier_value AS gstin, g.source_field, g.source_artifact, g.source,
       g.structure_valid, coalesce(g.gstin_checksum_valid,false) AS checksum_valid,
       g.gst_state_code, s.gst_state_code IS NOT NULL AS state_code_valid,
       CASE WHEN g.structure_valid THEN g.embedded_pan END AS embedded_pan,
       p.pan_values AS income_tax_pan_values,
       CASE WHEN g.structure_valid AND p.reported_pans>0 THEN list_contains(p.pan_values,g.embedded_pan) END AS income_tax_pan_agrees,
       CASE WHEN g.structure_valid AND len(t.registry_types)=1 THEN
         (list_contains(t.registry_types,'CIN') AND substr(g.embedded_pan,4,1)='C') OR
         (list_contains(t.registry_types,'LLPIN') AND substr(g.embedded_pan,4,1)='F') END AS pan_type_agrees,
       'reported_not_verified' AS gstin_status
FROM gst g LEFT JOIN warehouse.dim_state s USING(gst_state_code) LEFT JOIN pan p USING(lei) LEFT JOIN types t USING(lei);

CREATE OR REPLACE TABLE warehouse.pan_type_integrity AS
SELECT DISTINCT r.lei, m.identifier_type AS registry_type, m.identifier_value AS registry_id,
       r.authority_id, r.identifier_type, r.identifier_value, r.source_field, r.source_artifact,
       CASE WHEN r.identifier_type='GSTIN' THEN substr(r.identifier_value,3,10) ELSE r.identifier_value END AS pan,
       CASE WHEN m.identifier_type='CIN' THEN 'C' ELSE 'F' END AS expected_pan_type,
       substr(CASE WHEN r.identifier_type='GSTIN' THEN substr(r.identifier_value,3,10) ELSE r.identifier_value END,4,1) =
       CASE WHEN m.identifier_type='CIN' THEN 'C' ELSE 'F' END AS type_agrees
FROM warehouse.bridge_lei_registry_reference r JOIN warehouse.v_mca_registry_references m USING(lei)
WHERE r.identifier_type IN ('PAN','IEC','GSTIN');

CREATE OR REPLACE VIEW warehouse.v_entity_pan_gstin AS
SELECT DISTINCT coalesce(c.entity_key,p.entity_key) AS entity_key, g.registry_id_type,g.registry_id,g.lei,
       g.pan,g.gstin,g.income_tax_pan_agrees,g.dgft_iec_agrees,g.mca_source,
       coalesce(c.source_type,p.source_type) AS mca_source_type,
       g.conflicting_pans_for_registry OR g.pan_shared_across_registries AS pan_conflict,
       CASE WHEN g.conflicting_pans_for_registry OR g.pan_shared_across_registries THEN 'low'
            WHEN g.income_tax_pan_agrees THEN 'high' ELSE 'medium' END AS tax_link_quality,
       'reported_not_verified' AS gstin_status
FROM warehouse.v_mca_gstin_pan_links g
LEFT JOIN warehouse.dim_company c ON g.registry_id_type='CIN' AND g.registry_id=c.cin AND c.is_current
LEFT JOIN warehouse.dim_llp p ON g.registry_id_type='LLPIN' AND g.registry_id=p.llpin;
CREATE OR REPLACE TABLE warehouse.bridge_entity_pan_gstin AS SELECT * FROM warehouse.v_entity_pan_gstin;

-- Materialize syntactically valid, source-reported GSTINs separately from invalid raw claims.
INSERT OR IGNORE INTO warehouse.dim_gstin BY NAME
SELECT gstin, min(gst_state_code) AS gst_state_code, min(embedded_pan) AS pan_segment,
       substr(gstin,13,1) AS entity_number, substr(gstin,15,1) AS checksum_char,
       bool_and(checksum_valid) AS checksum_valid, NULL::VARCHAR AS legal_name,
       'UNKNOWN' AS registration_status, 'gleif_lei_official' AS source,
       min(l.ingested_at) AS ingested_at, min(l.source_version) AS source_version,
       'reported_not_verified' AS gstin_status
FROM warehouse.gstin_integrity g JOIN warehouse.dim_lei l USING(lei)
WHERE structure_valid GROUP BY gstin;
ALTER TABLE warehouse.bridge_lei_registry_reference ADD COLUMN IF NOT EXISTS gstin_status VARCHAR;
ALTER TABLE warehouse.bridge_lei_identifier ADD COLUMN IF NOT EXISTS gstin_status VARCHAR;
UPDATE warehouse.bridge_lei_registry_reference SET gstin_status='reported_not_verified'
WHERE authority_id='RA000754' AND gstin_status IS NULL;
UPDATE warehouse.bridge_lei_identifier SET gstin_status='reported_not_verified'
WHERE identifier_type='GSTIN' AND gstin_status IS NULL;
-- Staging retains the same provenance label for GST references and fixture rows.
ALTER TABLE raw_staging.stg_gstin ADD COLUMN IF NOT EXISTS gstin_status VARCHAR DEFAULT 'reported_not_verified';
ALTER TABLE raw_staging.stg_lei_identifier ADD COLUMN IF NOT EXISTS gstin_status VARCHAR;
ALTER TABLE raw_staging.stg_lei_registry_reference ADD COLUMN IF NOT EXISTS gstin_status VARCHAR;
UPDATE raw_staging.stg_lei_identifier SET gstin_status='reported_not_verified' WHERE identifier_type='GSTIN' AND gstin_status IS NULL;
UPDATE raw_staging.stg_lei_registry_reference SET gstin_status='reported_not_verified' WHERE authority_id='RA000754' AND gstin_status IS NULL;
