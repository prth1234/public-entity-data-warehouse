-- Company and branch counts per state. Aggregate independently to avoid a many-to-many explosion.
WITH companies AS (SELECT gst_state_code,count(*) AS companies FROM warehouse.dim_company WHERE is_current GROUP BY 1),
     branches AS (SELECT gst_state_code,count(*) AS branches FROM warehouse.dim_bank_branch GROUP BY 1)
SELECT s.gst_state_code,s.state_name,coalesce(c.companies,0) AS mca_companies,coalesce(b.branches,0) AS bank_branches
FROM warehouse.dim_state s LEFT JOIN companies c USING(gst_state_code) LEFT JOIN branches b USING(gst_state_code)
ORDER BY mca_companies DESC;

-- Company/pincode proximity; district-inferred count is explicitly approximate.
WITH banks AS (SELECT pincode,count(*) FILTER(WHERE pincode_source='original') AS recorded_branches,
 count(*) FILTER(WHERE pincode_source='inferred_from_district') AS approximate_district_inferred_branches,
 count(*) FILTER(WHERE pincode_source='original' AND upi) AS recorded_upi_branches FROM warehouse.dim_bank_branch GROUP BY 1)
SELECT c.cin,c.company_name,c.pincode,coalesce(b.recorded_branches,0) AS recorded_branches,
 coalesce(b.approximate_district_inferred_branches,0) AS approximate_district_inferred_branches,
 coalesce(b.recorded_upi_branches,0) AS recorded_upi_branches
FROM warehouse.dim_company c LEFT JOIN banks b USING(pincode) WHERE c.is_current
ORDER BY recorded_branches DESC,c.cin LIMIT 10;

-- Reported GSTINs grouped by state only; this is source evidence, not taxpayer verification.
SELECT s.state_name,g.gstin_status,count(*) AS reported_gstins,count(*) FILTER(WHERE g.checksum_valid) AS structurally_valid_checksums
FROM warehouse.dim_gstin g LEFT JOIN warehouse.dim_state s USING(gst_state_code)
WHERE g.source='gleif_lei_official' GROUP BY ALL ORDER BY reported_gstins DESC;

-- LEI-to-pincode density; approximate district-derived branch counts remain separate.
SELECT * FROM warehouse.v_lei_bank_pincode ORDER BY recorded_branch_count DESC,lei LIMIT 10;
SELECT * FROM warehouse.v_bank_pincode_provenance ORDER BY branch_count DESC;

-- Final report metrics; full_linkage_metrics.sql contains the complete reproducible report queries.
SELECT * FROM warehouse.v_resolution_funnel ORDER BY identifier_type;
SELECT * FROM warehouse.v_link_quality_distribution ORDER BY identifier_type,mca_source_type,link_quality;
SELECT * FROM warehouse.v_linked_entity_breakdown ORDER BY registry_type,dimension,registry_ids DESC;
SELECT * FROM warehouse.v_cin_candidate_classification ORDER BY score DESC,reported_cin LIMIT 30;
SELECT * FROM warehouse.v_mca_source_disagreements ORDER BY cin;
SELECT * FROM warehouse.v_exact_agreement_rates ORDER BY identifier_type,mca_source_type;
SELECT * FROM warehouse.v_disagreement_patterns LIMIT 20;
SELECT * FROM warehouse.pan_conflict_detail ORDER BY registry_id,authority_id,source_field;
SELECT * FROM warehouse.bridge_entity_pan_gstin ORDER BY registry_id,gstin LIMIT 30;
SELECT * FROM warehouse.v_level2_coverage ORDER BY relationship_type,advertised_type;
