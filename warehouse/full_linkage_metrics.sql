-- Read-only counts for the current expanded warehouse.
SELECT registration_authority_id, count(*) AS lei_records
FROM warehouse.dim_lei
GROUP BY 1
ORDER BY lei_records DESC;

WITH refs AS (
    SELECT DISTINCT lei, identifier_type, identifier_value
    FROM warehouse.bridge_lei_registry_reference
    WHERE authority_id = 'RA000394' AND identifier_type IN ('CIN', 'LLPIN')
), matched AS (
    SELECT r.*, c.cin IS NOT NULL OR p.llpin IS NOT NULL AS mca_match
    FROM refs r
    LEFT JOIN warehouse.dim_company c ON r.identifier_type = 'CIN'
        AND c.cin = r.identifier_value AND c.is_current
    LEFT JOIN warehouse.dim_llp p ON r.identifier_type = 'LLPIN'
        AND p.llpin = r.identifier_value
)
SELECT identifier_type, count(DISTINCT lei) AS lei_records,
       count(DISTINCT identifier_value) AS distinct_registry_ids,
       count(DISTINCT identifier_value) FILTER (WHERE mca_match) AS exact_mca_ids,
       count(DISTINCT lei) FILTER (WHERE mca_match) AS exact_linked_leis
FROM matched
GROUP BY identifier_type
ORDER BY 1;

-- GLEIF-source chains and the subset independently present in the loaded MCA master.
WITH evidence AS (
    SELECT 'GLEIF source reference' AS evidence, registry_id_type, registry_id,
           lei, identifier_type, identifier_value, pan_value
    FROM warehouse.v_gleif_mca_tax_reference
    UNION ALL
    SELECT 'Independent MCA match', registry_id_type, registry_id,
           lei, identifier_type, identifier_value, pan_value
    FROM warehouse.v_mca_tax_identifier_link
)
SELECT evidence, registry_id_type,
       count(DISTINCT registry_id) AS entities_with_pan_evidence,
       count(DISTINCT registry_id) FILTER (WHERE identifier_type = 'GSTIN') AS entities_with_gstin,
       count(DISTINCT identifier_value) FILTER (WHERE identifier_type = 'GSTIN') AS gstins,
       count(DISTINCT pan_value) AS pans,
       count(DISTINCT registry_id) FILTER (WHERE identifier_type = 'PAN') AS entities_with_income_tax_pan,
       count(DISTINCT registry_id) FILTER (WHERE identifier_type = 'IEC') AS entities_with_iec_pan
FROM evidence
GROUP BY ALL
ORDER BY 1, 2;

-- GSTIN/embedded PAN chains with direct PAN corroboration and conflict annotations.
SELECT registry_id_type,
       count(DISTINCT registry_id) AS independently_matched_entities,
       count(DISTINCT gstin) AS gstins,
       count(DISTINCT registry_id) FILTER (WHERE income_tax_pan_agrees) AS direct_pan_corroboration,
       count(DISTINCT registry_id) FILTER (WHERE dgft_iec_agrees) AS iec_corroboration,
       count(DISTINCT registry_id) FILTER (
           WHERE NOT conflicting_pans_for_registry AND NOT pan_shared_across_registries
       ) AS entities_without_pan_conflicts,
       count(DISTINCT registry_id) FILTER (
           WHERE conflicting_pans_for_registry OR pan_shared_across_registries
       ) AS entities_with_pan_conflicts
FROM warehouse.v_mca_gstin_pan_links
GROUP BY registry_id_type
ORDER BY 1;

-- report: Resolution funnel
SELECT identifier_type, lei_records, resolved_leis, unresolved_leis,
       distinct_ids, resolved_ids, unresolved_ids,
       round(100.0 * resolved_ids/nullif(distinct_ids,0),2) AS pct_distinct_resolved
FROM warehouse.v_resolution_funnel ORDER BY identifier_type;

-- report: Signed gap reasons
SELECT reason_code, count(*) AS contributing_rows, sum(gap_delta) AS gap_delta
FROM warehouse.registry_gap_reason GROUP BY 1 ORDER BY 1;

-- report: Source file inventory
SELECT * FROM warehouse.mca_bulk_inventory;

-- report: Official versus bulk agreement
SELECT count(*) AS overlapping_rows, count(DISTINCT cin) AS overlapping_cins,
       count(name_agrees) AS name_comparable, count(*) FILTER(WHERE name_agrees) AS name_agrees,
       count(*) FILTER(WHERE official_name=bulk_name) AS literal_name_agrees,
       count(status_agrees) AS status_comparable, count(*) FILTER(WHERE status_agrees) AS status_agrees,
       count(address_agrees) AS address_comparable, count(*) FILTER(WHERE address_agrees) AS address_agrees,
       count(pincode_agrees) AS pincode_comparable, count(*) FILTER(WHERE pincode_agrees) AS pincode_agrees,
       count(*) FILTER(WHERE name_agrees=false OR status_agrees=false OR address_agrees=false OR pincode_agrees=false) AS disagreement_rows
FROM warehouse.mca_source_comparison;

-- report: Source metadata
SELECT source,source_type,license,snapshot_date,artifact_sha256 FROM warehouse.source_metadata ORDER BY source;

-- report: Link inventory
SELECT 'MCA ↔ LEI official' AS link, 'LEI + registry ID' AS key, 'Exact reference join' AS method, count(*) AS count,
       'Exact; field quality varies' AS confidence,'direct_official MCA + GLEIF' AS source FROM warehouse.bridge_lei_mca_direct_exact
UNION ALL SELECT 'MCA ↔ LEI bulk', 'LEI + registry ID', 'Exact reference join', count(*), 'Exact; third-party registry copy', 'Companies.Directory + GLEIF' FROM warehouse.bridge_lei_mca_bulk_exact
UNION ALL SELECT 'LEI ↔ GSTIN','LEI + GSTIN','Authority reference',count(DISTINCT (lei,gstin)),'Reported; checksum audited','GLEIF GST authority' FROM warehouse.gstin_integrity
UNION ALL SELECT 'LEI ↔ PAN','LEI + PAN','Authority reference',count(DISTINCT (lei,identifier_value)),'Reported','GLEIF Income Tax authority' FROM warehouse.bridge_lei_registry_reference WHERE identifier_type='PAN' AND authority_id='RA001095'
UNION ALL SELECT 'LEI ↔ IEC','LEI + IEC','Authority reference',count(DISTINCT (lei,identifier_value)),'Reported PAN-shaped IEC','GLEIF DGFT authority' FROM warehouse.bridge_lei_registry_reference WHERE identifier_type='IEC' AND authority_id='RA000709'
UNION ALL SELECT 'Entity ↔ PAN ↔ GSTIN (official MCA)','Entity + LEI + PAN + GSTIN','Exact reference + PAN extraction',count(*),'Tax quality varies; reported','direct_official MCA + GLEIF' FROM warehouse.bridge_entity_pan_gstin WHERE mca_source_type='direct_official'
UNION ALL SELECT 'Entity ↔ PAN ↔ GSTIN (bulk MCA)','Entity + LEI + PAN + GSTIN','Exact reference + PAN extraction',count(*),'Tax quality varies; reported','bulk_copy MCA + GLEIF' FROM warehouse.bridge_entity_pan_gstin WHERE mca_source_type='bulk_copy'
UNION ALL SELECT 'Alternate CIN (review)','Reported + candidate CIN','Normalized name + optional year/serial',count(DISTINCT (reported_cin,candidate_cin)),'Inferred candidate','Pinned bulk copy' FROM warehouse.cin_candidate_review WHERE candidate_cin IS NOT NULL
UNION ALL SELECT 'LEI → parent LEI','Child LEI + type','Live Level 2 API',count(*),'Source-reported consolidation','GLEIF direct/ultimate' FROM warehouse.lei_relationship WHERE parent_lei IS NOT NULL
UNION ALL SELECT 'LEI → reporting exception','Child LEI + type','Live Level 2 API',count(*),'Source-reported exception','GLEIF direct/ultimate' FROM warehouse.lei_relationship WHERE exception_reason IS NOT NULL
UNION ALL SELECT 'Bank branch ↔ postal code','IFSC + pincode','Recorded postal code',count(*),'Recorded','IFSC mirror' FROM warehouse.dim_bank_branch WHERE pincode_source='original'
UNION ALL SELECT 'Bank branch ↔ inferred postal code','IFSC + pincode','District inference',count(*),'Approximate; inferred','IFSC + India Post' FROM warehouse.dim_bank_branch WHERE pincode_source='inferred_from_district'
UNION ALL SELECT 'Authorized GSTIN vendor lookup','GSTIN + provider + response','Exact live-authoritative lookup export',count(*),'Requires authorized evidence','GSTN via authorized GSP' FROM warehouse.vendor_gstin_lookup;

-- report: Exact agreement counts and rates
SELECT identifier_type,mca_source_type,link_rows,
       name_exact_agrees,name_exact_comparable,round(100.0*name_exact_agrees/nullif(name_exact_comparable,0),2) AS exact_name_pct,
       name_normalized_agrees,name_normalized_comparable,round(100.0*name_normalized_agrees/nullif(name_normalized_comparable,0),2) AS normalized_name_pct,
       status_agrees,status_comparable,round(100.0*status_agrees/nullif(status_comparable,0),2) AS status_pct,
       pincode_agrees,pincode_comparable,round(100.0*pincode_agrees/nullif(pincode_comparable,0),2) AS pincode_pct,
       state_agrees,state_comparable,round(100.0*state_agrees/nullif(state_comparable,0),2) AS state_pct
FROM warehouse.v_exact_agreement_rates ORDER BY identifier_type,mca_source_type;

-- report: Overall exact agreement by registry type
SELECT identifier_type,sum(link_rows) AS link_rows,
       sum(name_exact_agrees) AS exact_name_agrees,sum(name_exact_comparable) AS exact_name_compared,round(100.0*sum(name_exact_agrees)/nullif(sum(name_exact_comparable),0),2) AS exact_name_pct,
       sum(name_normalized_agrees) AS normalized_name_agrees,sum(name_normalized_comparable) AS normalized_name_compared,round(100.0*sum(name_normalized_agrees)/nullif(sum(name_normalized_comparable),0),2) AS normalized_name_pct,
       sum(status_agrees) AS status_agrees,sum(status_comparable) AS status_compared,round(100.0*sum(status_agrees)/nullif(sum(status_comparable),0),2) AS status_pct,
       sum(pincode_agrees) AS pincode_agrees,sum(pincode_comparable) AS pincode_compared,round(100.0*sum(pincode_agrees)/nullif(sum(pincode_comparable),0),2) AS pincode_pct,
       sum(state_agrees) AS state_agrees,sum(state_comparable) AS state_compared,round(100.0*sum(state_agrees)/nullif(sum(state_comparable),0),2) AS state_pct
FROM warehouse.v_exact_agreement_rates GROUP BY 1 ORDER BY 1;

-- report: Exact quality distribution
SELECT * FROM warehouse.v_link_quality_distribution ORDER BY identifier_type,mca_source_type,link_quality;

-- report: Largest disagreement patterns
SELECT * FROM warehouse.v_disagreement_patterns ORDER BY link_rows DESC, identifier_type, name_normalized, status_agrees, pincode_agrees, state_agrees, pan_conflict LIMIT 20;

-- report: Low quality manual review sample
WITH ranked AS (
 SELECT *,row_number() OVER(PARTITION BY identifier_type ORDER BY identifier_value,lei) AS review_rank
 FROM warehouse.v_exact_link_agreement WHERE link_quality='low'
)
SELECT identifier_type,identifier_value,lei,mca_name,gleif_name,mca_source_type,
       name_normalized,status_agrees,state_agrees,pincode_agrees,pan_conflict
FROM ranked WHERE (identifier_type='CIN' AND review_rank<=25) OR (identifier_type='LLPIN' AND review_rank<=5)
ORDER BY identifier_type,identifier_value,lei;

-- report: GLEIF landing and checksum evidence
SELECT * EXCLUDE(errors) FROM warehouse.gleif_landing_audit ORDER BY run_date;

-- report: LEI check digits
SELECT count(*) AS records,count(DISTINCT lei) AS unique_leis,count(*) FILTER(WHERE checksum_valid) AS valid_check_digits,
       count(*) FILTER(WHERE NOT checksum_valid OR checksum_valid IS NULL) AS failed_check_digits
FROM warehouse.v_lei_check_digit WHERE registration_authority_id='RA000394';

-- report: Partition gap check
SELECT start_date,end_date,api_record_count,published_at::VARCHAR AS published_at FROM warehouse.gleif_partition_gap_check ORDER BY start_date;

-- report: GLEIF typed details
SELECT count(*) AS detail_rows,count(DISTINCT d.lei) AS unique_leis,
       count(initial_registration_date) AS initial_dates,count(last_update_date) AS update_dates,
       count(next_renewal_date) AS renewal_dates,count(creation_date) AS creation_dates,
       count(*) FILTER(WHERE nullif(legal_street,'') IS NOT NULL) AS legal_street_rows,
       count(legal_region) AS legal_region_rows
FROM warehouse.lei_details d JOIN warehouse.dim_lei l USING(lei) WHERE l.registration_authority_id='RA000394';

-- report: Level 2 coverage
SELECT * FROM warehouse.v_level2_coverage ORDER BY relationship_type,advertised_type;

-- report: CIN candidates
SELECT classification,count(*) AS distinct_unresolved_cins,sum(candidate_count) AS candidate_pairs
FROM warehouse.v_cin_candidate_classification GROUP BY 1 ORDER BY 1;

-- report: CIN history and collision risk
SELECT count(*) AS history_rows,count(DISTINCT entity_key) AS entities,count(*) FILTER(WHERE valid_to IS NOT NULL) AS retired_cins,
       (SELECT count(*) FROM warehouse.dim_company WHERE is_current) AS current_company_versions,
       (SELECT count(*) FROM warehouse.dim_company WHERE NOT is_current) AS closed_company_versions,
       (SELECT count(*) FROM (SELECT incorporation_year,registration_number FROM warehouse.dim_company WHERE is_current GROUP BY 1,2 HAVING count(*)>1)) AS year_serial_collision_groups,
       (SELECT count(*) FROM (SELECT pan_value FROM warehouse.v_mca_tax_identifier_link GROUP BY 1 HAVING count(DISTINCT registry_id)>1)) AS pan_collision_groups
FROM warehouse.cin_history;

-- report: GSTIN integrity
SELECT count(*) AS reference_rows,count(DISTINCT gstin) AS distinct_claims,
       count(*) FILTER(WHERE structure_valid) AS valid_structure_rows,
       count(*) FILTER(WHERE checksum_valid) AS valid_checksum_rows,
       count(*) FILTER(WHERE state_code_valid) AS valid_state_rows,
       count(income_tax_pan_agrees) AS income_tax_pan_comparable,count(*) FILTER(WHERE income_tax_pan_agrees) AS income_tax_pan_agrees,
       count(pan_type_agrees) AS pan_type_comparable,count(*) FILTER(WHERE pan_type_agrees) AS pan_type_agrees
FROM warehouse.gstin_integrity;

-- report: PAN type integrity
SELECT registry_type,identifier_type,count(*) AS reference_rows,count(*) FILTER(WHERE NOT type_agrees) AS type_mismatch_rows
FROM warehouse.pan_type_integrity GROUP BY ALL ORDER BY 1,2;

-- report: Four-identifier crosswalk
SELECT registry_id_type,count(DISTINCT registry_id) AS all_four_ids,
       count(DISTINCT registry_id) FILTER(WHERE NOT pan_conflict) AS no_observed_pan_conflict,
       count(DISTINCT registry_id) FILTER(WHERE income_tax_pan_agrees) AS explicit_pan_agreement,
       count(DISTINCT pan) AS pans,count(DISTINCT gstin) AS gstins,count(*) AS link_rows
FROM warehouse.bridge_entity_pan_gstin GROUP BY 1 ORDER BY 1;

-- report: PAN conflicts by entity
SELECT registry_id, any_value(mca_name) AS mca_name,any_value(observed_pattern) AS observed_pattern,
       string_agg(DISTINCT identifier_type||':'||identifier_value||' ('||authority_id||')', '; ' ORDER BY identifier_type||':'||identifier_value||' ('||authority_id||')') AS identifiers_and_authorities,
       any_value(root_cause) AS root_cause
FROM warehouse.pan_conflict_detail GROUP BY registry_id ORDER BY registry_id;

-- report: Multiple GSTINs per PAN
SELECT count(*) AS pans_with_multiple_gstins,max(gstins) AS max_gstins_per_pan
FROM (SELECT pan,count(DISTINCT gstin) AS gstins FROM warehouse.bridge_entity_pan_gstin GROUP BY 1 HAVING count(DISTINCT gstin)>1);

-- report: GSTIN master provenance
SELECT source,gstin_status,count(*) AS master_rows,count(*) FILTER(WHERE checksum_valid) AS checksum_valid_rows
FROM warehouse.dim_gstin GROUP BY ALL ORDER BY 1,2;

-- report: LLP official exact lookup evidence
SELECT identifier_type,lookup_batch,found,count(DISTINCT identifier_value) AS unique_ids
FROM warehouse.mca_official_lookup_evidence GROUP BY ALL ORDER BY 1,2,3;

-- report: LLP matched official provenance
SELECT CASE WHEN EXISTS(SELECT 1 FROM warehouse.mca_official_lookup_evidence x WHERE x.identifier_value=e.identifier_value AND x.lookup_batch='finishing_checkpoint' AND x.found) THEN 'finishing_checkpoint'
            WHEN EXISTS(SELECT 1 FROM warehouse.mca_official_lookup_evidence x WHERE x.identifier_value=e.identifier_value AND x.lookup_batch='historical_raw' AND x.found) THEN 'historical_exact_lookup'
            ELSE 'original_official_master' END AS match_route,count(DISTINCT e.identifier_value) AS matched_llpins
FROM warehouse.v_mca_exact_links e WHERE identifier_type='LLPIN' GROUP BY 1 ORDER BY 1;

-- report: Linked entity breakdown (top categories)
WITH categories AS (SELECT registry_type,dimension,category,sum(registry_ids) AS registry_ids
FROM warehouse.v_linked_entity_breakdown GROUP BY ALL)
SELECT * FROM categories
QUALIFY row_number() OVER(PARTITION BY registry_type,dimension ORDER BY registry_ids DESC,category)<=5
ORDER BY registry_type,dimension,registry_ids DESC;

-- report: Bank pincode provenance
SELECT * FROM warehouse.v_bank_pincode_provenance ORDER BY branch_count DESC;

-- report: Prior CIN candidate reconciliation
SELECT * FROM warehouse.cin_prior_candidate_audit;

-- report: New official LLP tax-chain exclusion
SELECT e.identifier_value,e.lei,g.structure_valid,g.checksum_valid,g.pan_type_agrees
FROM warehouse.v_mca_exact_links e JOIN warehouse.mca_official_lookup_evidence x ON e.identifier_value=x.identifier_value AND x.lookup_batch='finishing_checkpoint'
LEFT JOIN warehouse.gstin_integrity g ON g.lei=e.lei
WHERE e.identifier_type='LLPIN' AND e.identifier_value NOT IN (SELECT registry_id FROM warehouse.bridge_entity_pan_gstin)
ORDER BY e.identifier_value,g.gstin;

-- report: Authorized vendor lookup inventory
SELECT count(*) AS authoritative_vendor_lookup_rows FROM warehouse.vendor_gstin_lookup;
