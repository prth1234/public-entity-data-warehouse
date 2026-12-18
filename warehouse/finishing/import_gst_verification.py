"""Import an authorized live GSTN/GSP exact-lookup export, kept separate from GLEIF claims."""
import argparse
import json
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

import duckdb
from src.validate.validators import validate_gstin_checksum


def ensure_vendor_schema(con):
    con.execute('''CREATE TABLE IF NOT EXISTS warehouse.vendor_gstin_lookup (
      gstin VARCHAR, provider VARCHAR, response_id VARCHAR, taxpayer_status VARCHAR, queried_at TIMESTAMPTZ,
      source_url VARCHAR, authority VARCHAR, evidence_artifact VARCHAR,
      PRIMARY KEY(gstin,provider,response_id))''')
    con.execute('''CREATE OR REPLACE VIEW warehouse.v_vendor_gstin_latest AS
      SELECT *, 'live_authoritative_lookup' AS gstin_status FROM warehouse.vendor_gstin_lookup
      QUALIFY row_number() OVER(PARTITION BY gstin ORDER BY queried_at DESC, provider, response_id)=1''')


def import_verified_export(con, path: Path):
    """Required export fields document issuer identity and the actual lookup event."""
    ensure_vendor_schema(con)
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get('authority')!='GSTN via authorized GSP' or row.get('lookup_mode')!='live_authoritative':
            raise ValueError('Only documented live authoritative lookup exports can be loaded')
        fields = [row[key] for key in ('gstin','provider','response_id','taxpayer_status','queried_at','source_url','authority')]
        if not all(isinstance(value,str) and value.strip() for value in fields) or not validate_gstin_checksum(row['gstin']):
            raise ValueError('Malformed GSTIN or missing live response provenance')
        if urlparse(row['source_url']).scheme!='https' or datetime.fromisoformat(row['queried_at'].replace('Z','+00:00')).tzinfo is None:
            raise ValueError('HTTPS source URL and timezone-aware lookup timestamp required')
        if not con.execute("SELECT 1 FROM warehouse.dim_gstin WHERE gstin=? AND source<>'gstin_validator_fixture'",[row['gstin']]).fetchall():
            raise ValueError('GSTIN is absent from the reported business inventory')
        con.execute('INSERT OR IGNORE INTO warehouse.vendor_gstin_lookup VALUES (?,?,?,?,?,?,?,?)',[*fields,str(path)])



if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export',type=Path)
    parser.add_argument('--db',type=Path,default=Path('warehouse/zintrl.duckdb'))
    args=parser.parse_args()
    with duckdb.connect(str(args.db)) as con:
        con.begin()
        import_verified_export(con,args.export)
        con.commit()
