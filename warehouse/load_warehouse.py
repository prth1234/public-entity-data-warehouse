"""Load cleaned staging data into DuckDB warehouse with idempotent upserts & SCD Type 2."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from warehouse.finishing.company_history import apply_company_scd
from warehouse.finishing.mca_lookup import saved_records
from warehouse.finishing.run import refresh_finishing

from src.transform.pincode import backfill_branch_pincodes, transform_pincode_directory
from src.transform.standardise import (
    build_gleif_identifier_bridge,
    build_state_dim_df,
    build_validated_gstin_fixture_df,
    transform_gleif_entities,
    transform_gst_hsn_sac,
    transform_ifsc,
    transform_mca_entities,
)


def latest_raw_date_dir(base_dir: Path, source: str) -> Path:
    source_root = base_dir / "data" / "raw" / source
    date_dirs = sorted([d for d in source_root.iterdir() if d.is_dir()])
    if not date_dirs:
        raise FileNotFoundError(f"No raw landing directories found under {source_root}")
    return date_dirs[-1]


def run_warehouse_load(base_dir: Path, db_path: Path | None = None) -> dict[str, Any]:
    """Run transforms on latest raw data and load DuckDB warehouse idempotently."""
    if db_path is None:
        db_path = base_dir / "warehouse" / "zintrl.duckdb"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    ifsc_dir = latest_raw_date_dir(base_dir, "rbi_ifsc")
    mca_dir = latest_raw_date_dir(base_dir, "mca_company")
    gst_dir = latest_raw_date_dir(base_dir, "gst_masters")
    gleif_dir = latest_raw_date_dir(base_dir, "gleif_lei")
    gleif_mca_root = base_dir / "data" / "raw" / "gleif_lei_mca"
    gleif_mca_dirs = tuple(sorted(directory for directory in gleif_mca_root.glob("*") if directory.is_dir()))
    pincode_dir = latest_raw_date_dir(base_dir, "india_post_pincode")
    exact_root = base_dir / "data" / "raw" / "mca_company_exact"
    exact_dirs = tuple(sorted(directory for directory in exact_root.glob("*") if directory.is_dir()))
    mirror_root = base_dir / "data" / "raw" / "mca_company_mirror"
    mirror_dirs = tuple(sorted(directory for directory in mirror_root.glob("*") if directory.is_dir()))
    llp_bulk_root = base_dir / "data" / "raw" / "mca_llp_bulk"
    llp_bulk_dirs = tuple(sorted(directory for directory in llp_bulk_root.glob("*") if directory.is_dir()))

    state_df = build_state_dim_df()
    ifsc_df, ifsc_metrics = transform_ifsc(ifsc_dir)
    pincode_df, pincode_metrics = transform_pincode_directory(pincode_dir)
    ifsc_df, backfill_stats = backfill_branch_pincodes(ifsc_df, pincode_df)
    lei_df, lei_reference_df, lei_metrics = transform_gleif_entities(gleif_dir, gleif_mca_dirs)
    llp_targets = set(lei_reference_df.loc[lei_reference_df["identifier_type"] == "LLPIN", "identifier_value"])
    mca_df, llp_df, mca_metrics = transform_mca_entities(
        mca_dir, exact_dirs, mirror_dirs, llp_bulk_dirs, llp_targets, saved_records(base_dir)
    )
    hsn_df, hsn_metrics = transform_gst_hsn_sac(gst_dir)
    lei_identifier_df = build_gleif_identifier_bridge(lei_df)
    gstin_df = build_validated_gstin_fixture_df()

    # Map state_name -> gst_state_code
    state_map = dict(zip(state_df["state_name"], state_df["gst_state_code"]))
    ifsc_df["gst_state_code"] = ifsc_df["state_name"].map(state_map)
    mca_df["gst_state_code"] = mca_df["state_name"].map(state_map)
    llp_df["gst_state_code"] = llp_df["state_name"].map(state_map)

    with duckdb.connect(str(db_path)) as con:
        con.begin()
        ddl_sql = (base_dir / "warehouse" / "ddl.sql").read_text(encoding="utf-8")
        con.execute(ddl_sql)
        # Ensure schema evolution on existing DuckDB file
        con.execute("ALTER TABLE warehouse.dim_bank_branch ADD COLUMN IF NOT EXISTS pincode_source VARCHAR")
        con.execute("ALTER TABLE warehouse.dim_gstin ADD COLUMN IF NOT EXISTS gstin_status VARCHAR DEFAULT 'reported_not_verified'")
        con.execute("ALTER TABLE warehouse.fact_gst_registration ADD COLUMN IF NOT EXISTS gstin_status VARCHAR DEFAULT 'reported_not_verified'")
        for table in ("dim_company", "dim_llp", "fact_company_status_snapshot"):
            con.execute(f"ALTER TABLE warehouse.{table} ADD COLUMN IF NOT EXISTS source_type VARCHAR")

        # Register staging frames
        con.register("stg_state_df", state_df)
        con.register("stg_ifsc_df", ifsc_df)
        con.register("stg_mca_df", mca_df)
        con.register("stg_llp_df", llp_df)
        con.register("stg_hsn_df", hsn_df)
        con.register("stg_lei_df", lei_df)
        con.register("stg_lei_registry_reference_df", lei_reference_df)
        con.register("stg_lei_identifier_df", lei_identifier_df)
        con.register("stg_pincode_df", pincode_df)
        con.register("stg_gstin_df", gstin_df)

        # Materialise raw_staging tables
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_ifsc AS SELECT * FROM stg_ifsc_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_mca AS SELECT * FROM stg_mca_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_llp AS SELECT * FROM stg_llp_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_hsn_sac AS SELECT * FROM stg_hsn_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_lei AS SELECT * FROM stg_lei_df")
        con.execute("""
            CREATE OR REPLACE TABLE raw_staging.stg_lei_registry_reference
            AS SELECT * FROM stg_lei_registry_reference_df
        """)
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_lei_identifier AS SELECT * FROM stg_lei_identifier_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_pincode AS SELECT * FROM stg_pincode_df")
        con.execute("CREATE OR REPLACE TABLE raw_staging.stg_gstin AS SELECT * FROM stg_gstin_df")

        # Idempotent dimension loads
        con.execute("INSERT OR REPLACE INTO warehouse.dim_state SELECT * FROM stg_state_df")
        con.execute("""
            INSERT OR REPLACE INTO warehouse.dim_bank_branch (
                ifsc, bank_code, bank_name, branch_name, address, city, district,
                state_name, gst_state_code, pincode, pincode_source, micr,
                neft, rtgs, imps, upi, source, ingested_at, source_version
            )
            SELECT
                ifsc, bank_code, bank_name, branch_name, address, city, district,
                state_name, gst_state_code, pincode, pincode_source, micr,
                neft, rtgs, imps, upi, source, ingested_at, source_version
            FROM stg_ifsc_df
        """)
        con.execute("INSERT OR REPLACE INTO warehouse.dim_gstin BY NAME SELECT * FROM stg_gstin_df")
        # Repair legacy reversed keys before applying the latest tariff source.
        con.execute("""
            INSERT OR IGNORE INTO warehouse.dim_hsn_sac BY NAME
            SELECT tariff_code AS code_type, code_type AS tariff_code, description,
                   chapter_or_group, source, ingested_at, source_version
            FROM warehouse.dim_hsn_sac
            WHERE tariff_code IN ('HSN', 'SAC') AND code_type NOT IN ('HSN', 'SAC')
        """)
        con.execute("""
            DELETE FROM warehouse.dim_hsn_sac
            WHERE tariff_code IN ('HSN', 'SAC') AND code_type NOT IN ('HSN', 'SAC')
        """)
        con.execute("INSERT OR REPLACE INTO warehouse.dim_hsn_sac BY NAME SELECT * FROM stg_hsn_df")
        con.execute("INSERT OR REPLACE INTO warehouse.dim_lei SELECT * FROM stg_lei_df")
        con.execute("""
            DELETE FROM warehouse.bridge_lei_identifier
            WHERE lei IN (SELECT lei FROM stg_lei_df)
        """)
        con.execute("INSERT INTO warehouse.bridge_lei_identifier BY NAME SELECT * FROM stg_lei_identifier_df")
        con.execute("""
            DELETE FROM warehouse.bridge_lei_registry_reference
            WHERE lei IN (SELECT lei FROM stg_lei_df)
        """)
        con.execute("""
            INSERT INTO warehouse.bridge_lei_registry_reference BY NAME
            SELECT * FROM stg_lei_registry_reference_df
        """)
        con.execute("INSERT OR REPLACE INTO warehouse.dim_llp BY NAME SELECT * FROM stg_llp_df")
        con.execute("INSERT OR REPLACE INTO warehouse.dim_pincode SELECT * FROM stg_pincode_df")

        # SCD Type 2 by persistent entity key, using every business attribute.
        scd_insert_count = apply_company_scd(con)

        # Facts
        snapshot_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        con.execute(
            f"""
            INSERT OR REPLACE INTO warehouse.fact_company_status_snapshot BY NAME
            SELECT
                '{snapshot_date}' AS snapshot_date,
                cin, gst_state_code, company_status, authorized_capital, paidup_capital,
                source, ingested_at, source_version, source_type
            FROM stg_mca_df
            """
        )
        con.execute(
            f"""
            INSERT OR REPLACE INTO warehouse.fact_gst_registration BY NAME
            SELECT
                gstin, gst_state_code, pan_segment, registration_status, checksum_valid,
                '{snapshot_date}' AS snapshot_date,
                source, ingested_at, source_version
            FROM stg_gstin_df
            """
        )

        refresh_finishing(con, base_dir)

        counts = {
            "dim_state": con.execute("SELECT COUNT(*) FROM warehouse.dim_state").fetchone()[0],
            "dim_bank_branch": con.execute("SELECT COUNT(*) FROM warehouse.dim_bank_branch").fetchone()[0],
            "dim_company": con.execute("SELECT COUNT(*) FROM warehouse.dim_company").fetchone()[0],
            "dim_llp": con.execute("SELECT COUNT(*) FROM warehouse.dim_llp").fetchone()[0],
            "dim_gstin": con.execute("SELECT COUNT(*) FROM warehouse.dim_gstin").fetchone()[0],
            "dim_hsn_sac": con.execute("SELECT COUNT(*) FROM warehouse.dim_hsn_sac").fetchone()[0],
            "dim_lei": con.execute("SELECT COUNT(*) FROM warehouse.dim_lei").fetchone()[0],
            "bridge_lei_identifier": con.execute("SELECT COUNT(*) FROM warehouse.bridge_lei_identifier").fetchone()[0],
            "bridge_lei_registry_reference": con.execute("SELECT COUNT(*) FROM warehouse.bridge_lei_registry_reference").fetchone()[0],
            "dim_pincode": con.execute("SELECT COUNT(*) FROM warehouse.dim_pincode").fetchone()[0],
            "fact_company_status_snapshot": con.execute("SELECT COUNT(*) FROM warehouse.fact_company_status_snapshot").fetchone()[0],
            "fact_gst_registration": con.execute("SELECT COUNT(*) FROM warehouse.fact_gst_registration").fetchone()[0],
        }
        con.commit()

    return {
        "db_path": str(db_path),
        "metrics": {
            "ifsc": ifsc_metrics,
            "ifsc_pincode_backfill": backfill_stats,
            "pincode": pincode_metrics,
            "mca": mca_metrics,
            "hsn_sac": hsn_metrics,
            "gleif_lei": lei_metrics,
        },
        "warehouse_counts": counts,
        "scd_inserts_this_run": scd_insert_count,
    }


if __name__ == "__main__":
    print(json.dumps(run_warehouse_load(Path.cwd()), indent=2))
