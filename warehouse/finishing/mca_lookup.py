"""Checkpoint exact official MCA lookups outside the immutable raw landing."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import httpx

from src.ingest.http_client import PoliteHttpClient
from src.ingest.mca_ingest import DEFAULT_SAMPLE_KEY, MCA_API_URL
from src.ingest.robots_checker import check_robots


def cache_path(base):
    return base / 'warehouse/lookup_cache/mca_official.jsonl'


def saved_records(base):
    path = cache_path(base)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def lookup(base: Path, db: Path, kind: str, limit: int | None, registered_only=False):
    key = os.environ.get('DATA_GOV_IN_API_KEY')
    if registered_only and not key:
        return {'stop_reason': 'DATA_GOV_IN_API_KEY is missing', 'found': 0, 'absent': 0}
    key = key or DEFAULT_SAMPLE_KEY
    with duckdb.connect(str(db), read_only=True) as con:
        rows = con.execute('''SELECT r.identifier_value, bool_or(t.identifier_type='GSTIN') AS gstin_evidence
          FROM warehouse.v_mca_registry_references r LEFT JOIN warehouse.v_mca_exact_links e USING(lei,identifier_type,identifier_value)
          LEFT JOIN warehouse.bridge_lei_registry_reference t ON r.lei=t.lei AND t.identifier_type='GSTIN'
          WHERE r.identifier_type=? AND e.lei IS NULL
          GROUP BY r.identifier_value ORDER BY gstin_evidence DESC NULLS LAST, r.identifier_value''', [kind]).fetchall()
    already = {p.stem.removeprefix('cin_') for p in (base/'data/raw/mca_company_exact').glob('*/cin_*.json') if not p.name.endswith('.meta.json') and p.with_name(p.name+'.meta.json').exists()}
    already.update(r['identifier'] for r in saved_records(base))
    targets = [r[0] for r in rows if r[0] not in already][:limit]
    summary = {'target_count': len(targets), 'found': 0, 'absent': 0, 'stop_reason': ''}
    destination = cache_path(base)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with PoliteHttpClient(timeout_s=15,max_retries=0,min_delay_per_host_s=2.0) as client:
        verdict = check_robots(MCA_API_URL, client=client)
        if not verdict.allowed:
            summary['stop_reason'] = verdict.reason
            return summary
        for identifier in targets:
            try:
                response = client.get(MCA_API_URL, params={'format':'json','limit':2,'filters[CIN]':identifier,'api-key':key})
            except httpx.RequestError as error:
                summary['stop_reason'] = type(error).__name__
                break
            if response.status_code != 200:
                summary['stop_reason'] = f'HTTP {response.status_code}; Retry-After={response.headers.get("retry-after", "not supplied")}'
                break
            try:
                payload = json.loads(response.text)
                records = payload.get('records')
                if (payload.get('status') != 'ok' or not isinstance(records,list) or len(records)>1
                    or int(payload.get('total',-1))!=len(records) or any(row.get('CIN')!=identifier for row in records)):
                    raise ValueError('Unexpected exact identifier response')
            except (ValueError, TypeError, AttributeError):
                summary['stop_reason'] = 'Unexpected exact-identifier response'
                break
            entry = {'identifier':identifier,'records':records,'fetched_at':datetime.now(timezone.utc).isoformat(),
                     'source':'mca_company_datagovin','source_url':MCA_API_URL,'source_version':str(payload.get('updated','official-exact'))}
            with destination.open('a') as file:
                file.write(json.dumps(entry)+'\n')
                file.flush()
                os.fsync(file.fileno())
            summary['found' if records else 'absent'] += 1
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind',choices=['CIN','LLPIN'],default='LLPIN')
    parser.add_argument('--limit',type=int,default=50)
    parser.add_argument('--db',type=Path,default=Path('warehouse/zintrl.duckdb'))
    parser.add_argument('--registered-only',action='store_true')
    args=parser.parse_args()
    print(json.dumps(lookup(Path.cwd(),args.db,args.kind,args.limit,args.registered_only),indent=2))
