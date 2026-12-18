CREATE OR REPLACE VIEW warehouse.v_lei_check_digit AS
SELECT lei, registration_authority_id,
       CASE WHEN regexp_full_match(lei,'[A-Z0-9]{18}[0-9]{2}') THEN
         try_cast(array_to_string(list_transform(range(1,21), lambda i:
             CASE WHEN ascii(substr(lei,i,1)) BETWEEN 65 AND 90
             THEN (ascii(substr(lei,i,1))-55)::VARCHAR ELSE substr(lei,i,1) END), '') AS HUGEINT) % 97=1
       ELSE false END AS checksum_valid
FROM warehouse.dim_lei;
CREATE UNIQUE INDEX IF NOT EXISTS lei_details_lei_idx ON warehouse.lei_details(lei);
CREATE OR REPLACE VIEW warehouse.v_level2_coverage AS
WITH advertised AS (
    SELECT l.lei, 'direct' AS relationship_type, d.direct_parent_links AS links
    FROM warehouse.dim_lei l JOIN warehouse.lei_details d USING(lei) WHERE l.registration_authority_id='RA000394'
    UNION ALL
    SELECT l.lei, 'ultimate', d.ultimate_parent_links
    FROM warehouse.dim_lei l JOIN warehouse.lei_details d USING(lei) WHERE l.registration_authority_id='RA000394'
)
SELECT a.relationship_type,
       CASE WHEN json_extract_string(a.links,'$."relationship-record"') IS NOT NULL THEN 'relationship_advertised'
            WHEN json_extract_string(a.links,'$."reporting-exception"') IS NOT NULL THEN 'exception_advertised'
            ELSE 'no_endpoint_advertised' END AS advertised_type,
       count(*) AS children, count(r.child_lei) AS retrieved,
       count(r.parent_lei) AS parent_records, count(r.exception_reason) AS exception_records
FROM advertised a LEFT JOIN warehouse.lei_relationship r ON a.lei=r.child_lei AND a.relationship_type=r.relationship_type
GROUP BY ALL;
