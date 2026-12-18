CREATE OR REPLACE MACRO warehouse.mca_source_type(s) AS
CASE WHEN s='mca_company_datagovin' THEN 'direct_official'
     WHEN s='mca_company_datagovin_via_companies_directory' THEN 'bulk_copy'
     ELSE 'unknown' END;
ALTER TABLE warehouse.dim_company ADD COLUMN IF NOT EXISTS source_type VARCHAR;
ALTER TABLE warehouse.dim_llp ADD COLUMN IF NOT EXISTS source_type VARCHAR;
ALTER TABLE warehouse.fact_company_status_snapshot ADD COLUMN IF NOT EXISTS source_type VARCHAR;
UPDATE warehouse.dim_company SET source_type=warehouse.mca_source_type(source) WHERE source_type IS DISTINCT FROM warehouse.mca_source_type(source);
UPDATE warehouse.dim_llp SET source_type=warehouse.mca_source_type(source) WHERE source_type IS DISTINCT FROM warehouse.mca_source_type(source);
UPDATE warehouse.fact_company_status_snapshot SET source_type=warehouse.mca_source_type(source) WHERE source_type IS DISTINCT FROM warehouse.mca_source_type(source);
CREATE TABLE IF NOT EXISTS warehouse.source_metadata (
  source VARCHAR PRIMARY KEY, source_type VARCHAR, upstream VARCHAR, license VARCHAR,
  snapshot_date DATE, artifact_url VARCHAR, artifact_sha256 VARCHAR, scope_note VARCHAR
);
INSERT OR REPLACE INTO warehouse.source_metadata VALUES
('mca_company_datagovin','direct_official','Ministry of Corporate Affairs / data.gov.in','Government Open Data License India',NULL,
 'https://data.gov.in/resource/registrars-companies-roc-wise-company-master-data',NULL,'Public sample API, exact results and original pages; credentials needed for bulk state downloads.'),
('mca_company_datagovin_via_companies_directory','bulk_copy','Companies.Directory compilation of official MCA OGD','CC BY 4.0; upstream GODL India','2026-10-18',
 'https://huggingface.co/datasets/companies-directory/india-companies-official/tree/ccc0be439c3dd2631babe4a25efdd6c86833aebb',
 '8f89d4f6365ee3443fa18135902b08d2bdc27400d042602063363843c2c134d1',
 'Company registry CSV, includes Strike Off status, no LLPINs; no street-address field. Completeness against the official master is undetermined.');
CREATE OR REPLACE VIEW warehouse.v_mca_exact_links AS
SELECT r.*, c.company_name AS mca_name, c.company_status AS mca_status,
       c.pincode AS mca_pincode, c.state_name AS mca_state, c.source AS mca_source, c.source_type AS mca_source_type
FROM warehouse.v_mca_registry_references r JOIN warehouse.dim_company c
  ON r.identifier_type='CIN' AND r.identifier_value=c.cin AND c.is_current
UNION ALL
SELECT r.*, p.llp_name, p.llp_status, p.pincode, p.state_name, p.source, p.source_type
FROM warehouse.v_mca_registry_references r JOIN warehouse.dim_llp p
  ON r.identifier_type='LLPIN' AND r.identifier_value=p.llpin;
