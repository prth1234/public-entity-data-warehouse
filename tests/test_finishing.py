from pathlib import Path

import duckdb
import pandas as pd

from warehouse.finishing.company_history import TRACKED, apply_company_scd, approve_cin_change


def test_company_scd_all_tracked_columns_and_cin_history():
    with duckdb.connect() as con:
        con.execute(Path('warehouse/ddl.sql').read_text())
        old = 'U27900GJ2025PTC166696'
        new = 'L27900GJ2025PLC166696'
        row = dict.fromkeys(TRACKED)
        row.update(cin=old, company_name='First name', incorporation_year=2025,
                   source='mca_company_datagovin', source_type='direct_official',
                   source_version='test', ingested_at='2026-01-01T00:00:00+00:00')
        frame = pd.DataFrame([row])
        con.register('incoming', frame)
        assert apply_company_scd(con, 'incoming') == 1
        key = con.execute('SELECT entity_key FROM warehouse.dim_company').fetchall()[0][0]
        frame.loc[0, 'company_name'] = 'Changed name'
        con.register('incoming', frame)
        assert apply_company_scd(con, 'incoming', '2026-01-02T00:00:00+00:00') == 1
        assert con.execute('SELECT is_current,valid_to FROM warehouse.dim_company ORDER BY valid_from').fetchall()[0] == (False, '2026-01-02T00:00:00+00:00')
        assert apply_company_scd(con, 'incoming') == 0
        approve_cin_change(con, old, new, 'official test evidence', '2026-01-03T00:00:00+00:00')
        frame.loc[0, 'cin'] = new
        con.register('incoming', frame)
        assert apply_company_scd(con, 'incoming', '2026-01-03T00:00:00+00:00') == 1
        assert apply_company_scd(con, 'incoming') == 0
        assert con.execute('SELECT count(*),count(DISTINCT entity_key),sum(is_current::int) FROM warehouse.dim_company').fetchone() == (3,1,1)
        assert con.execute('SELECT entity_key,cin,valid_to FROM warehouse.cin_history ORDER BY valid_from').fetchall() == [(key, old, '2026-01-03T00:00:00+00:00'), (key, new, None)]
        # Replaying an old snapshot cannot resurrect a retired identifier.
        frame.loc[0, 'cin'] = old
        con.register('incoming', frame)
        assert apply_company_scd(con, 'incoming') == 0


def test_level2_requires_exact_child_and_type():
    from warehouse.finishing.gleif_level2 import parse_response
    import pytest
    child = '2138003214435KV3SI18'
    parent = '335800NLY5HYW9I7YE03'
    payload = {'data': {'type': 'relationship-records', 'id': 'direct-record', 'attributes': {
        'relationship': {'startNode': {'id': child}, 'endNode': {'id': parent, 'type': 'LEI'},
                         'type': 'IS_DIRECTLY_CONSOLIDATED_BY', 'status': 'ACTIVE'}}}}
    assert parse_response(payload, child, 'direct')[:2] == (parent, None)
    with pytest.raises(ValueError):
        parse_response(payload, child, 'ultimate')
    exception = {'data': {'type': 'reporting-exceptions', 'id': 'exception-record', 'attributes': {
        'lei': child, 'category': 'DIRECT_ACCOUNTING_CONSOLIDATION_PARENT', 'reason': 'NATURAL_PERSONS'}}}
    assert parse_response(exception, child, 'direct')[:2] == (None, 'NATURAL_PERSONS')


def test_vendor_lookup_import_separate_from_reported_claim(tmp_path):
    import json
    import pytest
    from src.validate.validators import compute_gstin_checksum
    from warehouse.finishing.import_gst_verification import import_verified_export
    prefix = '24AAACB1234D1Z'
    gstin = prefix + compute_gstin_checksum(prefix)
    export = tmp_path/'responses.jsonl'
    row = {'gstin': gstin, 'provider': 'test-authorized-provider', 'response_id': 'test-record',
           'taxpayer_status': 'ACTIVE', 'queried_at': '2026-12-18T00:00:00Z',
           'source_url': 'https://example.org/lookup', 'authority': 'GSTN via authorized GSP',
           'lookup_mode': 'live_authoritative'}
    with duckdb.connect() as con:
        con.execute('CREATE SCHEMA warehouse; CREATE TABLE warehouse.dim_gstin(gstin VARCHAR, source VARCHAR)')
        con.execute('INSERT INTO warehouse.dim_gstin VALUES (?,?)', [gstin,'gleif_lei_official'])
        export.write_text(json.dumps(row)+'\n')
        import_verified_export(con, export)
        import_verified_export(con, export)
        assert con.execute('SELECT count(*) FROM warehouse.vendor_gstin_lookup').fetchone() == (1,)
        assert con.execute('SELECT gstin_status FROM warehouse.v_vendor_gstin_latest').fetchone() == ('live_authoritative_lookup',)
        row['lookup_mode'] = 'sandbox'
        export.write_text(json.dumps(row)+'\n')
        with pytest.raises(ValueError):
            import_verified_export(con, export)
