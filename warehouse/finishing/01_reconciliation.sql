-- Distinct source references are separate from LEI counts.
CREATE OR REPLACE VIEW warehouse.v_mca_registry_references AS
SELECT DISTINCT r.lei, r.identifier_type, r.identifier_value
FROM warehouse.bridge_lei_registry_reference r JOIN warehouse.dim_lei l USING (lei)
WHERE l.registration_authority_id = 'RA000394' AND r.authority_id = 'RA000394'
  AND r.identifier_type IN ('CIN', 'LLPIN');

CREATE OR REPLACE VIEW warehouse.v_mca_exact_links AS
SELECT r.*, c.company_name AS mca_name, c.company_status AS mca_status,
       c.pincode AS mca_pincode, c.state_name AS mca_state, c.source AS mca_source
FROM warehouse.v_mca_registry_references r JOIN warehouse.dim_company c
  ON r.identifier_type='CIN' AND r.identifier_value=c.cin AND c.is_current
UNION ALL
SELECT r.*, p.llp_name, p.llp_status, p.pincode, p.state_name, p.source
FROM warehouse.v_mca_registry_references r JOIN warehouse.dim_llp p
  ON r.identifier_type='LLPIN' AND r.identifier_value=p.llpin;

CREATE OR REPLACE TABLE warehouse.registry_gap_reason AS
WITH duplicate_references AS (
  SELECT *, row_number() OVER(PARTITION BY identifier_type, identifier_value ORDER BY lei) AS rn
  FROM warehouse.v_mca_registry_references
), multiple_references AS (
  SELECT *, row_number() OVER(PARTITION BY lei ORDER BY identifier_type, identifier_value) AS rn
  FROM warehouse.v_mca_registry_references
)
SELECT l.lei, l.registered_as AS identifier_value,
  CASE WHEN nullif(trim(l.registered_as),'') IS NULL THEN 'missing_registration_id'
       WHEN regexp_full_match(l.registered_as,'F[0-9]{5}') THEN 'foreign_company_registration_number'
       ELSE 'other_or_malformed_registration_id' END AS reason_code, 1 AS gap_delta
FROM warehouse.dim_lei l WHERE l.registration_authority_id='RA000394'
  AND NOT EXISTS (SELECT 1 FROM warehouse.v_mca_registry_references r WHERE r.lei=l.lei)
UNION ALL
SELECT lei, identifier_value, 'duplicate_identifier_reference', 1 FROM duplicate_references WHERE rn>1
UNION ALL
SELECT lei, identifier_value, 'additional_identifier_on_same_lei', -1 FROM multiple_references WHERE rn>1;

CREATE OR REPLACE VIEW warehouse.v_resolution_funnel AS
WITH per_lei AS (
  SELECT l.lei, coalesce(min(r.identifier_type),'OTHER') AS identifier_type,
         count(e.lei)>0 AS resolved
  FROM warehouse.dim_lei l LEFT JOIN warehouse.v_mca_registry_references r USING(lei)
  LEFT JOIN warehouse.v_mca_exact_links e ON e.lei=r.lei AND e.identifier_type=r.identifier_type
       AND e.identifier_value=r.identifier_value
  WHERE l.registration_authority_id='RA000394' GROUP BY l.lei
), ids AS (
  SELECT r.identifier_type, count(DISTINCT r.identifier_value) AS distinct_ids,
    count(DISTINCT e.identifier_value) AS matched_ids
  FROM warehouse.v_mca_registry_references r LEFT JOIN warehouse.v_mca_exact_links e USING (lei,identifier_type,identifier_value)
  GROUP BY 1
)
SELECT p.identifier_type, count(*) AS lei_records, count(*) FILTER (WHERE resolved) AS resolved_leis,
       count(*) FILTER (WHERE NOT resolved) AS unresolved_leis,
       coalesce(i.distinct_ids,0) AS distinct_ids, coalesce(i.matched_ids,0) AS resolved_ids,
       coalesce(i.distinct_ids-i.matched_ids,0) AS unresolved_ids
FROM per_lei p LEFT JOIN ids i USING(identifier_type) GROUP BY ALL;
