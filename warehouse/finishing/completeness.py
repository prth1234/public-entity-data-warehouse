"""Recheck the immutable full-run pages and retain reconciliation evidence."""
import json
from pathlib import Path
from src.ingest.gleif_full_mca import verify_full_mca_landing


def verify_landing(con, base: Path, run_date='2026-12-18'):
    con.execute('''CREATE TABLE IF NOT EXISTS warehouse.gleif_landing_audit (
       run_date DATE PRIMARY KEY, reported_total INTEGER, planned_rows INTEGER, landed_rows INTEGER,
       unique_leis INTEGER, duplicate_leis INTEGER, midnight_boundary_duplicates INTEGER,
       partitions INTEGER, pages INTEGER, error_count INTEGER, errors JSON)''')
    root = base/'data/raw/gleif_lei_mca'
    plan_file = root/f'_full_plan_{run_date}.json'
    if not plan_file.exists():
        return
    plan = json.loads(plan_file.read_text())
    audit = verify_full_mca_landing(base,run_date)
    pages = sum(1 for item in plan['slices'] for path in (root/f"{run_date}_{item['start']}_{item['end']}").glob('gleif_in_page_*.json')
                if not path.name.endswith('.meta.json'))
    con.execute('INSERT OR REPLACE INTO warehouse.gleif_landing_audit VALUES (?,?,?,?,?,?,?,?,?,?,?)',
        [run_date,audit['initial_reported_total'],audit['planned_count'],audit['landed_rows'],audit['unique_leis'],
         audit['duplicate_leis'],audit['midnight_boundary_duplicates'],len(plan['slices']),pages,len(audit['errors']),json.dumps(audit['errors'])])
    if audit['errors']:
        raise ValueError(f"GLEIF landing integrity failed: {audit['errors']}")
