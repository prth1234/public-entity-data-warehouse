"""Look up unmatched GLEIF CIN references in the official MCA OGD resource."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import duckdb
import httpx

from src.ingest.http_client import PoliteHttpClient
from src.ingest.mca_ingest import DEFAULT_SAMPLE_KEY, MCA_API_URL
from src.ingest.raw_landing import write_raw_payload
from src.ingest.robots_checker import check_robots
from src.validate.validators import CIN_RE, LLPIN_RE


def unmatched_cins(db_path: Path) -> list[str]:
    with duckdb.connect(str(db_path), read_only=True) as con:
        has_refs = con.execute("""
            SELECT count(*) FROM information_schema.tables
            WHERE table_schema = 'warehouse' AND table_name = 'bridge_lei_registry_reference'
        """).fetchone()[0]
        targets = """
            SELECT registered_as AS cin FROM warehouse.dim_lei
            WHERE regexp_full_match(registered_as, ?)
        """
        if has_refs:
            targets += """
                UNION SELECT identifier_value FROM warehouse.bridge_lei_registry_reference
                WHERE authority_id = 'RA000394' AND identifier_type = 'CIN'
            """
        rows = con.execute(f"""
            SELECT DISTINCT target.cin FROM ({targets}) target
            ANTI JOIN warehouse.dim_company c ON c.cin = target.cin AND c.is_current
            ORDER BY target.cin
        """, [CIN_RE.pattern]).fetchall()
    return [cin for (cin,) in rows]


def recover_mca_cins(base_dir: Path, db_path: Path, limit: int | None = None) -> dict[str, int | str]:
    """Fetch exact matches one at a time and resume from saved successful responses."""
    return recover_mca_identifiers(base_dir, unmatched_cins(db_path), limit)


def unmatched_llps_with_tax(db_path: Path) -> list[str]:
    """Prioritize independently resolving LLPs that already carry tax identity evidence."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        rows = con.execute("""
            SELECT r.identifier_value, bool_or(t.identifier_type = 'GSTIN') AS has_gstin
            FROM warehouse.bridge_lei_registry_reference r
            JOIN warehouse.bridge_lei_registry_reference t USING (lei)
            ANTI JOIN warehouse.dim_llp p ON p.llpin = r.identifier_value
            WHERE r.authority_id = 'RA000394' AND r.identifier_type = 'LLPIN'
              AND substr(t.pan_value, 4, 1) = 'F'
              AND (t.identifier_type IN ('PAN', 'IEC') OR
                   (t.identifier_type = 'GSTIN' AND t.gstin_checksum_valid))
            GROUP BY r.identifier_value
            ORDER BY has_gstin DESC, r.identifier_value
        """).fetchall()
    return [llpin for llpin, _ in rows]


def recover_mca_identifiers(
    base_dir: Path, targets: list[str], limit: int | None = None, *, progress: bool = False
) -> dict[str, int | str]:
    """Fetch either CIN or LLPIN, validating each response and skipping saved requests."""
    targets = list(dict.fromkeys(targets))
    if any(not (CIN_RE.fullmatch(value) or LLPIN_RE.fullmatch(value)) for value in targets):
        raise ValueError("MCA exact lookup requires normalized CIN or LLPIN values")
    root = base_dir / "data" / "raw" / "mca_company_exact"
    saved = {
        path.stem.removeprefix("cin_")
        for path in root.glob("*/cin_*.json")
        if path.with_name(f"{path.name}.meta.json").exists()
    }
    pending = [cin for cin in targets if cin not in saved][:limit]
    summary = {
        "candidates": len(targets),
        "already_checked": sum(cin in saved for cin in targets),
        "found": 0,
        "absent": 0,
        "stop_reason": "",
    }
    if not pending:
        return summary

    key = os.environ.get("DATA_GOV_IN_API_KEY") or DEFAULT_SAMPLE_KEY
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with PoliteHttpClient(timeout_s=12, max_retries=2, min_delay_per_host_s=1.5) as client:
        verdict = check_robots(MCA_API_URL, client=client)
        if not verdict.allowed:
            summary["stop_reason"] = f"Robots policy check did not allow the API ({verdict.reason})"
            return summary
        for cin in pending:
            params = {"format": "json", "limit": 2, "filters[CIN]": cin}
            try:
                response = client.get(MCA_API_URL, params={**params, "api-key": key})
            except httpx.RequestError as exc:
                summary["stop_reason"] = f"Request failed ({type(exc).__name__})"
                break
            if response.status_code != 200:
                summary["stop_reason"] = f"HTTP {response.status_code}"
                break
            try:
                payload = json.loads(response.text)
                records = payload.get("records")
                valid = (payload.get("status") == "ok"
                         and isinstance(records, list)
                         and len(records) <= 1
                         and int(payload.get("total", -1)) == len(records)
                         and all(isinstance(record, dict) and record.get("CIN") == cin for record in records))
            except (ValueError, TypeError, AttributeError):
                valid = False
            if not valid:
                summary["stop_reason"] = "Unexpected exact-CIN response"
                break
            write_raw_payload(
                base_dir=base_dir,
                source="mca_company_exact",
                filename=f"cin_{cin}.json",
                payload=response.content,
                source_url=f"{MCA_API_URL}?{urlencode(params)}",
                http_status=response.status_code,
                source_version=str(payload.get("updated", "unknown")),
                date_str=date,
            )
            summary["found" if records else "absent"] += 1
            if progress and (summary["found"] + summary["absent"]) % 50 == 0:
                print(f"MCA exact checks: {summary['found']} found, {summary['absent']} absent", flush=True)
    return summary


REGISTRY_REPOSITORY = "https://huggingface.co/datasets/companies-directory/india-companies-official"
REGISTRY_REVISION = "ccc0be439c3dd2631babe4a25efdd6c86833aebb"
REGISTRY_SNAPSHOT = "2026-10-18"
REGISTRY_URL = f"{REGISTRY_REPOSITORY}/resolve/{REGISTRY_REVISION}/in-companies-official.csv.gz"
REGISTRY_SHA256 = "8f89d4f6365ee3443fa18135902b08d2bdc27400d042602063363843c2c134d1"


def match_registry_export(base_dir: Path, db_path: Path, export_path: Path) -> dict[str, int]:
    """Keep exact matches from the Companies.Directory compilation of MCA OGD data."""
    candidates = set(unmatched_cins(db_path))
    matched: dict[str, dict[str, str]] = {}
    conflicts = set()
    with export_path.open("rb") as source:
        source_hash = hashlib.file_digest(source, "sha256").hexdigest()
        if source_hash != REGISTRY_SHA256:
            raise ValueError("The export does not match the pinned Companies.Directory release")
        source.seek(0)
        with gzip.open(source, "rt", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            fields = {"reg_number_raw", "source_id", "legal_name_norm", "status", "addr_region", "addr_country"}
            if not fields.issubset(reader.fieldnames or []):
                raise ValueError("The registry export is missing required columns")
            for row in reader:
                cin = row["reg_number_raw"].strip().upper()
                if cin not in candidates or row["source_id"] != "ww-in" or row["addr_country"] != "IN":
                    continue
                if cin in matched and row != matched[cin]:
                    conflicts.add(cin)
                matched[cin] = row
    resolved = [matched[cin] for cin in sorted(matched.keys() - conflicts)]
    counts = {
        "candidates": len(candidates),
        "matched": len(resolved),
        "conflicting": len(conflicts),
        "absent": len(candidates - matched.keys()),
    }
    scope_hash = hashlib.sha256("\n".join(sorted(candidates)).encode()).hexdigest()
    write_raw_payload(
        base_dir=base_dir,
        source="mca_company_mirror",
        filename=f"matches_{source_hash[:12]}_{scope_hash[:12]}.json",
        payload=json.dumps({
            "source_export_sha256": source_hash,
            "license": "CC BY 4.0 compilation by Companies.Directory, MCA source published via OGD under GODL India",
            **counts,
            "records": resolved,
        }).encode(),
        source_url=REGISTRY_URL,
        http_status=200,
        source_version=REGISTRY_SNAPSHOT,
        date_str=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("warehouse/zintrl.duckdb"))
    parser.add_argument("--limit", type=int, help="Maximum requests for this run")
    parser.add_argument("--registry-export", type=Path, help="Local gzip CSV from the pinned Companies.Directory snapshot")
    parser.add_argument("--llp-with-tax", action="store_true",
                        help="Look up unmatched LLPINs with tax references in the warehouse")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    if args.registry_export:
        print(json.dumps(match_registry_export(Path.cwd(), args.database, args.registry_export), indent=2))
    elif args.llp_with_tax:
        print(json.dumps(recover_mca_identifiers(
            Path.cwd(), unmatched_llps_with_tax(args.database), args.limit, progress=True
        ), indent=2))
    else:
        print(json.dumps(recover_mca_cins(Path.cwd(), args.database, args.limit), indent=2))
