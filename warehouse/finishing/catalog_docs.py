"""Generate table/column dictionary and Mermaid ER diagram from DuckDB's catalog."""
from pathlib import Path
import duckdb

PURPOSE = {
    'dim_state':'GST state code, canonical state and ISO mapping.',
    'dim_bank_branch':'IFSC bank branch, payment rails and recorded or district-inferred postal code.',
    'dim_company':'SCD2 MCA company versions; company_sk is version key and entity_key is persistent.',
    'dim_llp':'Current official LLP master keyed by LLPIN; persistent entity_key.',
    'dim_gstin':'Structurally shaped source-reported GSTINs and separately sourced synthetic fixtures.',
    'dim_hsn_sac':'Tariff master keyed by code type and tariff code.',
    'dim_lei':'Unique latest GLEIF legal entity identifier and core fields.',
    'dim_pincode':'India Post postal code master with district/state attributes.',
    'fact_company_status_snapshot':'Company state/capital snapshot keyed by input snapshot date and CIN.',
    'fact_gst_registration':'Synthetic GSTIN validator fixture snapshot, not a live registration fact.',
    'bridge_lei_identifier':'Primary GLEIF identifier extraction and checksum-based PAN segment derivation.',
    'bridge_lei_registry_reference':'Source-attested typed primary/secondary registry identifiers, authority and artifact.',
    'bridge_lei_mca_direct_exact':'Exact GLEIF registry reference pairs with directly obtained official MCA rows.',
    'bridge_lei_mca_bulk_exact':'Exact GLEIF registry reference pairs with pinned third-party MCA copy rows.',
    'bridge_entity_pan_gstin':'Exact registry-linked entity/LEI/PAN/GSTIN one-to-many source-reported crosswalk.',
    'cin_history':'Persistent entity identity, observed CIN interval and evidence for any approved change.',
    'cin_candidate_review':'Unresolved CIN and name-matched alternate candidates or no-candidate reason; review only.',
    'cin_prior_candidate_audit':'Previous candidate inventory overlap with expanded review.',
    'gleif_landing_audit':'Immutable full-run plan and page checksum audit evidence.',
    'gleif_partition_gap_check':'Public API counts for uncovered date intervals.',
    'gstin_integrity':'All GST-authority refs, including invalid formats; checksum, state, PAN agreement and type flags.',
    'lei_details':'Typed registration dates, available legal address and source authority/relationship metadata.',
    'lei_relationship':'Retrieved live GLEIF Level 2 parent or explicit reporting exception and response evidence.',
    'mca_bulk_inventory':'Pinned third-party CSV counts, CIN/LLPIN shapes, struck-off status and postal completeness.',
    'mca_official_lookup_evidence':'Historical or checkpointed exact official query outcome and source artifact.',
    'mca_source_comparison':'Overlapping direct and bulk CIN values, comparator availability and disagreement.',
    'pan_conflict_detail':'Evidence rows for observed multiple/shared PAN conflicts and undetermined cause.',
    'pan_type_integrity':'Reported PAN, IEC and GSTIN segment vs CIN/LLPIN entity-type consistency.',
    'registry_gap_reason':'Signed contribution rows reconciling distinct registry IDs and LEI record totals.',
    'source_metadata':'MCA provenance, source type, license, snapshot and pinned artifact fingerprint.',
    'vendor_gstin_lookup':'Independent authorized live GSTN/GSP response export inventory; empty until available.',
}
LOGICAL = {
    'stg_ifsc':'ifsc', 'stg_mca':'cin', 'stg_llp':'llpin', 'stg_hsn_sac':'code_type, tariff_code',
    'stg_lei':'lei', 'stg_lei_registry_reference':'lei, authority_id, identifier_value, source_field',
    'stg_lei_identifier':'lei, identifier_type, identifier_value, extraction_method', 'stg_pincode':'pincode', 'stg_gstin':'gstin',
    'cin_candidate_review':'reported_cin, lei, candidate_cin (nullable for no candidate)',
    'cin_prior_candidate_audit':'singleton', 'mca_bulk_inventory':'singleton',
    'gstin_integrity':'lei, gstin, source_field', 'mca_official_lookup_evidence':'identifier_value, lookup_batch, source_artifact',
    'mca_source_comparison':'cin', 'pan_conflict_detail':'registry_id, lei, authority_id, identifier_value, source_field',
    'pan_type_integrity':'registry_type, registry_id, lei, authority_id, identifier_value, source_field',
    'registry_gap_reason':'lei, identifier_value, reason_code',
}
EDGES = [
    ('stg_ifsc','dim_bank_branch','IFSC load'), ('stg_mca','dim_company','CIN load'), ('stg_llp','dim_llp','LLPIN load'),
    ('stg_lei','dim_lei','LEI load'), ('stg_lei_registry_reference','bridge_lei_registry_reference','source reference load'),
    ('stg_lei_identifier','bridge_lei_identifier','identifier load'), ('stg_pincode','dim_pincode','postal load'),
    ('stg_hsn_sac','dim_hsn_sac','tariff load'), ('stg_gstin','fact_gst_registration','fixture load'),
    ('stg_gstin','dim_gstin','fixture load'), ('dim_company','fact_company_status_snapshot','snapshot CIN'),
    ('dim_gstin','fact_gst_registration','synthetic GSTIN'), ('dim_company','cin_history','entity key and CIN'),
    ('dim_lei','lei_details','LEI'), ('dim_lei','bridge_lei_registry_reference','LEI'), ('dim_lei','bridge_lei_identifier','LEI'),
    ('dim_lei','bridge_lei_mca_direct_exact','LEI'), ('dim_lei','bridge_lei_mca_bulk_exact','LEI'),
    ('dim_company','bridge_lei_mca_direct_exact','CIN conditional'), ('dim_llp','bridge_lei_mca_direct_exact','LLPIN conditional'),
    ('dim_company','bridge_lei_mca_bulk_exact','CIN conditional'), ('dim_llp','bridge_lei_mca_bulk_exact','LLPIN conditional'),
    ('dim_lei','bridge_entity_pan_gstin','LEI'), ('dim_company','bridge_entity_pan_gstin','entity key conditional'),
    ('dim_llp','bridge_entity_pan_gstin','entity key conditional'), ('dim_gstin','bridge_entity_pan_gstin','GSTIN evidence'),
    ('dim_lei','gstin_integrity','LEI'), ('gstin_integrity','dim_gstin','structural GSTIN'),
    ('bridge_lei_registry_reference','pan_type_integrity','source reference'), ('bridge_lei_registry_reference','pan_conflict_detail','source evidence'),
    ('dim_lei','registry_gap_reason','LEI'), ('dim_lei','cin_candidate_review','reported LEI only'),
    ('cin_candidate_review','cin_prior_candidate_audit','prior review overlap'),
    ('dim_lei','lei_relationship','child LEI'), ('dim_lei','lei_relationship','optional parent exists in cohort'),
    ('dim_gstin','vendor_gstin_lookup','authorized exact GSTIN'), ('dim_company','mca_source_comparison','CIN'),
    ('mca_bulk_inventory','mca_source_comparison','pinned copy audit'), ('mca_bulk_inventory','cin_candidate_review','pinned copy review'),
    ('dim_llp','mca_official_lookup_evidence','LLPIN query evidence'), ('dim_company','mca_official_lookup_evidence','CIN query evidence'),
    ('gleif_landing_audit','gleif_partition_gap_check','snapshot boundary audit'),
    *[('dim_state',t,'state code') for t in ('dim_bank_branch','dim_company','dim_llp','dim_gstin','fact_company_status_snapshot','fact_gst_registration')],
    *[('dim_pincode',t,'recorded or approximate postal code') for t in ('dim_bank_branch','dim_company','dim_llp','dim_lei')],
    *[('source_metadata',t,'source label') for t in ('dim_company','dim_llp','fact_company_status_snapshot','mca_source_comparison')],
]


def generate(base: Path, db: Path):
    with duckdb.connect(str(db),read_only=True) as con:
        tables = con.execute("""SELECT table_schema,table_name,table_type FROM information_schema.tables
          WHERE table_schema IN ('warehouse','raw_staging') ORDER BY table_schema,table_name""").fetchall()
        columns = con.execute("""SELECT table_schema,table_name,column_name,data_type,is_nullable
          FROM information_schema.columns WHERE table_schema IN ('warehouse','raw_staging') ORDER BY table_schema,table_name,ordinal_position""").fetchall()
        keys = {name:cols for name,cols in con.execute("SELECT table_name,constraint_column_names FROM duckdb_constraints() WHERE schema_name='warehouse' AND constraint_type='PRIMARY KEY'").fetchall()}
        unique = {name:expr.strip('[]').split(', ') for name,expr in con.execute("SELECT table_name,expressions FROM duckdb_indexes() WHERE schema_name='warehouse' AND is_unique").fetchall()}
    dictionary = ['# Warehouse data dictionary', '', 'Observed catalog of the finished DuckDB database. Primary and unique keys are enforced where indicated; logical keys describe join grain for staging and audit tables. The joins are analytical relationships. Key columns and source provenance are listed with each table.', '',
        '## Provenance and link semantics','',
        '- `source`, `source_version`, `ingested_at`, `source_artifact`, `source_url`, `fetched_at` and `published_at` identify supplier, version, artifact and observation timestamps.',
        '- `source_type` / `mca_source_type`: `direct_official` or `bulk_copy`. Exact live lookup evidence is available in `mca_official_lookup_evidence`.',
        '- `entity_key` is the persistent MCA company/LLP surrogate. `company_sk` is a version identifier, and CIN changes require authoritative adjudication.',
        '- `gstin_status=reported_not_verified` labels GLEIF claims and synthetic fixtures. Authorized vendor responses occupy a separate table.',
        '- `link_quality` and `tax_link_quality` are review flags. Candidate scores are inferred heuristics. `pincode_source=inferred_from_district` indicates approximate postal linkage.', '',
        'See [ER diagram](er_diagram.md), [MCA provenance](mca_provenance.md), [CIN history](cin_history.md), [link quality](link_quality.md), and [tax integrity](tax_integrity.md).','', '## Tables','']
    mermaid = ['# Warehouse ER diagram', '', 'Observed table names and keys. The relationships depict logical join paths; optional and inferred links are labeled. Source-specific exact links, candidates and vendor lookups have separate physical tables.', '', '```mermaid','erDiagram']
    nodes = {}
    for schema,name,kind in tables:
        if kind!='BASE TABLE':
            continue
        cols = [(col,typ,nullable) for sch,t,col,typ,nullable in columns if sch==schema and t==name]
        dictionary += [f'### `{schema}.{name}`','',PURPOSE.get(name,'Transformed input staging table; retained for reproducibility.'),'',
                       '**Key:** ' + (', '.join(keys[name])+' (primary key)' if name in keys else ', '.join(unique[name])+' (unique index)' if name in unique else LOGICAL.get(name,'logical audit grain')),'',
                       '| Column | Type | Nullable |','|---|---|---|']
        dictionary += [f'| `{col}` | `{typ.replace("|", "<pipe>")}` | {nullable} |' for col,typ,nullable in cols] + ['']
        node = ('staging_' if schema=='raw_staging' else '')+name
        nodes[name] = node
        mermaid.append(f'    {node} {{')
        important = set(keys.get(name,[])+unique.get(name,[])) | set(LOGICAL.get(name,'').split(', ')) | {'cin','llpin','lei','entity_key','gstin','pan','pan_segment','source','source_type','mca_source_type','source_artifact','pincode','pincode_source','gstin_status','registry_id','identifier_value','child_lei','parent_lei','link_quality','confidence','valid_from','valid_to','record_hash','run_date','snapshot_date'}
        shown = [(col,typ) for col,typ,_ in cols if col in important] or [(cols[0][0],cols[0][1])]
        for col,typ in shown:
            simple = 'int' if 'INT' in typ else 'timestamp' if 'TIMESTAMP' in typ else 'boolean' if typ=='BOOLEAN' else 'date' if typ=='DATE' else 'string'
            mark = ' PK' if col in keys.get(name,[]) else ' UK' if col in unique.get(name,[]) else ''
            mermaid.append(f'        {simple} {col}{mark}')
        mermaid.append('    }')
    for left,right,label in EDGES:
        if left in nodes and right in nodes:
            mermaid.append(f'    {nodes[left]} o|--o{{ {nodes[right]} : "{label}"')
    mermaid += ['```','', 'Full column definitions and the physical/unique key inventory are in the [data dictionary](data_dictionary.md).']
    dictionary += ['## Analytical views','', '| View | Columns |','|---|---|']
    for schema,name,kind in tables:
        if kind=='VIEW':
            cols = [f'`{col}`' for sch,t,col,_,_ in columns if sch==schema and t==name]
            dictionary.append(f'| `{schema}.{name}` | {", ".join(cols)} |')
    (base/'docs/data_dictionary.md').write_text('\n'.join(dictionary)+'\n')
    (base/'docs/er_diagram.md').write_text('\n'.join(mermaid)+'\n')


if __name__=='__main__':
    generate(Path.cwd(),Path('warehouse/zintrl.duckdb'))
