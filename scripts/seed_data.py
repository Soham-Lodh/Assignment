from pathlib import Path

from sqlalchemy import select

from app.db.init_db import init_db
from app.db.models import Snapshot, TrialBalance
from app.db.session import SessionLocal
from app.domain.money import amount
from app.ingestion import COMPANIES, ensure_companies, import_dataset


def bootstrap_demo(db) -> Snapshot:
    """Create an explicit synthetic fallback when the supplied data is not mounted."""
    ensure_companies(db)
    existing = db.scalar(select(Snapshot).where(Snapshot.scenario == "demo"))
    if existing:
        return existing
    snapshot = Snapshot(period="2026-01", revision=1, scenario="demo", fingerprint="demo-fixture-v1")
    db.add(snapshot)
    db.flush()
    rows = [
        ("1000", "Cash and Cash Equivalents", "Asset", 100000, 0, 100000),
        ("1100", "Accounts Receivable", "Asset", 50000, 0, 50000),
        ("2000", "Accounts Payable", "Liability", 0, 20000, -20000),
        ("3000", "Common Stock", "Equity", 0, 30000, -30000),
        ("4000", "Product Revenue", "Revenue", 0, 150000, -150000),
        ("6000", "Salaries and Wages", "Operating Expense", 50000, 0, 50000),
    ]
    for company_id, *_ in COMPANIES:
        for code, name, kind, debit, credit, balance in rows:
            db.add(TrialBalance(snapshot_id=snapshot.id, company_id=company_id, period="2026-01", account_code=code, account_name=name, account_type=kind, debit=amount(debit), credit=amount(credit), balance=amount(balance)))
    db.commit()
    return snapshot


def seed() -> None:
    init_db()
    settings_dir = Path(__import__("app.config", fromlist=["get_settings"]).get_settings().data_dir)
    with SessionLocal() as db:
        if settings_dir.exists() and any(settings_dir.rglob("*.csv")):
            snapshot = import_dataset(db, str(settings_dir), "original")
        else:
            snapshot = bootstrap_demo(db)
        from app.workflow import get_or_create_run, run_close

        run = get_or_create_run(db, snapshot)
        if run.status in {"DISCOVERED", "RUNNING"}:
            run_close(db, run)
        print(f"Seeded scenario={snapshot.scenario} period={snapshot.period} run={run.id}")


if __name__ == "__main__":
    seed()
