-- Keep independently sourced exact-identifier joins in separate persisted inventories.
CREATE OR REPLACE TABLE warehouse.bridge_lei_mca_direct_exact AS
SELECT * FROM warehouse.v_exact_link_agreement WHERE mca_source_type='direct_official';
CREATE UNIQUE INDEX IF NOT EXISTS direct_exact_link_key ON warehouse.bridge_lei_mca_direct_exact(lei,identifier_type,identifier_value);
CREATE OR REPLACE TABLE warehouse.bridge_lei_mca_bulk_exact AS
SELECT * FROM warehouse.v_exact_link_agreement WHERE mca_source_type='bulk_copy';
CREATE UNIQUE INDEX IF NOT EXISTS bulk_exact_link_key ON warehouse.bridge_lei_mca_bulk_exact(lei,identifier_type,identifier_value);
CREATE UNIQUE INDEX IF NOT EXISTS entity_pan_gstin_key ON warehouse.bridge_entity_pan_gstin(entity_key,registry_id,lei,pan,gstin);
CREATE OR REPLACE VIEW warehouse.v_link_quality_distribution AS
SELECT identifier_type,mca_source_type,link_quality,count(*) AS link_rows,count(DISTINCT identifier_value) AS registry_ids
FROM warehouse.v_exact_link_agreement GROUP BY ALL;
CREATE OR REPLACE VIEW warehouse.v_linked_entity_breakdown AS
WITH companies AS (
 SELECT DISTINCT c.cin,c.state_name,c.incorporation_year,c.ownership_type,c.listing_status,c.source_type
 FROM warehouse.dim_company c JOIN warehouse.v_mca_exact_links e ON c.cin=e.identifier_value AND e.identifier_type='CIN' WHERE c.is_current
), llps AS (
 SELECT DISTINCT l.llpin,l.state_name,l.source_type FROM warehouse.dim_llp l JOIN warehouse.v_mca_exact_links e ON l.llpin=e.identifier_value AND e.identifier_type='LLPIN'
), breakdown AS (
 SELECT 'CIN' AS registry_type, 'state' AS dimension, coalesce(state_name,'UNKNOWN') AS category,source_type,count(*) AS registry_ids FROM companies GROUP BY ALL
 UNION ALL SELECT 'CIN','incorporation_year',coalesce(incorporation_year::VARCHAR,'UNKNOWN'),source_type,count(*) FROM companies GROUP BY ALL
 UNION ALL SELECT 'CIN','ownership',coalesce(ownership_type,'UNKNOWN'),source_type,count(*) FROM companies GROUP BY ALL
 UNION ALL SELECT 'CIN','listing',coalesce(listing_status,'UNKNOWN'),source_type,count(*) FROM companies GROUP BY ALL
 UNION ALL SELECT 'LLPIN','state',coalesce(state_name,'UNKNOWN'),source_type,count(*) FROM llps GROUP BY ALL
)
SELECT *, 'Selection bias: LEI holders skew toward larger and finance-active entities; this is the matched cohort' AS population_caveat FROM breakdown;
CREATE OR REPLACE VIEW warehouse.v_bank_pincode_provenance AS
SELECT coalesce(pincode_source,'unmatched') AS pincode_source,count(*) AS branch_count,
       pincode_source='inferred_from_district' AS district_inferred,
       CASE WHEN pincode_source='inferred_from_district' THEN 'District-derived approximate pincode' ELSE 'Recorded or unavailable pincode' END AS caveat
FROM warehouse.dim_bank_branch GROUP BY ALL;
CREATE OR REPLACE VIEW warehouse.v_lei_bank_pincode AS
WITH branch_counts AS (
 SELECT pincode, count(*) FILTER(WHERE pincode_source='original') AS recorded_branch_count,
        count(*) FILTER(WHERE pincode_source='inferred_from_district') AS inferred_branch_count
 FROM warehouse.dim_bank_branch WHERE pincode IS NOT NULL GROUP BY pincode
)
SELECT l.lei,l.pincode, coalesce(b.recorded_branch_count,0) AS recorded_branch_count,
       coalesce(b.inferred_branch_count,0) AS inferred_branch_count,
       'District-derived counts are approximate' AS pincode_caveat
FROM warehouse.dim_lei l LEFT JOIN branch_counts b USING(pincode);
