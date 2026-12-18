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
