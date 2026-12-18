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
