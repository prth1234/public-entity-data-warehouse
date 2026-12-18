CREATE OR REPLACE MACRO warehouse.normalized_name(s) AS regexp_replace(upper(trim(s)), '[^A-Z0-9]', '', 'g');
CREATE OR REPLACE VIEW warehouse.v_exact_link_agreement AS
WITH compared AS (
 SELECT e.*, l.legal_name AS gleif_name, l.entity_status AS gleif_status, l.pincode AS gleif_pincode,
        d.legal_region AS gleif_region, s.state_name AS gleif_state,
        EXISTS (SELECT 1 FROM warehouse.v_mca_gstin_pan_links t WHERE t.registry_id=e.identifier_value AND t.registry_id_type=e.identifier_type
                AND (t.conflicting_pans_for_registry OR t.pan_shared_across_registries)) AS pan_conflict,
        CASE WHEN nullif(trim(e.mca_name),'') IS NOT NULL AND nullif(trim(l.legal_name),'') IS NOT NULL THEN e.mca_name=l.legal_name END AS name_exact,
        CASE WHEN nullif(warehouse.normalized_name(e.mca_name),'') IS NOT NULL AND nullif(warehouse.normalized_name(l.legal_name),'') IS NOT NULL THEN warehouse.normalized_name(e.mca_name)=warehouse.normalized_name(l.legal_name) END AS name_normalized,
        CASE WHEN nullif(trim(e.mca_status),'') IS NOT NULL AND nullif(trim(l.entity_status),'') IS NOT NULL THEN warehouse.normalized_name(e.mca_status)=warehouse.normalized_name(l.entity_status) END AS status_agrees,
        CASE WHEN e.mca_pincode IS NOT NULL AND l.pincode IS NOT NULL THEN e.mca_pincode=l.pincode END AS pincode_agrees,
        CASE WHEN e.mca_state IS NOT NULL AND s.state_name IS NOT NULL THEN e.mca_state=s.state_name END AS state_agrees
 FROM warehouse.v_mca_exact_links e JOIN warehouse.dim_lei l USING (lei)
 LEFT JOIN warehouse.lei_details d USING (lei)
 LEFT JOIN warehouse.dim_state s ON substr(d.legal_region,4)=s.iso_state_code
)
SELECT *, CASE WHEN pan_conflict OR name_normalized=false OR state_agrees=false OR pincode_agrees=false OR status_agrees=false THEN 'low'
               WHEN name_normalized=true AND state_agrees=true AND status_agrees=true AND pincode_agrees=true THEN 'high'
               ELSE 'medium' END AS link_quality
FROM compared;
CREATE OR REPLACE VIEW warehouse.v_exact_agreement_rates AS
SELECT identifier_type, mca_source_type, count(*) AS link_rows,
       count(name_exact) AS name_exact_comparable, count(*) FILTER(WHERE name_exact) AS name_exact_agrees,
       count(name_normalized) AS name_normalized_comparable, count(*) FILTER(WHERE name_normalized) AS name_normalized_agrees,
       count(status_agrees) AS status_comparable, count(*) FILTER(WHERE status_agrees) AS status_agrees,
       count(pincode_agrees) AS pincode_comparable, count(*) FILTER(WHERE pincode_agrees) AS pincode_agrees,
       count(state_agrees) AS state_comparable, count(*) FILTER(WHERE state_agrees) AS state_agrees
FROM warehouse.v_exact_link_agreement GROUP BY ALL;
CREATE OR REPLACE VIEW warehouse.v_disagreement_patterns AS
SELECT identifier_type, name_normalized, status_agrees, pincode_agrees, state_agrees, pan_conflict, count(*) AS link_rows
FROM warehouse.v_exact_link_agreement WHERE link_quality='low' GROUP BY ALL ORDER BY link_rows DESC;
