"""Download the MCA-authority slice of GLEIF in resumable date partitions."""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.ingest.gleif_ingest import ingest_gleif_india
from src.ingest.http_client import HostRateLimiter, PoliteHttpClient
from src.ingest.robots_checker import check_robots

API_URL = "https://api.gleif.org/api/v1/lei-records"
MAX_SLICE_SIZE = 9500


def verify_full_mca_landing(base_dir: Path, run_date: str) -> dict:
    """Verify page integrity, partition totals, date coverage and LEI uniqueness."""
    root = base_dir / "data" / "raw" / "gleif_lei_mca"
    plan = json.loads((root / f"_full_plan_{run_date}.json").read_text())
    seen: set[str] = set()
    duplicates = set()
    midnight_boundaries = set()
    errors = []
    landed = 0
    for item in plan["slices"]:
        start = date.fromisoformat(item["start"])
        end = date.fromisoformat(item["end"])
        directory = root / f"{run_date}_{start}_{end}"
        checkpoint = directory / "_checkpoint.json"
        state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
        if not state.get("completed"):
            errors.append(f"{start}..{end}: incomplete checkpoint")
        rows = 0
        for page in sorted(directory.glob("gleif_in_page_*.json")):
            if page.name.endswith(".meta.json"):
                continue
            payload = page.read_bytes()
            metadata_file = page.with_name(f"{page.name}.meta.json")
            metadata = json.loads(metadata_file.read_text()) if metadata_file.exists() else {}
            if hashlib.sha256(payload).hexdigest() != metadata.get("checksum_sha256"):
                errors.append(f"{page}: missing or mismatched source checksum")
            for record in json.loads(payload)["data"]:
                rows += 1
                attributes = record["attributes"]
                stamp = datetime.fromisoformat(attributes["registration"]["initialRegistrationDate"].replace("Z", "+00:00"))
                registration_date = stamp.date()
                authority = attributes["entity"]["registeredAt"]["id"]
                country = attributes["entity"]["legalAddress"]["country"]
                at_upper_midnight = stamp == datetime.combine(end, datetime.min.time(), tzinfo=timezone.utc)
                if at_upper_midnight:
                    midnight_boundaries.add(record["id"])
                if (not start <= registration_date < end and not at_upper_midnight) or authority != "RA000394" or country != "IN":
                    errors.append(f"{record['id']}: outside the requested slice")
                if record["id"] in seen:
                    duplicates.add(record["id"])
                seen.add(record["id"])
        if rows != state.get("fetched_records") or rows != state.get("total_available"):
            errors.append(f"{start}..{end}: {rows} on disk, checkpoint {state.get('fetched_records')}, "
                          f"API total {state.get('total_available')}")
        landed += rows
    unexpected_duplicates = duplicates - midnight_boundaries
    if unexpected_duplicates:
        errors.append(f"{len(unexpected_duplicates)} duplicates outside shared midnight boundaries")
    return {
        "initial_reported_total": plan["reported_total"],
        "planned_count": sum(item["expected"] for item in plan["slices"]),
        "landed_rows": landed,
        "unique_leis": len(seen),
        "duplicate_leis": len(duplicates),
        "midnight_boundary_duplicates": len(duplicates & midnight_boundaries),
        "duplicate_examples": sorted(duplicates)[:10],
        "errors": errors,
    }


def plan_slices(client: PoliteHttpClient, start: date, end: date) -> list[dict]:
    """Bisect date ranges at shared midnights; the loader deduplicates boundary records."""
    if start >= end:
        return []
    params = {
        "filter[entity.legalAddress.country]": "IN",
        "filter[entity.registeredAt]": "RA000394",
        "filter[registration.initialRegistrationDate]": f"{start}..{end}",
        "page[size]": 1,
    }
    response = client.get(API_URL, params=params)
    if response.status_code != 200:
        raise RuntimeError(f"GLEIF count query returned HTTP {response.status_code}")
    count = int(json.loads(response.text)["meta"]["pagination"]["total"])
    if count <= MAX_SLICE_SIZE:
        return [{"start": str(start), "end": str(end), "expected": count}] if count else []
    if end - start == timedelta(days=1):
        raise RuntimeError(f"GLEIF single-day slice {start} exceeds the query limit")
    middle = start + (end - start) // 2
    return plan_slices(client, start, middle) + plan_slices(client, middle, end)


def download_full_mca_slice(base_dir: Path, run_date: str, workers: int = 3) -> dict:
    root = base_dir / "data" / "raw" / "gleif_lei_mca"
    root.mkdir(parents=True, exist_ok=True)
    plan_path = root / f"_full_plan_{run_date}.json"
    if plan_path.exists():
        plan = json.loads(plan_path.read_text())
        if "end_exclusive" not in plan:
            # Repair an older inclusive-end plan while reusing its landed pages.
            end_exclusive = date.fromisoformat(plan["end"]) + timedelta(days=1)
            next_uncovered = date.fromisoformat(plan["start"])
            gaps = []
            with PoliteHttpClient(timeout_s=20, min_delay_per_host_s=0.5, max_retries=2) as client:
                if not check_robots(API_URL, client=client).allowed:
                    raise RuntimeError("GLEIF API is not allowed by the robots policy check")
                for item in sorted(plan["slices"], key=lambda item: item["start"]):
                    start = date.fromisoformat(item["start"])
                    if next_uncovered < start:
                        gaps.extend(plan_slices(client, next_uncovered, start))
                    next_uncovered = date.fromisoformat(item["end"])
                if next_uncovered < end_exclusive:
                    gaps.extend(plan_slices(client, next_uncovered, end_exclusive))
            plan["slices"].extend(gaps)
            plan["end_exclusive"] = str(end_exclusive)
            plan_path.write_text(json.dumps(plan, indent=2))
    else:
        with PoliteHttpClient(timeout_s=20, min_delay_per_host_s=0.5, max_retries=2) as client:
            if not check_robots(API_URL, client=client).allowed:
                raise RuntimeError("GLEIF API is not allowed by the robots policy check")
            response = client.get(API_URL, params={
                "filter[entity.legalAddress.country]": "IN",
                "filter[entity.registeredAt]": "RA000394",
                "page[size]": 1,
                "sort": "registration.initialRegistrationDate",
            })
            if response.status_code != 200:
                raise RuntimeError(f"GLEIF initial count returned HTTP {response.status_code}")
            payload = json.loads(response.text)
            first = date.fromisoformat(payload["data"][0]["attributes"]["registration"]["initialRegistrationDate"][:10])
            last = date.fromisoformat(run_date)
            end_exclusive = last + timedelta(days=1)
            reported_total = int(payload["meta"]["pagination"]["total"])
            slices = []
            for year in range(first.year, last.year + 1):
                start = max(first, date(year, 1, 1))
                end = min(end_exclusive, date(year + 1, 1, 1))
                slices.extend(plan_slices(client, start, end))
            plan = {
                "reported_total": reported_total,
                "start": str(first),
                "end_exclusive": str(end_exclusive),
                "slices": slices,
            }
            plan_path.write_text(json.dumps(plan, indent=2))
    expected = sum(item["expected"] for item in plan["slices"])
    print(f"Planned {len(plan['slices'])} date slices totaling {expected:,} records; "
          f"unfiltered count {plan['reported_total']:,}", flush=True)

    fetched = 0
    failures = []
    limiter = HostRateLimiter()

    def fetch_slice(item: dict) -> tuple[str, dict]:
        dates = f"{item['start']}..{item['end']}"
        result = ingest_gleif_india(
            base_dir, registered_at_mca=True, registration_dates=dates,
            date_str=run_date, max_consecutive_errors=2, rate_limiter=limiter,
        )
        return dates, result

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(fetch_slice, item): item for item in plan["slices"]}
        for index, future in enumerate(as_completed(futures), 1):
            try:
                dates, result = future.result()
            except Exception as exc:
                failures.append(f"{futures[future]['start']}: {exc}")
                continue
            fetched += result["fetched_records"]
            print(f"[{index}/{len(plan['slices'])}] {dates}: {result['fetched_records']:,}; "
                  f"cumulative {fetched:,}/{expected:,} ({result['status']})", flush=True)
            if result["status"] not in {"completed", "already_completed"}:
                failures.append(f"{dates}: {result.get('stopped_reason')}")
            elif result["fetched_records"] != result["total_available_in_api"]:
                failures.append(f"{dates}: count changed during download")
    if failures:
        raise RuntimeError("Unfinished slices: " + "; ".join(failures))
    return {"initial_reported_total": plan["reported_total"], "planned_total": expected,
            "downloaded_rows": fetched, "date_slices": len(plan["slices"]), "plan": str(plan_path)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-date", default=datetime.now(timezone.utc).date().isoformat(),
                        help="Reuse a previous date to resume its existing plan")
    parser.add_argument("--workers", type=int, default=3,
                        help="Concurrent slices sharing a single per-host request limit")
    parser.add_argument("--verify-only", action="store_true", help="Verify an existing landing without network calls")
    args = parser.parse_args()
    date.fromisoformat(args.run_date)
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.verify_only:
        result = verify_full_mca_landing(Path.cwd(), args.run_date)
    else:
        result = download_full_mca_slice(Path.cwd(), args.run_date, args.workers)
    print(json.dumps(result, indent=2))
