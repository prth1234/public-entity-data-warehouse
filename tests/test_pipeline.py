"""Unit and integration tests for validators, transforms, raw landing, and DuckDB idempotency."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

from src.ingest import mca_exact
from src.ingest import gleif_full_mca
from src.ingest.raw_landing import write_raw_payload
from src.transform.pincode import backfill_branch_pincodes, transform_pincode_directory
from src.transform.standardise import extract_pincode, normalise_state, transform_gleif_lei, transform_gleif_entities
import pandas as pd
from src.validate.schema_drift import check_schema_drift
from src.validate.validators import (
    IfscBranchRecord,
    compute_gstin_checksum,
    parse_cin,
    parse_gstin,
    validate_gstin_checksum,
)
from warehouse.load_warehouse import run_warehouse_load


def test_ifsc_validator() -> None:
    rec = IfscBranchRecord(
        ifsc="sbin0000001",
        bank_code="SBIN",
        branch_name="KOLKATA MAIN",
        pincode="700001",
    )
    assert rec.ifsc == "SBIN0000001"

    with pytest.raises(ValueError):
        IfscBranchRecord(ifsc="INVALID123", bank_code="INVA", branch_name="BAD")


def test_parse_cin() -> None:
    parsed = parse_cin("U27900GJ2025PTC166696")
    assert parsed.listing_status == "U"
    assert parsed.industry_code == "27900"
    assert parsed.state_code == "GJ"
    assert parsed.incorporation_year == 2025
    assert parsed.ownership_type == "PTC"
    assert parsed.registration_number == "166696"

    with pytest.raises(ValueError):
        parse_cin("BAD_CIN")


def test_gstin_checksum_and_parse() -> None:
    prefix = "24AABCE1234F1Z"
    chk = compute_gstin_checksum(prefix)
    gstin = prefix + chk
    assert validate_gstin_checksum(gstin) is True
    parsed = parse_gstin(gstin)
    assert parsed.state_code == "24"
    assert parsed.pan_segment == "AABCE1234F"
    assert parsed.entity_number == "1"
    assert parsed.checksum_valid is True

    # Corrupt last char
    bad_char = "0" if chk != "0" else "1"
    assert validate_gstin_checksum(prefix + bad_char) is False


def test_normalise_state_and_pincode() -> None:
    assert normalise_state("gujarat") == "GUJARAT"
    assert normalise_state("Orissa") == "ODISHA"
    assert normalise_state(None, iso_hint="IN-WB") == "WEST BENGAL"
    assert extract_pincode("1 STRAND ROAD, KOLKATA 700001") == "700001"
    assert extract_pincode("NO PINCODE HERE") is None


def test_schema_drift() -> None:
    rep_ok = check_schema_drift("test", {"a", "b"}, {"a", "b", "c"})
    assert rep_ok.has_breaking_drift is False
    assert rep_ok.unexpected_columns == {"c"}

    rep_bad = check_schema_drift("test", {"a", "b"}, {"a"})
    assert rep_bad.has_breaking_drift is True
    assert rep_bad.missing_columns == {"b"}


def test_raw_landing_writer(tmp_path: Path) -> None:
    payload = b'{"hello": "world"}'
    p_path, m_path = write_raw_payload(
        base_dir=tmp_path,
        source="unit_test",
        filename="sample.json",
        payload=payload,
        source_url="https://example.org/sample.json",
        http_status=200,
        source_version="v1",
        date_str="2026-11-18",
    )
    assert p_path.read_bytes() == payload
    meta = json.loads(m_path.read_text(encoding="utf-8"))
    assert meta["checksum_sha256"] == hashlib.sha256(payload).hexdigest()
    assert meta["http_status"] == 200
    assert meta["source_version"] == "v1"


def test_gleif_mca_supplement_preserves_base_records(tmp_path: Path) -> None:
    def record(lei: str, name: str) -> dict:
        return {
            "id": lei,
            "attributes": {"entity": {
                "legalName": {"name": name},
                "registeredAt": {"id": "RA000394"},
                "legalAddress": {"country": "IN"},
            }},
        }

    first, second = "FIRST", "SECOND"
    baseline, _ = write_raw_payload(
        base_dir=tmp_path, source="gleif_lei", date_str="2026-11-18",
        filename="gleif_in_page_0001.json",
        payload=json.dumps({"data": [record(first, "Original"), record(second, "Preserved")]}).encode(),
        source_url="https://example.org", http_status=200, source_version="base",
    )
    supplemental, _ = write_raw_payload(
        base_dir=tmp_path, source="gleif_lei_mca", date_str="2026-12-18",
        filename="gleif_in_page_0001.json",
        payload=json.dumps({"data": [record(first, "Updated")]}).encode(),
        source_url="https://example.org", http_status=200, source_version="targeted",
    )
    rows, metrics = transform_gleif_lei(baseline.parent, (supplemental.parent,))
    by_lei = rows.set_index("lei")
    assert by_lei.loc[first, "legal_name"] == "Updated"
    assert by_lei.loc[first, "source_version"] == "targeted"
    assert by_lei.loc[second, "legal_name"] == "Preserved"
    assert metrics["duplicates_dropped"] == 1


def test_gleif_partition_keeps_boundary_days(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeClient:
        def get(self, url, params):
            start, end = (date.fromisoformat(v)
                          for v in params["filter[registration.initialRegistrationDate]"].split(".."))
            count = 2 * (end - start).days
            return SimpleNamespace(status_code=200, text=json.dumps({"meta": {"pagination": {"total": count}}}))

    monkeypatch.setattr(gleif_full_mca, "MAX_SLICE_SIZE", 4)
    slices = gleif_full_mca.plan_slices(FakeClient(), date(2020, 1, 1), date(2020, 1, 6))
    assert sum(item["expected"] for item in slices) == 10
    assert all(left["end"] == right["start"] for left, right in zip(slices, slices[1:]))


def test_gleif_tax_crosswalk_uses_authority_and_checksum(tmp_path: Path) -> None:
    cin = "U27900GJ2025PTC166696"
    pan = "AAACB1234D"
    prefix = "24" + pan + "1Z"
    gstin = prefix + compute_gstin_checksum(prefix)
    invalid_gstin = prefix + ("0" if gstin[-1] != "0" else "1")
    record = {
        "id": "SYNTHETICLEI",
        "attributes": {
            "entity": {"legalName": {"name": "Test Company"},
                       "registeredAt": {"id": "RA000394"}, "registeredAs": cin},
            "registration": {
                "otherValidationAuthorities": [
                    {"validatedAt": {"id": "RA000754"}, "validatedAs": gstin},
                    {"validatedAt": {"id": "RA000754"}, "validatedAs": invalid_gstin},
                    {"validatedAt": {"id": "RA001095"}, "validatedAs": pan},
                ]
            },
        },
    }
    path, _ = write_raw_payload(
        base_dir=tmp_path, source="gleif_lei", date_str="2026-12-18",
        filename="gleif_in_page_0001.json", payload=json.dumps({"data": [record]}).encode(),
        source_url="https://example.org", http_status=200, source_version="test",
    )
    _, refs, _ = transform_gleif_entities(path.parent)
    assert len(refs) == 4
    with duckdb.connect(":memory:") as con:
        con.execute(Path("warehouse/ddl.sql").read_text())
        con.register("refs", refs)
        con.execute("INSERT INTO warehouse.bridge_lei_registry_reference BY NAME SELECT * FROM refs")
        con.execute("""
            INSERT INTO warehouse.dim_company(
                company_sk, cin, company_name, record_hash, valid_from, valid_to, is_current,
                source, ingested_at, source_version
            ) VALUES ('x', ?, 'Test Company', 'x', '2026', '9999', TRUE, 'test', '2026', 'test')
        """, [cin])
        assert con.execute("""
            SELECT registry_id, gstin, pan, income_tax_pan_agrees, conflicting_pans_for_registry
            FROM warehouse.v_mca_gstin_pan_links
        """).fetchall() == [(cin, gstin, pan, True, False)]


def test_warehouse_idempotency(tmp_path: Path) -> None:
    root = Path.cwd()
    database = tmp_path / "zintrl_test.duckdb"
    res1 = run_warehouse_load(root, database)
    with duckdb.connect(str(database)) as con:
        con.execute("""
            INSERT INTO warehouse.dim_hsn_sac
            VALUES ('0000', 'HSN', 'Legacy-only row', NULL, 'test', 'test', 'test')
        """)
    res2 = run_warehouse_load(root, database)
    assert res2["scd_inserts_this_run"] == 0
    expected_counts = dict(res1["warehouse_counts"])
    expected_counts["dim_hsn_sac"] += 1
    assert res2["warehouse_counts"] == expected_counts
    expected_tables = dict(res1["all_table_counts"])
    expected_tables["warehouse.dim_hsn_sac"] += 1
    assert res2["all_table_counts"] == expected_tables
    assert res2["warehouse_counts"]["dim_bank_branch"] >= 180000
    assert res2["warehouse_counts"]["dim_company"] >= 30
    assert res2["warehouse_counts"]["dim_pincode"] >= 19000
    assert res2["warehouse_counts"]["dim_lei"] >= 10000
    assert res2["warehouse_counts"]["dim_llp"] > 0
    assert res2["warehouse_counts"]["bridge_lei_identifier"] > 0
    with duckdb.connect(str(database), read_only=True) as con:
        assert con.execute("""
            SELECT count(*) FROM warehouse.dim_hsn_sac WHERE code_type NOT IN ('HSN', 'SAC')
        """).fetchone() == (0,)
        assert con.execute("""
            SELECT description FROM warehouse.dim_hsn_sac WHERE code_type = 'HSN' AND tariff_code = '0000'
        """).fetchone() == ("Legacy-only row",)
        assert con.execute("""
            SELECT count(*) FROM warehouse.bridge_lei_identifier
            WHERE extraction_method = 'gstin_pan_segment' AND gstin_checksum_valid IS DISTINCT FROM TRUE
        """).fetchone() == (0,)

        # All new physical tables are covered by the repeat cardinality check above.
        assert con.execute("""SELECT sum(lei_records)=sum(resolved_leis+unresolved_leis) FROM warehouse.v_resolution_funnel""").fetchone()[0]
        assert con.execute("""SELECT sum(gap_delta)=(SELECT sum(lei_records-distinct_ids) FROM warehouse.v_resolution_funnel)
            FROM warehouse.registry_gap_reason""").fetchone() == (True,)
        assert con.execute("SELECT count(*) FROM warehouse.v_lei_check_digit WHERE registration_authority_id='RA000394' AND NOT checksum_valid").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.dim_company WHERE entity_key IS NULL OR source_type NOT IN ('direct_official','bulk_copy')").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.dim_llp WHERE entity_key IS NULL OR source_type<>'direct_official'").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.bridge_entity_pan_gstin WHERE entity_key IS NULL OR gstin_status<>'reported_not_verified' OR (pan_conflict AND tax_link_quality='high')").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.v_exact_link_agreement WHERE pan_conflict AND link_quality='high'").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.gstin_integrity WHERE gstin_status<>'reported_not_verified' OR (checksum_valid AND NOT structure_valid)").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.dim_gstin WHERE gstin_status<>'reported_not_verified'").fetchone() == (0,)
        assert con.execute("""SELECT count(*) FROM warehouse.bridge_lei_mca_direct_exact d JOIN warehouse.bridge_lei_mca_bulk_exact b
            USING(lei,identifier_type,identifier_value)""").fetchone() == (0,)
        assert con.execute("""SELECT count(*) FROM warehouse.cin_candidate_review c JOIN warehouse.v_mca_exact_links e
            ON c.reported_cin=e.identifier_value AND e.identifier_type='CIN'""").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.gleif_partition_gap_check WHERE api_record_count<>0").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.lei_relationship WHERE (parent_lei IS NULL)=(exception_reason IS NULL)").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.v_linked_entity_breakdown WHERE population_caveat IS NULL").fetchone() == (0,)
        assert con.execute("SELECT count(*) FROM warehouse.v_bank_pincode_provenance WHERE pincode_source='inferred_from_district' AND district_inferred IS DISTINCT FROM true").fetchone() == (0,)


def test_mca_exact_rejects_unfiltered_responses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = "L10000GJ2000PLC000001", "L10000GJ2000PLC000002"
    database = tmp_path / "zintrl_test.duckdb"
    with duckdb.connect(str(database)) as con:
        con.execute("CREATE SCHEMA warehouse")
        con.execute("CREATE TABLE warehouse.dim_company (cin VARCHAR, is_current BOOLEAN)")
        con.execute("CREATE TABLE warehouse.dim_lei (registered_as VARCHAR)")
        con.execute("INSERT INTO warehouse.dim_lei VALUES (?), (?)", [first, second])

    requests = []

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url, params):
            requests.append(params["filters[CIN]"])
            payload = {"status": "ok", "total": 1, "records": [{"CIN": first}]}
            text = json.dumps(payload)
            return SimpleNamespace(status_code=200, text=text, content=text.encode())

    monkeypatch.setattr(mca_exact, "PoliteHttpClient", FakeClient)
    monkeypatch.setattr(mca_exact, "check_robots", lambda *args, **kwargs: SimpleNamespace(allowed=True))
    results = mca_exact.recover_mca_cins(tmp_path, database)
    assert results["found"] == 1
    assert results["stop_reason"] == "Unexpected exact-CIN response"
    assert requests == [first, second]
    assert len(list(tmp_path.glob(f"data/raw/mca_company_exact/*/cin_{first}.json"))) == 1
    assert not list(tmp_path.glob(f"data/raw/mca_company_exact/*/cin_{second}.json"))


def test_pincode_transform_and_backfill(tmp_path: Path) -> None:
    csv_bytes = (
        b'"CircleName","RegionName","DivisionName","OfficeName","Pincode","OfficeType","Delivery","District","StateName","Latitude","Longitude"\n'
        b'"Gujarat Circle","Vadodara","Vadodara","Alkapuri S.O","390007","SO","Delivery","VADODARA","GUJARAT","22.3","73.1"\n'
        b'"Gujarat Circle","Vadodara","Vadodara","Bad Pin","99999","SO","Delivery","VADODARA","GUJARAT","22.3","73.1"\n'
    )
    write_raw_payload(
        base_dir=tmp_path,
        source="india_post_pincode",
        filename="pincode.csv",
        payload=csv_bytes,
        source_url="https://example.org/pincode.csv",
        http_status=200,
        source_version="test",
        date_str="2026-11-18",
    )
    pin_df, metrics = transform_pincode_directory(tmp_path / "data" / "raw" / "india_post_pincode" / "2026-11-18")
    assert metrics["unique_pincodes"] == 1
    assert metrics["invalid_pincode_dropped"] == 1

    ifsc_df = pd.DataFrame([
        {"ifsc": "SBIN0000001", "state_name": "GUJARAT", "district": "VADODARA", "pincode": "390001"},
        {"ifsc": "SBIN0000002", "state_name": "GUJARAT", "district": "VADODARA", "pincode": None},
        {"ifsc": "SBIN0000003", "state_name": "GUJARAT", "district": "UNKNOWN_DIST", "pincode": None},
    ])
    filled_df, stats = backfill_branch_pincodes(ifsc_df, pin_df)
    assert stats["filled_from_district"] == 1
    assert filled_df.loc[0, "pincode_source"] == "original"
    assert filled_df.loc[1, "pincode"] == "390007"
    assert filled_df.loc[1, "pincode_source"] == "inferred_from_district"
    assert pd.isna(filled_df.loc[2, "pincode_source"])
