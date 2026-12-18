"""Generate review candidates for changed CINs without merging them as exact matches."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import duckdb

from src.ingest.mca_exact import REGISTRY_SHA256, REGISTRY_SNAPSHOT, REGISTRY_URL
from src.ingest.raw_landing import write_raw_payload
from src.validate.validators import CIN_RE


def normalized_name(name: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (name or "").upper())


def find_alias_candidates(base_dir: Path, db_path: Path, export_path: Path) -> dict[str, int]:
    """Match exact normalized names and stable CIN components in the MCA mirror."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        pending = con.execute("""
            WITH unmatched AS (
                SELECT DISTINCT r.lei, r.identifier_value AS cin, l.legal_name
                FROM warehouse.bridge_lei_registry_reference r
                JOIN warehouse.dim_lei l USING (lei)
                ANTI JOIN warehouse.dim_company m ON m.cin = r.identifier_value AND m.is_current
                WHERE r.authority_id = 'RA000394' AND r.identifier_type = 'CIN'
            )
            SELECT u.*, EXISTS (
                SELECT 1 FROM warehouse.v_gleif_mca_tax_reference t
                WHERE t.lei = u.lei AND t.registry_id = u.cin AND t.identifier_type = 'GSTIN'
            ) AS gstin_evidence
            FROM unmatched u
        """).fetchall()
    by_key = defaultdict(list)
    for lei, cin, name, gstin_evidence in pending:
        if normalized_name(name):
            by_key[(cin[6:12], cin[15:], normalized_name(name))].append(
                (lei, cin, name, gstin_evidence)
            )
    components = {(state_year, registration_number) for state_year, registration_number, _ in by_key}
    alternatives = defaultdict(dict)
    with export_path.open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != REGISTRY_SHA256:
            raise ValueError("The MCA mirror does not match the pinned release")
        raw.seek(0)
        with gzip.open(raw, "rt", encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                cin = row["reg_number_raw"].strip().upper()
                if not CIN_RE.fullmatch(cin):
                    continue
                component_key = (cin[6:12], cin[15:])
                if component_key not in components:
                    continue
                key = (*component_key, normalized_name(row["legal_name_norm"]))
                if key in by_key:
                    alternatives[key][cin] = row["legal_name_norm"]
    candidates = []
    for key, possible in alternatives.items():
        if len(possible) != 1 or len(by_key[key]) != 1:
            continue
        new_cin, normalized_mca_name = next(iter(possible.items()))
        lei, source_cin, name, gstin_evidence = by_key[key][0]
        if source_cin == new_cin:
            continue
        candidates.append({
            "lei": lei,
            "gleif_cin": source_cin,
            "candidate_mca_cin": new_cin,
            "gleif_name": name,
            "mca_name": normalized_mca_name,
            "gstin_evidence": gstin_evidence,
        })
    candidates.sort(key=lambda row: row["gleif_cin"])
    counts = {
        "exact_unmatched_cins": len({row[1] for row in pending}),
        "unique_alias_candidates": len(candidates),
        "candidates_with_gstin_evidence": sum(row["gstin_evidence"] for row in candidates),
    }
    payload = json.dumps({
        "method": "exact_normalized_name_state_year_registration_number",
        "source_export_sha256": REGISTRY_SHA256,
        "license": "CC BY 4.0 Companies.Directory compilation of MCA OGD data under GODL India",
        **counts,
        "records": candidates,
    }, indent=2).encode()
    scope = hashlib.sha256(payload).hexdigest()[:12]
    write_raw_payload(
        base_dir=base_dir,
        source="mca_cin_alias_review",
        filename=f"candidates_{scope}.json",
        payload=payload,
        source_url=REGISTRY_URL,
        http_status=200,
        source_version=REGISTRY_SNAPSHOT,
    )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("warehouse/zintrl.duckdb"))
    parser.add_argument("--registry-export", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(find_alias_candidates(Path.cwd(), args.database, args.registry_export), indent=2))
