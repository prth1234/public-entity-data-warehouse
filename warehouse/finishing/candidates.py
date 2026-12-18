"""Compare unmatched GLEIF CINs with every normalized name in the pinned registry."""
from pathlib import Path
import json
import pandas as pd


def review_candidates(con, base: Path):
    csv_file = base / 'data/raw/.mca-registry-cache/in-companies-official-8f89d4f6365e.csv.gz'
    con.execute('''CREATE OR REPLACE TEMP TABLE missing_cin_names AS
        SELECT DISTINCT r.identifier_value AS reported_cin, r.lei, l.legal_name,
               warehouse.normalized_name(l.legal_name) AS normalized_name
        FROM warehouse.v_mca_registry_references r JOIN warehouse.dim_lei l USING(lei)
        ANTI JOIN warehouse.dim_company c ON c.cin=r.identifier_value AND c.is_current
        WHERE r.identifier_type='CIN' ''')
    con.execute('''CREATE OR REPLACE TABLE warehouse.cin_candidate_review AS
        WITH candidate AS (
            SELECT m.reported_cin, m.lei, m.legal_name, upper(trim(b.reg_number_raw)) AS candidate_cin,
                   b.legal_name_norm AS candidate_name,
                   substr(m.reported_cin,9,4)=substr(upper(trim(b.reg_number_raw)),9,4)
                     AND right(m.reported_cin,6)=right(upper(trim(b.reg_number_raw)),6) AS year_serial_match
            FROM missing_cin_names m JOIN read_csv(?, all_varchar=true, header=true) b
              ON m.normalized_name=warehouse.normalized_name(b.legal_name_norm)
            WHERE length(m.normalized_name)>=3 AND regexp_full_match(upper(trim(b.reg_number_raw)),
               '[A-Z][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')
              AND m.reported_cin<>upper(trim(b.reg_number_raw))
        ) SELECT DISTINCT reported_cin, lei, legal_name, candidate_cin, candidate_name,
            CASE WHEN year_serial_match THEN 'probable_cin_change' ELSE 'name_match_only' END AS classification,
            CASE WHEN year_serial_match THEN 0.9 ELSE 0.5 END AS score,
            CASE WHEN year_serial_match THEN 'normalized name + incorporation year + registration serial; full CIN differs'
                 ELSE 'normalized name only' END AS reason,
            'bulk_copy' AS candidate_source_type
        FROM candidate
        UNION ALL
        SELECT m.reported_cin,m.lei,m.legal_name,NULL,NULL,'no_candidate',0.0,'no normalized name candidate in pinned copy',NULL
        FROM missing_cin_names m ANTI JOIN candidate c USING(reported_cin,lei)''', [str(csv_file)])
    con.execute('''CREATE OR REPLACE VIEW warehouse.v_cin_candidate_classification AS
        SELECT reported_cin, arg_max(classification,score) AS classification, max(score) AS score,
               count(DISTINCT candidate_cin) AS candidate_count
        FROM warehouse.cin_candidate_review GROUP BY reported_cin''')

    prior_paths = sorted(path for path in (base/'data/raw/mca_cin_alias_review').rglob('candidates*.json')
                         if not path.name.endswith('.meta.json'))
    if prior_paths:
        legacy = json.loads(prior_paths[-1].read_text())
        pairs = pd.DataFrame([(r['gleif_cin'],r['candidate_mca_cin']) for r in legacy['records']],
                              columns=['reported_cin','candidate_cin']).drop_duplicates()
        con.register('prior_candidates_frame',pairs)
        con.execute('''CREATE OR REPLACE TABLE warehouse.cin_prior_candidate_audit AS
          SELECT count(*) AS previous_pairs,count(*) FILTER(WHERE EXISTS (
              SELECT 1 FROM warehouse.cin_candidate_review c WHERE c.reported_cin=p.reported_cin AND c.candidate_cin=p.candidate_cin
          )) AS retained_pairs FROM prior_candidates_frame p''')
        con.unregister('prior_candidates_frame')
