"""Audit the pinned MCA export against all independent official CINs loaded."""
from pathlib import Path


def compare(con, base: Path):
    csv_file = base / 'data/raw/.mca-registry-cache/in-companies-official-8f89d4f6365e.csv.gz'
    con.execute('CREATE TEMP TABLE mca_bulk_scan AS SELECT * FROM read_csv(?, all_varchar=true, header=true)', [str(csv_file)])
    con.execute('''CREATE OR REPLACE TABLE warehouse.mca_bulk_inventory AS
        SELECT count(*) AS total_rows,
        count(*) FILTER (WHERE regexp_full_match(upper(trim(reg_number_raw)),'[A-Z][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}')) AS cin_rows,
        count(*) FILTER (WHERE regexp_full_match(upper(trim(reg_number_raw)),'[A-Z]{3}-[0-9]{4}')) AS llpin_rows,
        count(*) FILTER (WHERE lower(trim(status)) LIKE '%strike%') AS strike_off_rows,
        count(*) FILTER (WHERE nullif(trim(addr_zip),'') IS NOT NULL) AS nonempty_zip_rows
        FROM mca_bulk_scan''')
    con.execute('''CREATE OR REPLACE TABLE warehouse.mca_source_comparison AS
        SELECT c.cin, c.company_name AS official_name, b.legal_name_norm AS bulk_name,
               c.company_status AS official_status, b.status AS bulk_status,
               c.registered_address AS official_address, b.addr_city AS bulk_city,
               c.pincode AS official_pincode, nullif(trim(b.addr_zip),'') AS bulk_pincode,
               CASE WHEN nullif(trim(c.company_name),'') IS NOT NULL AND nullif(trim(b.legal_name_norm),'') IS NOT NULL
                    THEN regexp_replace(upper(c.company_name),'[^A-Z0-9]','','g')=regexp_replace(upper(b.legal_name_norm),'[^A-Z0-9]','','g') END AS name_agrees,
               CASE WHEN nullif(trim(c.company_status),'') IS NOT NULL AND nullif(trim(b.status),'') IS NOT NULL
                    THEN regexp_replace(lower(c.company_status),'[^a-z0-9]','','g')=regexp_replace(lower(b.status),'[^a-z0-9]','','g') END AS status_agrees,
               NULL::BOOLEAN AS address_agrees,
               CASE WHEN c.pincode IS NOT NULL AND nullif(trim(b.addr_zip),'') IS NOT NULL THEN c.pincode=trim(b.addr_zip) END AS pincode_agrees,
               'direct_official' AS official_source_type, 'bulk_copy' AS bulk_source_type
        FROM warehouse.dim_company c JOIN mca_bulk_scan b ON c.cin=upper(trim(b.reg_number_raw))
        WHERE c.is_current AND c.source_type='direct_official' ''')
    con.execute('''CREATE OR REPLACE VIEW warehouse.v_mca_source_disagreements AS SELECT *
        FROM warehouse.mca_source_comparison WHERE name_agrees=false OR status_agrees=false OR address_agrees=false OR pincode_agrees=false''')
    con.execute('DROP TABLE mca_bulk_scan')
