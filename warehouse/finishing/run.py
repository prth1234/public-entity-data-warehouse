"""Refresh deterministic linkage audits against the current warehouse and raw artifacts."""
from pathlib import Path

from warehouse.finishing.candidates import review_candidates
from warehouse.finishing.company_history import ensure_history
from warehouse.finishing.completeness import verify_landing
from warehouse.finishing.gleif_details import load_details
from warehouse.finishing.gleif_level2 import load_level2_cache
from warehouse.finishing.import_gst_verification import ensure_vendor_schema
from warehouse.finishing.llp_evidence import refresh_lookup_evidence
from warehouse.finishing.provenance import compare


def refresh_finishing(con, base: Path):
    directory = base/'warehouse/finishing'
    def execute(name):
        con.execute((directory/name).read_text())

    execute('01_reconciliation.sql')
    execute('02_provenance.sql')
    bulk_present = (base/'data/raw/.mca-registry-cache/in-companies-official-8f89d4f6365e.csv.gz').exists()
    if bulk_present:
        compare(con,base)
    load_details(con,base)
    execute('03_agreement.sql')
    ensure_history(con)
    if bulk_present:
        review_candidates(con,base)
    execute('05_tax_integrity.sql')
    refresh_lookup_evidence(con,base)
    load_level2_cache(con,base)
    verify_landing(con,base)
    execute('07_gleif_completeness.sql')
    ensure_vendor_schema(con)
    if (directory/'09_analytics.sql').exists():
        execute('09_analytics.sql')


if __name__=='__main__':
    import argparse
    import duckdb
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,default=Path('warehouse/zintrl.duckdb'))
    args=parser.parse_args()
    with duckdb.connect(str(args.db)) as con:
        con.begin()
        refresh_finishing(con,Path.cwd())
        con.commit()
