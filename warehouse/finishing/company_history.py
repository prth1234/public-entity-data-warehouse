"""Persistent company identities and set-based Type 2 dimension updates."""
from datetime import datetime, timezone

TRACKED = (
    'cin', 'company_name', 'company_status', 'listing_status', 'industry_code', 'cin_state_code',
    'incorporation_year', 'ownership_type', 'registration_number', 'roc_code', 'company_category',
    'company_class', 'industrial_classification', 'authorized_capital', 'paidup_capital',
    'registration_date', 'registered_address', 'state_name', 'gst_state_code', 'pincode', 'source', 'source_type',
)
OPEN_END = '9999-12-31T23:59:59+00:00'


def hash_expression(alias=''):
    return 'sha256(to_json(struct_pack(' + ','.join(f'{column}:={alias}{column}' for column in TRACKED) + ')))'


def ensure_history(con):
    con.execute('ALTER TABLE warehouse.dim_company ADD COLUMN IF NOT EXISTS entity_key VARCHAR')
    con.execute('ALTER TABLE warehouse.dim_company ADD COLUMN IF NOT EXISTS source_type VARCHAR')
    con.execute("UPDATE warehouse.dim_company SET source_type=CASE WHEN source='mca_company_datagovin' THEN 'direct_official' ELSE 'bulk_copy' END WHERE source_type IS NULL")
    con.execute('''CREATE TABLE IF NOT EXISTS warehouse.cin_history (
        entity_key VARCHAR NOT NULL, cin VARCHAR PRIMARY KEY, valid_from VARCHAR NOT NULL,
        valid_to VARCHAR, evidence_source VARCHAR NOT NULL, confidence VARCHAR NOT NULL, source_type VARCHAR)''')
    con.execute("ALTER TABLE warehouse.cin_history ADD COLUMN IF NOT EXISTS source_type VARCHAR")
    # Migrate old hashes only once, without manufacturing changed business versions.
    con.execute(f"UPDATE warehouse.dim_company SET entity_key=sha256('MCA:CIN:'||cin), record_hash={hash_expression()} WHERE entity_key IS NULL")
    con.execute('''INSERT OR IGNORE INTO warehouse.cin_history
        SELECT entity_key, cin, min(valid_from), NULL, min_by(source,valid_from), 'exact_identifier', min_by(source_type,valid_from)
        FROM warehouse.dim_company GROUP BY entity_key, cin''')
    con.execute('''UPDATE warehouse.cin_history h SET source_type=c.source_type, evidence_source=c.source
        FROM (SELECT cin,min_by(source_type,valid_from) AS source_type,min_by(source,valid_from) AS source FROM warehouse.dim_company GROUP BY cin) c
        WHERE h.cin=c.cin AND h.source_type IS NULL''')


def approve_cin_change(con, old_cin, new_cin, evidence_source, effective_at):
    """Call inside the same transaction as the authoritative new CIN load."""
    from src.validate.validators import CIN_RE
    if not CIN_RE.fullmatch(new_cin) or not evidence_source.strip():
        raise ValueError('A valid new CIN and authoritative evidence are required')
    existing = con.execute('SELECT entity_key FROM warehouse.cin_history WHERE cin=? AND valid_to IS NULL', [old_cin]).fetchone()
    if existing is None or con.execute('SELECT 1 FROM warehouse.cin_history WHERE cin=?', [new_cin]).fetchone():
        raise ValueError('Old CIN must be current and new CIN must be unassigned')
    con.execute('UPDATE warehouse.cin_history SET valid_to=? WHERE cin=?', [effective_at, old_cin])
    con.execute("INSERT INTO warehouse.cin_history VALUES (?, ?, ?, NULL, ?, 'authoritative_change', 'direct_official')", [existing[0], new_cin, effective_at, evidence_source])


def apply_company_scd(con, staging='stg_mca_df', now=None):
    ensure_history(con)
    now = now or datetime.now(timezone.utc).isoformat()
    types = {row[0]: row[1] for row in con.execute('DESCRIBE warehouse.dim_company').fetchall()}
    columns = [*TRACKED, 'ingested_at', 'source_version']
    projection = ', '.join(f'cast({column} AS {types[column]}) AS {column}' for column in columns)
    con.execute(f'CREATE OR REPLACE TEMP TABLE company_input AS SELECT {projection} FROM {staging}')
    con.execute('''INSERT OR IGNORE INTO warehouse.cin_history
        SELECT sha256('MCA:CIN:'||cin), cin, ingested_at, NULL, source, 'exact_identifier', source_type
        FROM company_input''')
    con.execute(f'''CREATE OR REPLACE TEMP TABLE company_changes AS
        SELECT i.*, h.entity_key, {hash_expression('i.')} AS record_hash,
               CASE WHEN c.entity_key IS NULL THEN i.ingested_at ELSE ? END AS new_valid_from
        FROM company_input i JOIN warehouse.cin_history h USING(cin)
        LEFT JOIN warehouse.dim_company c ON h.entity_key=c.entity_key AND c.is_current
        WHERE h.valid_to IS NULL AND (c.entity_key IS NULL OR c.record_hash IS DISTINCT FROM {hash_expression('i.')})
          AND NOT (coalesce(c.source_type,'')='direct_official' AND i.source_type='bulk_copy')''', [now])
    count = con.execute('SELECT count(*) FROM company_changes').fetchone()[0]
    if con.execute('SELECT count(*) FROM (SELECT entity_key FROM company_changes GROUP BY 1 HAVING count(*)>1)').fetchone()[0]:
        raise ValueError('Multiple incoming current CINs for one entity')
    con.execute('''UPDATE warehouse.dim_company c SET is_current=false, valid_to=n.new_valid_from
        FROM company_changes n WHERE c.entity_key=n.entity_key AND c.is_current''')
    con.execute(f'''INSERT INTO warehouse.dim_company BY NAME SELECT
        sha256(entity_key||record_hash||new_valid_from) AS company_sk, {','.join(columns)},
        entity_key, record_hash, new_valid_from AS valid_from, '{OPEN_END}' AS valid_to, true AS is_current
        FROM company_changes''')
    return count
