"""Read advertised GLEIF Level 2 endpoints and checkpoint outside data/raw."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import duckdb
import httpx

from src.ingest.http_client import PoliteHttpClient
from src.ingest.http_client import DEFAULT_USER_AGENT

API = 'https://api.gleif.org/api/v1/lei-records'


def read_cache(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def append_cache(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as file:
        file.write(json.dumps(row)+'\n')
        file.flush()
        os.fsync(file.fileno())


def now():
    return datetime.now(timezone.utc).isoformat()


def check_partition_gaps(base, client, run_date):
    plan = json.loads((base/f'data/raw/gleif_lei_mca/_full_plan_{run_date}.json').read_text())
    slices = sorted(plan['slices'], key=lambda s:s['start'])
    boundary = plan['start']
    gaps = []
    for item in slices:
        if boundary < item['start']:
            gaps.append((boundary,item['start']))
        elif boundary > item['start']:
            raise ValueError('Partition date ranges overlap beyond shared endpoints')
        boundary = item['end']
    if boundary < plan['end_exclusive']:
        gaps.append((boundary,plan['end_exclusive']))
    path = base/'warehouse/lookup_cache/gleif_partition_gaps.jsonl'
    prior = {(r['start'],r['end']) for r in read_cache(path)}
    for start,end in gaps:
        if (start,end) in prior:
            continue
        response = client.get(API, params={'filter[entity.legalAddress.country]':'IN','filter[entity.registeredAt]':'RA000394',
                                            'filter[registration.initialRegistrationDate]':f'{start}..{end}','page[size]':1})
        if response.status_code != 200:
            return f'Partition gap query HTTP {response.status_code}'
        data = json.loads(response.text)
        append_cache(path,{'start':start,'end':end,'total':data['meta']['pagination']['total'],
                           'publish_date':data.get('meta',{}).get('goldenCopy',{}).get('publishDate'),'fetched_at':now()})
    return ''


def parse_response(data, lei, kind):
    content = data['data']
    attrs = content['attributes']
    if content['type']=='relationship-records':
        relation = attrs['relationship']
        expected = 'IS_DIRECTLY_CONSOLIDATED_BY' if kind=='direct' else 'IS_ULTIMATELY_CONSOLIDATED_BY'
        if relation['startNode']['id']!=lei or relation['type']!=expected or relation['endNode']['type']!='LEI':
            raise ValueError('Relationship identity/type mismatch')
        return relation['endNode']['id'], None, relation['type'], relation['status'], content['id']
    if content['type']=='reporting-exceptions' and attrs['lei']==lei:
        expected = 'DIRECT_ACCOUNTING_CONSOLIDATION_PARENT' if kind=='direct' else 'ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT'
        if attrs['category']!=expected:
            raise ValueError('Exception category mismatch')
        return None, attrs['reason'], attrs['category'], None, content['id']
    raise ValueError('Unexpected Level 2 record')


def load_level2_cache(con, base):
    con.execute('''CREATE TABLE IF NOT EXISTS warehouse.lei_relationship (
      child_lei VARCHAR, parent_lei VARCHAR, relationship_type VARCHAR, exception_reason VARCHAR,
      source_record_type VARCHAR, relationship_status VARCHAR, source_record_id VARCHAR, source_url VARCHAR,
      source VARCHAR, published_at TIMESTAMPTZ, fetched_at TIMESTAMPTZ, PRIMARY KEY(child_lei,relationship_type))''')
    for row in read_cache(base/'warehouse/lookup_cache/gleif_level2.jsonl'):
        con.execute('INSERT OR REPLACE INTO warehouse.lei_relationship VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                    [row[k] for k in ('child_lei','parent_lei','relationship_type','exception_reason','source_record_type',
                     'relationship_status','source_record_id','source_url','source','published_at','fetched_at')])
    con.execute('''CREATE TABLE IF NOT EXISTS warehouse.gleif_partition_gap_check (
        start_date DATE, end_date DATE, api_record_count INTEGER, published_at TIMESTAMPTZ, fetched_at TIMESTAMPTZ,
        PRIMARY KEY(start_date,end_date))''')
    for row in read_cache(base/'warehouse/lookup_cache/gleif_partition_gaps.jsonl'):
        con.execute('INSERT OR REPLACE INTO warehouse.gleif_partition_gap_check VALUES (?,?,?,?,?)',
                    [row[k] for k in ('start','end','total','publish_date','fetched_at')])


def fetch(base, db, relationship_limit, exception_limit, run_date):
    path = base/'warehouse/lookup_cache/gleif_level2.jsonl'
    prior = {(r['child_lei'],r['relationship_type']) for r in read_cache(path)}
    with duckdb.connect(str(db),read_only=True) as con:
        rows = con.execute('''SELECT l.lei, d.direct_parent_links, d.ultimate_parent_links
          FROM warehouse.dim_lei l JOIN warehouse.lei_details d USING(lei)
          WHERE l.registration_authority_id='RA000394' ORDER BY l.lei''').fetchall()
    parents, exceptions = [], []
    for lei,direct,ultimate in rows:
        for kind, value in [('direct',direct),('ultimate',ultimate)]:
            if (lei,kind) in prior:
                continue
            links = json.loads(value)
            if 'relationship-record' in links:
                parents.append((lei,kind,links['relationship-record']))
            elif 'reporting-exception' in links:
                exceptions.append((lei,kind,links['reporting-exception']))
    targets = parents[:relationship_limit] + exceptions[:exception_limit]
    summary = {'planned':len(targets),'relationships':0,'exceptions':0,'stop_reason':''}
    with PoliteHttpClient(max_retries=0,min_delay_per_host_s=1.5,timeout_s=20) as client:
        try:
            robots = client.get('https://api.gleif.org/robots.txt')
        except httpx.RequestError as error:
            summary['stop_reason'] = f'robots.txt failed closed: {type(error).__name__}'
            return summary
        if robots.status_code not in (200, 404):
            summary['stop_reason'] = f'robots.txt HTTP {robots.status_code}; failing closed'
            return summary
        policy = RobotFileParser()
        policy.parse(robots.text.splitlines() if robots.status_code==200 else [])
        if not policy.can_fetch(DEFAULT_USER_AGENT, API):
            summary['stop_reason'] = 'GLEIF search disallowed by robots.txt'
            return summary
        try:
            summary['gap_query_stop_reason'] = check_partition_gaps(base,client,run_date)
            if summary['gap_query_stop_reason']:
                return summary
            for lei,kind,url in targets:
                if urlparse(url).netloc!='api.gleif.org' or urlparse(url).scheme!='https':
                    raise ValueError('Unexpected GLEIF endpoint host')
                if not policy.can_fetch(DEFAULT_USER_AGENT, url):
                    summary['stop_reason'] = 'Advertised relationship endpoint disallowed by robots.txt'
                    break
                # Check the advertised path under the same robots policy without a second network request.
                if not url.startswith(f'{API}/{lei}/{kind}-parent-'):
                    raise ValueError('Unexpected advertised GLEIF endpoint path')
                response = client.get(url)
                if response.status_code!=200:
                    summary['stop_reason']=f'HTTP {response.status_code}; Retry-After={response.headers.get("retry-after", "not supplied")}'
                    break
                data = json.loads(response.text)
                parent,reason,source_type,status,record_id = parse_response(data,lei,kind)
                row = dict(child_lei=lei,parent_lei=parent,relationship_type=kind,exception_reason=reason,
                           source_record_type=source_type,relationship_status=status,source_record_id=record_id,source_url=url,
                           source='gleif_lei_official',published_at=data.get('meta',{}).get('goldenCopy',{}).get('publishDate'),fetched_at=now())
                append_cache(path,row)
                summary['relationships' if parent else 'exceptions']+=1
        except (httpx.RequestError, ValueError, KeyError, TypeError) as error:
            summary['stop_reason']=f'{type(error).__name__}: {error}'
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--relationships',type=int,default=40)
    parser.add_argument('--exceptions',type=int,default=20)
    parser.add_argument('--db',type=Path,default=Path('warehouse/zintrl.duckdb'))
    parser.add_argument('--run-date',default='2026-12-18')
    args=parser.parse_args()
    result=fetch(Path.cwd(),args.db,args.relationships,args.exceptions,args.run_date)
    print(json.dumps(result,indent=2))
