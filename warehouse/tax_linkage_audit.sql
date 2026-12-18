-- Reproduce the tax linkage pilot from the repository root in a read-only
-- DuckDB connection. TEMP views use the saved GLEIF pages and active MCA data.
CREATE TEMP VIEW tax_linkage_gleif_references AS
WITH pages AS (
    SELECT json, filename FROM read_json_objects(
        'data/raw/gleif_lei*/**/gleif_in_page_*.json', format = 'unstructured', filename = true
    )
    WHERE json_exists(json, '$.data')
), page_records AS (
    SELECT filename, unnest(json_extract(json, '$.data')::JSON[]) AS record
    FROM pages
), records AS (
    SELECT record
    FROM page_records
    QUALIFY row_number() OVER (
        PARTITION BY record->>'id'
        ORDER BY record->>'$.attributes.registration.lastUpdateDate' DESC NULLS LAST, filename DESC
    ) = 1
), refs AS (
    SELECT record->>'id' AS lei,
           record->>'$.attributes.entity.registeredAt.id' AS authority_id,
           record->>'$.attributes.entity.registeredAs' AS identifier,
           'entity.registeredAs' AS source_field
    FROM records
    UNION ALL
    SELECT record->>'id',
           record->>'$.attributes.registration.validatedAt.id',
           record->>'$.attributes.registration.validatedAs',
           'registration.validatedAs'
    FROM records
    UNION ALL
    SELECT record->>'id', authority->>'$.validatedAt.id', authority->>'validatedAs',
           'registration.otherValidationAuthorities'
    FROM (
        SELECT record,
               unnest(json_extract(record, '$.attributes.registration.otherValidationAuthorities')::JSON[]) AS authority
        FROM records
    )
)
SELECT lei, authority_id, upper(trim(identifier)) AS identifier, source_field
FROM refs
WHERE identifier IS NOT NULL;

CREATE TEMP VIEW tax_linkage_registry_matches AS
WITH registry_ids AS (
    SELECT DISTINCT lei, identifier AS registry_id,
           CASE WHEN length(identifier) = 21 THEN 'CIN' ELSE 'LLPIN' END AS registry_id_type
    FROM tax_linkage_gleif_references
    WHERE authority_id = 'RA000394'
      AND regexp_full_match(identifier, '[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}|[A-Z]{3}-[0-9]{4}')
), gstin AS (
    SELECT DISTINCT identifier
    FROM tax_linkage_gleif_references
    WHERE authority_id = 'RA000754'
      AND regexp_full_match(identifier, '[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]')
), weights AS (
    SELECT identifier,
           (strpos('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ', substr(identifier, pos, 1)) - 1)
           * CASE WHEN pos % 2 = 0 THEN 2 ELSE 1 END AS weight
    FROM gstin CROSS JOIN range(1, 15) AS positions(pos)
), valid_gstin AS (
    SELECT identifier
    FROM weights
    GROUP BY identifier
    HAVING substr(identifier, 15, 1) =
           substr('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                  1 + ((36 - sum(weight // 36 + weight % 36)::BIGINT % 36) % 36), 1)
), labelled AS (
    SELECT r.*,
           CASE
               WHEN r.authority_id = 'RA000754' AND g.identifier IS NOT NULL THEN 'GSTIN'
               WHEN r.authority_id = 'RA001095'
                    AND regexp_full_match(r.identifier, '[A-Z]{5}[0-9]{4}[A-Z]') THEN 'Income Tax PAN'
               WHEN r.authority_id = 'RA000709'
                    AND regexp_full_match(r.identifier, '[A-Z]{5}[0-9]{4}[A-Z]') THEN 'PAN-shaped IEC'
           END AS tax_reference_type
    FROM tax_linkage_gleif_references r
    LEFT JOIN valid_gstin g USING (identifier)
), candidates AS (
    SELECT DISTINCT x.registry_id_type, x.registry_id, r.lei, l.legal_name AS gleif_name,
           coalesce(c.company_name, p.llp_name) AS warehouse_name,
           c.cin IS NOT NULL OR p.llpin IS NOT NULL AS local_registry_match,
           r.tax_reference_type, r.identifier, r.authority_id, r.source_field,
           CASE WHEN r.tax_reference_type = 'GSTIN' THEN substr(r.identifier, 3, 10)
                ELSE r.identifier END AS pan_value
    FROM labelled r
    JOIN (SELECT * FROM registry_ids QUALIFY count(*) OVER (PARTITION BY lei) = 1) x USING (lei)
    JOIN warehouse.dim_lei l USING (lei)
    LEFT JOIN warehouse.dim_company c ON x.registry_id = c.cin AND c.is_current
    LEFT JOIN warehouse.dim_llp p ON x.registry_id = p.llpin
    WHERE r.tax_reference_type IS NOT NULL
)
SELECT *
FROM candidates
WHERE (registry_id_type = 'CIN' AND substr(pan_value, 4, 1) = 'C')
   OR (registry_id_type = 'LLPIN' AND substr(pan_value, 4, 1) = 'F');

-- Distinct entity and identifier counts. IEC evidence stays labelled as IEC.
SELECT registry_id_type, tax_reference_type, local_registry_match,
       count(DISTINCT registry_id) AS registry_ids,
       count(DISTINCT identifier) AS tax_reference_values
FROM tax_linkage_registry_matches
GROUP BY ALL
ORDER BY 1, 2, 3;

-- Company crosswalk and evidence totals. Returns one row per CIN.
SELECT registry_id AS cin, min(warehouse_name) AS company_name,
       list(DISTINCT lei ORDER BY lei) AS leis,
       list(DISTINCT identifier ORDER BY identifier) FILTER (WHERE tax_reference_type = 'GSTIN') AS gstins,
       list(DISTINCT pan_value ORDER BY pan_value) AS pan_values,
       list(DISTINCT tax_reference_type ORDER BY tax_reference_type) AS evidence_types,
       count(DISTINCT pan_value) > 1 AS conflicting_pan_values
FROM tax_linkage_registry_matches
WHERE local_registry_match AND registry_id_type = 'CIN'
GROUP BY registry_id
ORDER BY cin;

-- PANs assigned to multiple CINs need review.
SELECT pan_value, count(DISTINCT registry_id) AS cin_count
FROM tax_linkage_registry_matches
WHERE local_registry_match AND registry_id_type = 'CIN'
GROUP BY pan_value HAVING cin_count > 1;

-- Other registry links exposed by the same GLEIF fields.
WITH companies AS (
    SELECT DISTINCT r.lei, c.cin, c.company_name
    FROM tax_linkage_gleif_references r
    JOIN warehouse.dim_company c ON c.cin = r.identifier AND c.is_current
    WHERE r.authority_id = 'RA000394'
), udyam AS (
    SELECT DISTINCT lei, identifier AS udyam_number
    FROM tax_linkage_gleif_references
    WHERE authority_id = 'RA000900'
      AND regexp_full_match(identifier, 'UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}')
)
SELECT cin, company_name, lei, udyam_number
FROM companies JOIN udyam USING (lei)
ORDER BY cin;
