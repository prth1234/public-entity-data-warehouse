"""Compare the two preserved pre-full-run warehouse snapshots, read only."""
from pathlib import Path
import duckdb


def reconcile(base: Path) -> dict:
    con = duckdb.connect()
    for label, filename in [('early', 'zintrl-pre-expansion-2026-12-18.duckdb'),
                            ('later', 'zintrl-before-full-gleif-2026-12-18.duckdb')]:
        path = base / 'data/raw/.warehouse-backups' / filename
        con.execute(f"ATTACH '{str(path).replace(chr(39), chr(39)*2)}' AS {label} (READ_ONLY)")
        con.execute(f"""CREATE TEMP VIEW {label}_ids AS SELECT DISTINCT registered_as cin
            FROM {label}.warehouse.dim_lei WHERE regexp_full_match(registered_as,
            '[A-Z][0-9]{{5}}[A-Z]{{2}}[0-9]{{4}}[A-Z]{{3}}[0-9]{{6}}')""")
        con.execute(f"""CREATE TEMP VIEW {label}_matches AS SELECT DISTINCT l.registered_as cin
            FROM {label}.warehouse.dim_lei l JOIN {label}.warehouse.dim_company d
            ON d.cin=l.registered_as AND d.is_current""")
    result = {}
    for kind in ('ids', 'matches'):
        for label in ('early', 'later'):
            result[f'{label}_{kind}'] = con.execute(f'SELECT count(*) FROM {label}_{kind}').fetchone()[0]
        for a, b in [('later','early'), ('early','later')]:
            result[f'{a}_minus_{b}_{kind}'] = con.execute(
                f'SELECT count(*) FROM (SELECT * FROM {a}_{kind} EXCEPT SELECT * FROM {b}_{kind})').fetchone()[0]
    result['removed_primary_cins'] = [row[0] for row in con.execute('SELECT * FROM early_ids EXCEPT SELECT * FROM later_ids').fetchall()]
    result['removed_exact_matches'] = [row[0] for row in con.execute('SELECT * FROM early_matches EXCEPT SELECT * FROM later_matches').fetchall()]
    result['changed_primary_references'] = con.execute('''SELECT a.lei,a.registered_as,b.registered_as
        FROM early.warehouse.dim_lei a JOIN later.warehouse.dim_lei b USING(lei)
        WHERE a.registered_as IN (SELECT * FROM early_ids EXCEPT SELECT * FROM later_ids)
        AND a.registered_as IS DISTINCT FROM b.registered_as''').fetchall()
    result['later_matched_lei_count'] = con.execute('''SELECT count(DISTINCT l.lei)
        FROM later.warehouse.dim_lei l JOIN later.warehouse.dim_company d
        ON d.cin=l.registered_as AND d.is_current''').fetchone()[0]
    con.close()
    return result


if __name__ == '__main__':
    import json
    print(json.dumps(reconcile(Path.cwd()), indent=2))
