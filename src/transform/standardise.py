"""Cleaning and standardisation transforms for IFSC, MCA, GST/HSN, and State Reference."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.validate.schema_drift import check_schema_drift
from src.validate.validators import CIN_RE, GSTIN_RE, IFSC_RE, LLPIN_RE, PAN_RE, parse_cin, parse_gstin

PINCODE_RE = re.compile(r"\b([1-8][0-9]{5})\b")
MULTI_SPACE_RE = re.compile(r"\s+")

# Authoritative Indian State/UT Master: (gst_state_code, iso_mca_code, canonical_name)
STATE_MASTER: list[tuple[str, str, str]] = [
    ("01", "JK", "JAMMU AND KASHMIR"),
    ("02", "HP", "HIMACHAL PRADESH"),
    ("03", "PB", "PUNJAB"),
    ("04", "CH", "CHANDIGARH"),
    ("05", "UK", "UTTARAKHAND"),
    ("06", "HR", "HARYANA"),
    ("07", "DL", "DELHI"),
    ("08", "RJ", "RAJASTHAN"),
    ("09", "UP", "UTTAR PRADESH"),
    ("10", "BR", "BIHAR"),
    ("11", "SK", "SIKKIM"),
    ("12", "AR", "ARUNACHAL PRADESH"),
    ("13", "NL", "NAGALAND"),
    ("14", "MN", "MANIPUR"),
    ("15", "MZ", "MIZORAM"),
    ("16", "TR", "TRIPURA"),
    ("17", "ML", "MEGHALAYA"),
    ("18", "AS", "ASSAM"),
    ("19", "WB", "WEST BENGAL"),
    ("20", "JH", "JHARKHAND"),
    ("21", "OD", "ODISHA"),
    ("22", "CG", "CHHATTISGARH"),
    ("23", "MP", "MADHYA PRADESH"),
    ("24", "GJ", "GUJARAT"),
    ("26", "DN", "DADRA AND NAGAR HAVELI AND DAMAN AND DIU"),
    ("27", "MH", "MAHARASHTRA"),
    ("29", "KA", "KARNATAKA"),
    ("30", "GA", "GOA"),
    ("31", "LD", "LAKSHADWEEP"),
    ("32", "KL", "KERALA"),
    ("33", "TN", "TAMIL NADU"),
    ("34", "PY", "PUDUCHERRY"),
    ("35", "AN", "ANDAMAN AND NICOBAR ISLANDS"),
    ("36", "TG", "TELANGANA"),
    ("37", "AP", "ANDHRA PRADESH"),
    ("38", "LA", "LADAKH"),
]

STATE_ALIAS_TO_CANONICAL: dict[str, str] = {
    name: name for _, _, name in STATE_MASTER
}
STATE_ALIAS_TO_CANONICAL.update({
    "ORISSA": "ODISHA",
    "UTTARANCHAL": "UTTARAKHAND",
    "PONDICHERRY": "PUDUCHERRY",
    "NCT OF DELHI": "DELHI",
    "NEW DELHI": "DELHI",
    "DAMAN AND DIU": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DADRA AND NAGAR HAVELI": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "DADRA & NAGAR HAVELI": "DADRA AND NAGAR HAVELI AND DAMAN AND DIU",
    "ANDAMAN & NICOBAR ISLANDS": "ANDAMAN AND NICOBAR ISLANDS",
    "ANDAMAN AND NICOBAR": "ANDAMAN AND NICOBAR ISLANDS",
    "JAMMU & KASHMIR": "JAMMU AND KASHMIR",
    "CHATTISGARH": "CHHATTISGARH",
    "TELENGANA": "TELANGANA",
})
ISO_TO_CANONICAL: dict[str, str] = {iso: name for _, iso, name in STATE_MASTER}
ISO_TO_CANONICAL["OR"] = "ODISHA"
ISO_TO_CANONICAL["TS"] = "TELANGANA"
ISO_TO_CANONICAL["UA"] = "UTTARAKHAND"


def normalise_text(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = MULTI_SPACE_RE.sub(" ", str(val).strip())
    return s if s and s.upper() not in {"NA", "NULL", "NONE", "NAN"} else None


def normalise_state(raw_state: Any, iso_hint: str | None = None) -> str | None:
    s = normalise_text(raw_state)
    if s:
        up = s.upper().replace("&", "AND")
        up = MULTI_SPACE_RE.sub(" ", up)
        if up in STATE_ALIAS_TO_CANONICAL:
            return STATE_ALIAS_TO_CANONICAL[up]
    if iso_hint:
        code = iso_hint.strip().upper().replace("IN-", "")
        if code in ISO_TO_CANONICAL:
            return ISO_TO_CANONICAL[code]
    return s.upper() if s else None


def extract_pincode(address: Any) -> str | None:
    if not isinstance(address, str) or not address:
        return None
    matches = PINCODE_RE.findall(address)
    return matches[-1] if matches else None


def normalise_status(status: Any) -> str:
    s = normalise_text(status)
    if not s:
        return "UNKNOWN"
    return s.upper().replace(" ", "_")


def build_state_dim_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "gst_state_code": gst_code,
                "iso_state_code": iso_code,
                "state_name": name,
            }
            for gst_code, iso_code, name in STATE_MASTER
        ]
    )


def transform_ifsc(raw_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean, validate, enrich (via banks.json), and deduplicate RBI IFSC master."""
    ifsc_path = raw_dir / "IFSC.csv"
    banks_path = raw_dir / "banks.json"
    meta_path = raw_dir / "IFSC.csv.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    banks_map: dict[str, str] = {}
    if banks_path.exists():
        banks_raw = json.loads(banks_path.read_text(encoding="utf-8"))
        for code, info in banks_raw.items():
            if isinstance(info, dict) and info.get("name"):
                banks_map[code.upper()] = info["name"]
            elif isinstance(info, str):
                banks_map[code.upper()] = info

    df = pd.read_csv(ifsc_path, dtype=str, keep_default_na=True)
    drift = check_schema_drift(
        "rbi_ifsc",
        {"BANK", "IFSC", "BRANCH", "CENTRE", "DISTRICT", "STATE", "ADDRESS", "IMPS", "RTGS", "CITY", "ISO3166", "NEFT", "MICR", "UPI"},
        df.columns,
    )
    if drift.has_breaking_drift:
        raise ValueError(f"Breaking schema drift in IFSC.csv: missing {drift.missing_columns}")

    raw_rows = len(df)
    df["ifsc"] = df["IFSC"].astype(str).str.strip().str.upper()
    df["ifsc_valid"] = df["ifsc"].apply(lambda x: bool(IFSC_RE.match(x)))
    invalid_ifsc_count = int((~df["ifsc_valid"]).sum())
    df = df[df["ifsc_valid"]].copy()

    dup_count = int(df.duplicated(subset=["ifsc"]).sum())
    df = df.drop_duplicates(subset=["ifsc"], keep="first").copy()

    df["bank_code"] = df["ifsc"].str[:4]
    df["bank_name"] = df.apply(
        lambda r: normalise_text(r["BANK"]) or banks_map.get(r["bank_code"]),
        axis=1,
    )
    df["branch_name"] = df["BRANCH"].apply(normalise_text)
    df["address"] = df["ADDRESS"].apply(normalise_text)
    df["city"] = df["CITY"].apply(normalise_text)
    df["district"] = df["DISTRICT"].apply(normalise_text)
    df["state_name"] = df.apply(
        lambda r: normalise_state(r["STATE"], normalise_text(r.get("ISO3166"))),
        axis=1,
    )
    df["pincode"] = df["address"].apply(extract_pincode)
    df["micr"] = df["MICR"].apply(
        lambda v: normalise_text(v).split(".")[0] if normalise_text(v) else None
    )

    for flag in ("NEFT", "RTGS", "IMPS", "UPI"):
        df[flag.lower()] = df[flag].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})

    df["source"] = "rbi_ifsc_razorpay"
    df["ingested_at"] = meta["fetched_at"]
    df["source_version"] = meta["source_version"]

    out_cols = [
        "ifsc", "bank_code", "bank_name", "branch_name", "address",
        "city", "district", "state_name", "pincode", "micr",
        "neft", "rtgs", "imps", "upi",
        "source", "ingested_at", "source_version",
    ]
    out_df = df[out_cols].reset_index(drop=True)
    metrics = {
        "source": "rbi_ifsc",
        "raw_rows": raw_rows,
        "clean_rows": len(out_df),
        "invalid_ifsc_dropped": invalid_ifsc_count,
        "duplicates_dropped": dup_count,
        "null_rate_bank_name": round(float(out_df["bank_name"].isna().mean()), 4),
        "null_rate_pincode": round(float(out_df["pincode"].isna().mean()), 4),
        "null_rate_state_name": round(float(out_df["state_name"].isna().mean()), 4),
    }
    return out_df, metrics


def transform_mca(raw_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return the company-only MCA transform for existing callers."""
    companies, _, metrics = transform_mca_entities(raw_dir)
    return companies, metrics


def transform_mca_entities(
    raw_dir: Path,
    exact_dirs: tuple[Path, ...] = (),
    mirror_dirs: tuple[Path, ...] = (),
    llp_bulk_dirs: tuple[Path, ...] = (),
    llp_targets: set[str] | None = None,
    lookup_checkpoints: list[dict] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean MCA companies and LLPs at their respective identifier grains."""
    records: list[dict[str, Any]] = []
    meta_latest: dict[str, Any] = {}
    for page_file in sorted(raw_dir.glob("mca_page_*.json")):
        payload = json.loads(page_file.read_text(encoding="utf-8"))
        meta_file = raw_dir / f"{page_file.name}.meta.json"
        if meta_file.exists():
            meta_latest = json.loads(meta_file.read_text(encoding="utf-8"))
        records.extend(payload.get("records", []))

    if not records:
        raise ValueError(f"No MCA records found in {raw_dir}")

    supplemental_records: dict[str, dict[str, Any]] = {}
    supplemental_metadata: dict[str, dict[str, Any]] = {}
    mirror_cins = set()
    for directory in mirror_dirs:
        for page in sorted(directory.glob("matches_*.json")):
            if page.name.endswith(".meta.json"):
                continue
            meta_file = page.with_name(f"{page.name}.meta.json")
            if not meta_file.exists():
                continue
            metadata = json.loads(meta_file.read_text(encoding="utf-8"))
            payload = json.loads(page.read_text(encoding="utf-8"))
            for record in payload["records"]:
                cin = record["reg_number_raw"].strip().upper()
                mirror_cins.add(cin)
                supplemental_records[cin] = {
                    "CIN": cin,
                    "CompanyName": record["legal_name_norm"],
                    "CompanyStatus": record["status"],
                    "CompanyStateCode": record["addr_region"],
                }
                supplemental_metadata[cin] = metadata

    bulk_llpins = set()
    for directory in llp_bulk_dirs:
        for page in sorted(directory.glob("mca_page_*.json")):
            if page.name.endswith(".meta.json"):
                continue
            meta_file = page.with_name(f"{page.name}.meta.json")
            if not meta_file.exists():
                continue
            metadata = json.loads(meta_file.read_text(encoding="utf-8"))
            payload = json.loads(page.read_text(encoding="utf-8"))
            for record in payload.get("records", []):
                llpin = (normalise_text(record.get("CIN")) or "").upper()
                if llp_targets is None or llpin not in llp_targets:
                    continue
                bulk_llpins.add(llpin)
                supplemental_records[llpin] = record
                supplemental_metadata[llpin] = metadata

    exact_cins = set()
    for directory in exact_dirs:
        for page in sorted(directory.glob("cin_*.json")):
            if page.name.endswith(".meta.json"):
                continue
            meta_file = page.with_name(f"{page.name}.meta.json")
            if not meta_file.exists():
                continue
            payload = json.loads(page.read_text(encoding="utf-8"))
            for record in payload.get("records", []):
                cin = record["CIN"]
                if cin == page.stem.removeprefix("cin_"):
                    exact_cins.add(cin)
                    supplemental_records[cin] = record
                    supplemental_metadata[cin] = json.loads(meta_file.read_text(encoding="utf-8"))
    for checkpoint in lookup_checkpoints or []:
        for record in checkpoint.get("records", []):
            identifier = record["CIN"]
            if identifier != checkpoint["identifier"]:
                raise ValueError("MCA checkpoint identifier mismatch")
            supplemental_records[identifier] = record
            supplemental_metadata[identifier] = checkpoint
    record_metadata = [meta_latest] * len(records)
    records.extend(supplemental_records.values())
    record_metadata.extend(supplemental_metadata[cin] for cin in supplemental_records)

    df = pd.DataFrame(records)
    drift = check_schema_drift(
        "mca_company",
        {"CIN", "CompanyName", "CompanyStatus", "CompanyROCcode", "Registered_Office_Address", "CompanyStateCode"},
        df.columns,
    )
    if drift.has_breaking_drift:
        raise ValueError(f"Breaking schema drift in MCA JSON: missing {drift.missing_columns}")

    raw_rows = len(df)
    company_rows: list[dict[str, Any]] = []
    llp_rows: list[dict[str, Any]] = []
    invalid_cin_count = 0
    ingested_at = meta_latest.get("fetched_at", datetime.now(timezone.utc).isoformat())
    source_version = str(meta_latest.get("source_version", "unknown"))

    def to_float(v: Any) -> float | None:
        s = normalise_text(v)
        if not s:
            return None
        try:
            return float(s)
        except ValueError:
            return None

    for (_, row), metadata in zip(df.iterrows(), record_metadata, strict=True):
        identifier = (normalise_text(row.get("CIN")) or "").upper()
        is_llp = LLPIN_RE.fullmatch(identifier) is not None
        try:
            parsed = None if is_llp else parse_cin(identifier)
        except ValueError:
            invalid_cin_count += 1
            continue

        addr = normalise_text(row.get("Registered_Office_Address"))
        state_name = normalise_state(row.get("CompanyStateCode"), iso_hint=parsed.state_code if parsed else None)
        office = {
            "roc_code": normalise_text(row.get("CompanyROCcode")),
            "registration_date": normalise_text(row.get("CompanyRegistrationdate_date")),
            "registered_address": addr,
            "state_name": state_name,
            "pincode": extract_pincode(addr),
            "source": ("mca_company_datagovin_via_companies_directory"
                       if metadata.get("source") == "mca_company_mirror" else "mca_company_datagovin"),
            "ingested_at": metadata.get("fetched_at", ingested_at),
            "source_version": str(metadata.get("source_version", source_version)),
        }
        if parsed is None:
            llp_rows.append({
                "llpin": identifier,
                "llp_name": normalise_text(row.get("CompanyName")),
                "llp_status": normalise_status(row.get("CompanyStatus")),
                **office,
            })
            continue

        company_rows.append({
            "cin": parsed.cin,
            "company_name": normalise_text(row.get("CompanyName")),
            "company_status": normalise_status(row.get("CompanyStatus")),
            "listing_status": normalise_text(row.get("Listingstatus")) or ("Listed" if parsed.listing_status == "L" else "Unlisted"),
            "cin_listing_flag": parsed.listing_status,
            "industry_code": parsed.industry_code,
            "cin_state_code": parsed.state_code,
            "incorporation_year": parsed.incorporation_year,
            "ownership_type": parsed.ownership_type,
            "registration_number": parsed.registration_number,
            "company_category": normalise_text(row.get("CompanyCategory")),
            "company_class": normalise_text(row.get("CompanyClass")),
            "industrial_classification": normalise_text(row.get("CompanyIndustrialClassification")),
            "authorized_capital": to_float(row.get("AuthorizedCapital")),
            "paidup_capital": to_float(row.get("PaidupCapital")),
            **office,
        })

    company_columns = [
        "cin", "company_name", "company_status", "listing_status", "cin_listing_flag", "industry_code",
        "cin_state_code", "incorporation_year", "ownership_type", "registration_number", "roc_code",
        "company_category", "company_class", "industrial_classification", "authorized_capital", "paidup_capital",
        "registration_date", "registered_address", "state_name", "pincode", "source", "ingested_at", "source_version",
    ]
    llp_columns = [
        "llpin", "llp_name", "llp_status", "roc_code", "registration_date", "registered_address",
        "state_name", "pincode", "source", "ingested_at", "source_version",
    ]
    def prefer_official(rows, columns, key):
        frame = pd.DataFrame(rows, columns=columns)
        frame["source_type"] = frame["source"].map({
            "mca_company_datagovin": "direct_official",
            "mca_company_datagovin_via_companies_directory": "bulk_copy",
        })
        return (frame.sort_values(["source_type", "ingested_at"], ascending=[False, False], kind="stable")
                .drop_duplicates(key, ignore_index=True))

    out_df = prefer_official(company_rows, company_columns, "cin")
    llp_df = prefer_official(llp_rows, llp_columns, "llpin")

    metrics = {
        "source": "mca_company",
        "raw_rows": raw_rows,
        "clean_rows": len(out_df),
        "invalid_cin_dropped": invalid_cin_count + len(llp_rows),
        "invalid_identifier_dropped": invalid_cin_count,
        "duplicates_dropped": len(company_rows) - len(out_df),
        "llp_rows": len(llp_df),
        "llp_duplicates_dropped": len(llp_rows) - len(llp_df),
        "exact_lookup_rows": len(exact_cins),
        "registry_mirror_rows": len(mirror_cins - exact_cins),
        "llp_bulk_match_rows": len(bulk_llpins - exact_cins),
        "null_rate_pincode": round(float(out_df["pincode"].isna().mean()), 4) if len(out_df) else None,
        "null_rate_state_name": round(float(out_df["state_name"].isna().mean()), 4) if len(out_df) else None,
    }
    return out_df, llp_df, metrics


def transform_gst_hsn_sac(raw_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean and unify CBIC-derived HSN and SAC tariff codes."""
    hsn_path = raw_dir / "hsn.csv"
    sac_path = raw_dir / "sac.csv"
    meta = json.loads((raw_dir / "hsn.csv.meta.json").read_text(encoding="utf-8"))

    hsn_df = pd.read_csv(hsn_path, dtype=str)
    sac_df = pd.read_csv(sac_path, dtype=str)

    hsn_clean = pd.DataFrame({
        "tariff_code": hsn_df["code"].astype(str).str.strip().str.zfill(4),
        "code_type": "HSN",
        "description": hsn_df["description"].apply(normalise_text),
        "chapter_or_group": hsn_df["chapter"].apply(normalise_text),
    })
    sac_clean = pd.DataFrame({
        "tariff_code": sac_df["code"].astype(str).str.strip(),
        "code_type": "SAC",
        "description": sac_df["description"].apply(normalise_text),
        "chapter_or_group": sac_df.get("category", pd.Series([None] * len(sac_df))).apply(normalise_text),
    })

    combined = pd.concat([hsn_clean, sac_clean], ignore_index=True)
    raw_rows = len(combined)
    dup_count = int(combined.duplicated(subset=["code_type", "tariff_code"]).sum())
    combined = combined.drop_duplicates(subset=["code_type", "tariff_code"], keep="first").reset_index(drop=True)
    combined["source"] = "cbic_hsn_sac_mirror"
    combined["ingested_at"] = meta["fetched_at"]
    combined["source_version"] = meta["source_version"]

    metrics = {
        "source": "gst_hsn_sac",
        "raw_rows": raw_rows,
        "clean_rows": len(combined),
        "duplicates_dropped": dup_count,
        "null_rate_description": round(float(combined["description"].isna().mean()), 4),
    }
    return combined, metrics


def build_validated_gstin_fixture_df() -> pd.DataFrame:
    """Validate synthetic/reference GSTINs using mod-36 checksum & structural parser.

    Note: Live per-GSTIN lookup on services.gst.gov.in is captcha-gated and not scraped.
    This table demonstrates GSTIN structural parsing & checksum validation linked to dim_state.
    """
    from src.validate.validators import compute_gstin_checksum

    # Construct valid-checksum reference GSTINs aligned with states in our MCA/IFSC data
    prefixes = [
        ("24AABCE1234F1Z", "EMSGLOB TECHNOLOGIES PRIVATE LIMITED (TEST FIXTURE)", "ACTIVE"),
        ("27AAACS1234A1Z", "SAMPLE MAHARASHTRA ENTITY (TEST FIXTURE)", "ACTIVE"),
        ("07AAACZ9999B1Z", "SAMPLE DELHI ENTITY (TEST FIXTURE)", "CANCELLED"),
        ("29AABCK5678C1Z", "SAMPLE KARNATAKA ENTITY (TEST FIXTURE)", "ACTIVE"),
    ]
    now_iso = datetime.now(timezone.utc).isoformat()
    rows = []
    for p14, trade_name, status in prefixes:
        gstin = p14 + compute_gstin_checksum(p14)
        parsed = parse_gstin(gstin)
        rows.append({
            "gstin": parsed.gstin,
            "gst_state_code": parsed.state_code,
            "pan_segment": parsed.pan_segment,
            "entity_number": parsed.entity_number,
            "checksum_char": parsed.checksum_char,
            "checksum_valid": parsed.checksum_valid,
            "legal_name": trade_name,
            "registration_status": status,
            "source": "gstin_validator_fixture",
            "ingested_at": now_iso,
            "source_version": "fixture-v1",
        })
    return pd.DataFrame(rows)


def transform_gleif_lei(
    raw_dir: Path, additional_dirs: tuple[Path, ...] = ()
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean and standardise Indian LEI records from official GLEIF API JSON."""
    entities, _, metrics = transform_gleif_entities(raw_dir, additional_dirs)
    return entities, metrics


def transform_gleif_entities(
    raw_dir: Path, additional_dirs: tuple[Path, ...] = ()
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Read one raw page at a time and keep the newest projected record for each LEI."""
    latest: dict[str, tuple[tuple[str, str], dict, list[dict]]] = {}
    raw_rows = 0
    for directory in (raw_dir, *additional_dirs):
        for page_file in sorted(directory.glob("gleif_in_page_*.json")):
            if page_file.name.endswith(".meta.json"):
                continue
            payload = json.loads(page_file.read_text(encoding="utf-8"))
            meta_file = directory / f"{page_file.name}.meta.json"
            metadata = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
            ingested_at = metadata.get("fetched_at", datetime.now(timezone.utc).isoformat())
            source_version = str(metadata.get("source_version", "gleif-v1"))
            artifact = f"{directory.parent.name}/{directory.name}/{page_file.name}"
            for rec in payload.get("data", []):
                raw_rows += 1
                attrs = rec.get("attributes", {})
                ent = attrs.get("entity", {})
                registration = attrs.get("registration") or {}
                lei = str(rec["id"]).strip().upper()
                priority = (registration.get("lastUpdateDate") or "", ingested_at)
                if lei in latest and priority < latest[lei][0]:
                    continue
                addr = ent.get("legalAddress") or {}
                reg_at = ent.get("registeredAt") or {}
                pin_raw = normalise_text(addr.get("postalCode"))
                reg_as = normalise_text(ent.get("registeredAs"))
                entity = {
                    "lei": lei,
                    "legal_name": normalise_text((ent.get("legalName") or {}).get("name")),
                    "entity_status": normalise_status(ent.get("status")),
                    "registration_authority_id": normalise_text(reg_at.get("id")),
                    "registered_as": reg_as.upper() if reg_as else None,
                    "city": normalise_text(addr.get("city")),
                    "country": normalise_text(addr.get("country")),
                    "pincode": extract_pincode(pin_raw) if pin_raw else None,
                    "source": "gleif_lei_official",
                    "ingested_at": ingested_at,
                    "source_version": source_version,
                }
                references = _gleif_registry_references(ent, registration, entity, artifact)
                latest[lei] = (priority, entity, references)

    if not latest:
        raise ValueError(f"No GLEIF records found in {raw_dir}")

    df = pd.DataFrame([entity for _, entity, _ in latest.values()])
    columns = [
        "lei", "authority_id", "identifier_type", "identifier_value", "source_field",
        "pan_value", "gstin_checksum_valid", "corroboration_level",
        "source", "ingested_at", "source_version", "source_artifact",
    ]
    reference_df = pd.DataFrame(
        [reference for _, _, references in latest.values() for reference in references], columns=columns
    ).drop_duplicates(["lei", "authority_id", "identifier_value", "source_field"], ignore_index=True)
    reference_df["gstin_checksum_valid"] = reference_df["gstin_checksum_valid"].astype("boolean")
    metrics = {
        "source": "gleif_lei",
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "duplicates_dropped": raw_rows - len(df),
        "registry_reference_rows": len(reference_df),
        "null_rate_registered_as": round(float(df["registered_as"].isna().mean()), 4),
        "null_rate_pincode": round(float(df["pincode"].isna().mean()), 4),
    }
    return df, reference_df, metrics


def _gleif_registry_references(
    entity: dict, registration: dict, projection: dict, artifact: str
) -> list[dict]:
    """Preserve registry identifiers from all three GLEIF reference fields."""
    references = [
        (entity.get("registeredAt"), entity.get("registeredAs"), "entity.registeredAs"),
        (registration.get("validatedAt"), registration.get("validatedAs"), "registration.validatedAs"),
    ]
    references.extend(
        (item.get("validatedAt"), item.get("validatedAs"), "registration.otherValidationAuthorities")
        for item in registration.get("otherValidationAuthorities") or []
    )
    output = []
    for authority, value, source_field in references:
        authority_id = normalise_text((authority or {}).get("id"))
        identifier = normalise_text(value)
        if not authority_id or not identifier:
            continue
        identifier = identifier.upper()
        identifier_type = "OTHER"
        pan = None
        checksum = None
        if authority_id == "RA000394":
            if CIN_RE.fullmatch(identifier):
                identifier_type = "CIN"
            elif LLPIN_RE.fullmatch(identifier):
                identifier_type = "LLPIN"
        elif authority_id == "RA000754" and GSTIN_RE.fullmatch(identifier):
            identifier_type = "GSTIN"
            gstin = parse_gstin(identifier)
            checksum = gstin.checksum_valid
            pan = gstin.pan_segment if checksum else None
        elif authority_id in {"RA001095", "RA000709"} and PAN_RE.fullmatch(identifier):
            identifier_type = "PAN" if authority_id == "RA001095" else "IEC"
            pan = identifier
        elif authority_id == "RA000900" and re.fullmatch(r"UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}", identifier):
            identifier_type = "UDYAM"
        output.append({
            "lei": projection["lei"],
            "authority_id": authority_id,
            "identifier_type": identifier_type,
            "identifier_value": identifier,
            "source_field": source_field,
            "pan_value": pan,
            "gstin_checksum_valid": checksum,
            "corroboration_level": normalise_text(registration.get("corroborationLevel")),
            "source": projection["source"],
            "ingested_at": projection["ingested_at"],
            "source_version": projection["source_version"],
            "source_artifact": artifact,
        })
    return output


def build_gleif_identifier_bridge(lei_df: pd.DataFrame) -> pd.DataFrame:
    """Capture shaped GLEIF references and checksum-passing embedded PAN segments."""
    columns = [
        "lei", "identifier_type", "identifier_value", "extraction_method",
        "source_field", "registration_authority_id", "gstin_checksum_valid",
        "source", "ingested_at", "source_version",
    ]
    rows: list[dict[str, Any]] = []
    for record in lei_df.itertuples(index=False):
        reference = record.registered_as
        if not isinstance(reference, str):
            continue
        provenance = {
            "lei": record.lei,
            "source_field": "attributes.entity.registeredAs",
            "registration_authority_id": record.registration_authority_id,
            "source": record.source,
            "ingested_at": record.ingested_at,
            "source_version": record.source_version,
        }
        if PAN_RE.fullmatch(reference):
            rows.append(dict(provenance, identifier_type="PAN", identifier_value=reference,
                             extraction_method="source_reference", gstin_checksum_valid=None))
        elif GSTIN_RE.fullmatch(reference):
            gstin = parse_gstin(reference)
            rows.append(dict(provenance, identifier_type="GSTIN", identifier_value=gstin.gstin,
                             extraction_method="source_reference", gstin_checksum_valid=gstin.checksum_valid))
            if gstin.checksum_valid:
                rows.append(dict(provenance, identifier_type="PAN", identifier_value=gstin.pan_segment,
                                 extraction_method="gstin_pan_segment", gstin_checksum_valid=True))
    bridge = pd.DataFrame(rows, columns=columns)
    bridge["gstin_checksum_valid"] = bridge["gstin_checksum_valid"].astype("boolean")
    return bridge
