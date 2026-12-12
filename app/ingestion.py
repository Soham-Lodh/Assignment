import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Budget, Company, Snapshot, SourceFile, TrialBalance
from app.domain.money import amount

COMPANIES = [
    ("techforge_saas", "TechForge SaaS", "SaaS", 45_000_000, False),
    ("precisionmfg_inc", "PrecisionMfg Inc", "Manufacturing", 120_000_000, True),
    ("retailco", "RetailCo", "Retail", 200_000_000, True),
    ("healthservices_plus", "HealthServices Plus", "Healthcare Services", 35_000_000, False),
    ("logisticspro", "LogisticsPro", "Transportation", 80_000_000, False),
    ("industrialsupply_co", "IndustrialSupply Co", "Distribution", 150_000_000, True),
    ("dataanalytics_corp", "DataAnalytics Corp", "Professional Services", 25_000_000, False),
    ("ecopackaging_ltd", "EcoPackaging Ltd", "Manufacturing", 60_000_000, True),
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_companies(db: Session) -> None:
    for company_id, name, industry, revenue, inventory in COMPANIES:
        if db.get(Company, company_id) is None:
            db.add(Company(id=company_id, name=name, industry=industry, revenue_annual=amount(revenue), has_inventory=inventory))
    db.commit()


def _period_from_name(path: Path) -> str | None:
    stem = path.stem.replace("_", "-")
    for year in range(2024, 2030):
        for month in range(1, 13):
            if f"{year}-{month:02d}" in stem or f"{year}-{month}" in stem:
                return f"{year}-{month:02d}"
    return None


def _load_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _source_file(db: Session, path: Path, category: str, rows: list[dict[str, Any]]) -> SourceFile:
    digest = sha256_file(path)
    existing = db.scalar(select(SourceFile).where(SourceFile.sha256 == digest))
    if existing:
        return existing
    source = SourceFile(path=str(path), sha256=digest, category=category, period=_period_from_name(path), row_count=len(rows), raw_payload={"columns": list(rows[0]) if rows else [], "rows": rows[:5000]})
    db.add(source)
    db.flush()
    return source


def import_dataset(db: Session, data_dir: str, scenario: str = "original") -> Snapshot:
    ensure_companies(db)
    root = Path(data_dir)
    files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".csv", ".json"}) if root.exists() else []
    fingerprints = [sha256_file(p) for p in files]
    fingerprint = hashlib.sha256("|".join(fingerprints).encode()).hexdigest()
    existing = db.scalar(select(Snapshot).where(Snapshot.fingerprint == fingerprint, Snapshot.scenario == scenario))
    if existing:
        return existing
    periods = sorted({_period_from_name(p) for p in files if _period_from_name(p)})
    period = periods[-1] if periods else "2026-01"
    revision = (db.scalar(select(Snapshot).where(Snapshot.period == period).order_by(Snapshot.revision.desc())) or Snapshot(revision=0)).revision + 1
    snapshot = Snapshot(period=period, revision=revision, scenario=scenario, fingerprint=fingerprint)
    db.add(snapshot)
    db.flush()
    for path in files:
        category = path.parent.name
        rows: list[dict[str, Any]]
        try:
            rows = _load_csv(path) if path.suffix.lower() == ".csv" else json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                rows = [rows]
        except (OSError, UnicodeError, json.JSONDecodeError, csv.Error) as exc:
            source = SourceFile(path=str(path), sha256=sha256_file(path), category=category, status="QUARANTINED", issues=[{"error": str(exc)}])
            db.add(source)
            continue
        source = _source_file(db, path, category, rows)
        if category == "trial_balances" and source.period == period:
            company_id = path.name.split("_")[0]
            # Company IDs can contain underscores; use the known prefix before the date suffix.
            matching = next((cid for cid, *_ in COMPANIES if path.stem.startswith(cid + "_")), None)
            if matching:
                company_id = matching
                for index, row in enumerate(rows, 1):
                    db.add(TrialBalance(snapshot_id=snapshot.id, company_id=company_id, period=period, account_code=str(row.get("account_code", "")), account_name=str(row.get("account_name", "")), account_type=str(row.get("account_type", "Unknown")), debit=amount(row.get("debit")), credit=amount(row.get("credit")), balance=amount(row.get("balance")), source_file_id=source.id, source_row=index))
        elif category == "budgets":
            for row in rows:
                row_period = f"{row.get('year')}-{int(row.get('month', 1)):02d}"
                if row_period == period:
                    db.add(Budget(snapshot_id=snapshot.id, company_id=str(row.get("company_id")), period=period, account_code=str(row.get("account_code", "")), account_name=str(row.get("account_name", "")), amount=amount(row.get("budget_amount"))))
    db.commit()
    return snapshot
