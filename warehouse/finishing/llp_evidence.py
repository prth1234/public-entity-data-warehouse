"""Inventory direct exact MCA responses from immutable landings and new checkpoints."""
import json
from pathlib import Path
import pandas as pd
from warehouse.finishing.mca_lookup import saved_records


def refresh_lookup_evidence(con, base: Path):
    rows = []
    for path in sorted((base/'data/raw/mca_company_exact').glob('*/cin_*.json')):
        if path.name.endswith('.meta.json'):
            continue
        metadata_path = path.with_name(path.name+'.meta.json')
        if not metadata_path.exists():
            continue
        metadata = json.loads(metadata_path.read_text())
        identifier = path.stem.removeprefix('cin_')
        records = json.loads(path.read_text()).get('records',[])
        if records and any(row.get('CIN') != identifier for row in records):
            raise ValueError(f'Inconsistent exact lookup: {path.name}')
        rows.append((identifier,len(records)>0,metadata.get('fetched_at'),str(path.relative_to(base)),'historical_raw'))
    for checkpoint in saved_records(base):
        rows.append((checkpoint['identifier'],bool(checkpoint['records']),checkpoint['fetched_at'],
                     'warehouse/lookup_cache/mca_official.jsonl','finishing_checkpoint'))
    frame = pd.DataFrame(rows,columns=['identifier_value','found','fetched_at','source_artifact','lookup_batch'])
    con.register('mca_lookup_evidence_frame',frame)
    con.execute('''CREATE OR REPLACE TABLE warehouse.mca_official_lookup_evidence AS
      SELECT identifier_value, CASE WHEN regexp_full_match(identifier_value,'[A-Z]{3}-[0-9]{4}') THEN 'LLPIN' ELSE 'CIN' END AS identifier_type,
             found,try_cast(fetched_at AS TIMESTAMPTZ) AS fetched_at,source_artifact,lookup_batch,'direct_official' AS source_type
      FROM mca_lookup_evidence_frame''')
    con.unregister('mca_lookup_evidence_frame')
