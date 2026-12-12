from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.roles import agent_registry
from app.config import get_settings
from app.db.models import (
    AgentRun,
    Budget,
    CloseRun,
    Company,
    Event,
    Finding,
    Snapshot,
    SourceFile,
    TrialBalance,
)
from app.schemas import AgentDecision


def emit(db: Session, run_id: str, event_type: str, payload: dict[str, Any]) -> None:
    db.add(Event(run_id=run_id, event_type=event_type, payload=payload))


def get_or_create_run(db: Session, snapshot: Snapshot) -> CloseRun:
    run = db.scalar(select(CloseRun).where(CloseRun.snapshot_id == snapshot.id, CloseRun.scenario == snapshot.scenario))
    if run:
        return run
    run = CloseRun(snapshot_id=snapshot.id, period=snapshot.period, scenario=snapshot.scenario, status="DISCOVERED")
    db.add(run)
    db.flush()
    emit(db, run.id, "run.discovered", {"period": run.period, "scenario": run.scenario})
    db.commit()
    return run


def _rows(db: Session, snapshot_id: str, company_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(select(TrialBalance).where(TrialBalance.snapshot_id == snapshot_id, TrialBalance.company_id == company_id)).all()
    return [{"account_code": r.account_code, "account_name": r.account_name, "account_type": r.account_type, "debit": r.debit, "credit": r.credit, "balance": r.balance} for r in rows]


def _budget(db: Session, snapshot_id: str, company_id: str) -> dict[str, Decimal]:
    return {r.account_code: r.amount for r in db.scalars(select(Budget).where(Budget.snapshot_id == snapshot_id, Budget.company_id == company_id)).all()}


def _source_rows(db: Session, category: str, period: str | None = None, company_id: str | None = None) -> list[dict[str, Any]]:
    files = db.scalars(select(SourceFile).where(SourceFile.category == category)).all()
    result: list[dict[str, Any]] = []
    for source in files:
        if period and source.period and source.period != period:
            continue
        if company_id and not source.path.lower().replace("-", "_").startswith(company_id.lower() + "_"):
            continue
        payload = source.raw_payload or {}
        result.extend(payload.get("rows", []))
    return result


def run_close(db: Session, run: CloseRun) -> CloseRun:
    run.status = "RUNNING"
    emit(db, run.id, "run.started", {"period": run.period})
    db.commit()
    snapshot = db.get(Snapshot, run.snapshot_id)
    registry = agent_registry()
    companies = db.scalars(select(Company).order_by(Company.name)).all()
    portfolio_context: dict[str, Any] = {"companies": len(companies)}
    orchestrator = registry["Orchestrator"]
    orchestrator_run = db.scalar(select(AgentRun).where(AgentRun.run_id == run.id, AgentRun.company_id.is_(None), AgentRun.agent_name == orchestrator.name))
    if not orchestrator_run:
        orchestrator_run = AgentRun(run_id=run.id, agent_name=orchestrator.name, stage=orchestrator.stage, status="RUNNING", attempt=1, started_at=datetime.utcnow())
        db.add(orchestrator_run)
        db.flush()
        emit(db, run.id, "agent.started", {"agent": orchestrator.name, "company_id": None})
        _persist_decision(db, run, orchestrator_run, None, orchestrator.run({"run_id": run.id, "period": run.period, "companies": len(companies)}))
    for company in companies:
        rows = _rows(db, snapshot.id, company.id)
        bank_rows = _source_rows(db, "bank_statements", run.period, company.id)
        bank_opening = next((r.get("balance") for r in bank_rows if r.get("description") == "Beginning Balance"), 0)
        bank_closing = bank_rows[-1].get("balance", 0) if bank_rows else 0
        bank_credits = sum((Decimal(str(r.get("credit") or 0)) for r in bank_rows), Decimal("0"))
        bank_debits = sum((Decimal(str(r.get("debit") or 0)) for r in bank_rows), Decimal("0"))
        gl_cash = next((r.get("balance", 0) for r in rows if str(r.get("account_code")) == "1000"), 0)
        accruals = [r for r in _source_rows(db, "accrual_schedules") if str(r.get("company_id")) == company.id]
        contracts = _source_rows(db, "contracts", None, company.id)
        context = {"run_id": run.id, "snapshot_id": snapshot.id, "company_id": company.id, "period": run.period, "rows": rows, "budget": _budget(db, snapshot.id, company.id), "prior": {}, "accruals": accruals, "contracts": contracts, "bank_opening": bank_opening, "bank_credits": bank_credits, "bank_debits": bank_debits, "bank_closing": bank_closing, "gl_cash": gl_cash}
        for name in ("Trial Balance Validator", "Variance Analysis", "Cash Flow Reconciliation", "Accrual Verification", "Revenue Recognition", "Expense Categorization"):
            agent = registry[name]
            agent_run = db.scalar(select(AgentRun).where(AgentRun.run_id == run.id, AgentRun.company_id == company.id, AgentRun.agent_name == name))
            if agent_run and agent_run.status in {"SUCCEEDED", "DEGRADED", "BLOCKED"}:
                continue
            if not agent_run:
                agent_run = AgentRun(run_id=run.id, company_id=company.id, agent_name=name, stage=agent.stage, status="RUNNING", attempt=1, started_at=datetime.utcnow())
                db.add(agent_run)
                db.flush()
            else:
                agent_run.status, agent_run.attempt = "RUNNING", agent_run.attempt + 1
            emit(db, run.id, "agent.started", {"agent": name, "company_id": company.id})
            decision = agent.run(context)
            _persist_decision(db, run, agent_run, company.id, decision)
            portfolio_context[company.id] = {"status": decision.outcome}
    for name in ("Intercompany Elimination", "Consolidation", "Reporting & Communication"):
        agent = registry[name]
        agent_run = db.scalar(select(AgentRun).where(AgentRun.run_id == run.id, AgentRun.company_id.is_(None), AgentRun.agent_name == name))
        if agent_run and agent_run.status in {"SUCCEEDED", "DEGRADED", "BLOCKED"}:
            continue
        if not agent_run:
            agent_run = AgentRun(run_id=run.id, agent_name=name, stage=agent.stage, status="RUNNING", attempt=1, started_at=datetime.utcnow())
            db.add(agent_run)
            db.flush()
        decision = agent.run(portfolio_context)
        _persist_decision(db, run, agent_run, None, decision)
    blocking = db.scalar(select(func.count(Finding.id)).where(Finding.run_id == run.id, Finding.severity == "BLOCKING", Finding.status == "OPEN")) or 0
    run.status = "BLOCKED" if blocking else "PROVISIONAL"
    emit(db, run.id, "run.blocked" if blocking else "run.completed", {"status": run.status, "blocking_findings": blocking})
    db.commit()
    return run


def _persist_decision(db: Session, run: CloseRun, agent_run: AgentRun, company_id: str | None, decision: AgentDecision) -> None:
    agent_run.status = decision.outcome
    agent_run.provider_status = "MODEL" if decision.model_used else "DEGRADED"
    agent_run.model_name = get_settings().gemini_model if decision.model_used else None
    agent_run.rationale = decision.rationale
    agent_run.completed_at = datetime.utcnow()
    agent_run.output = decision.model_dump(mode="json")
    for item in decision.findings:
        db.add(Finding(run_id=run.id, company_id=company_id, agent_name=agent_run.agent_name, rule_id=item.rule_id, severity=item.severity, title=item.title, explanation=item.explanation, hypothesis=item.hypothesis, evidence_ids=item.evidence_ids, observed_value=item.observed_value, expected_value=item.expected_value))
        emit(db, run.id, "finding.created", {"agent": agent_run.agent_name, "company_id": company_id, "rule_id": item.rule_id, "severity": item.severity, "title": item.title})
    emit(db, run.id, "agent.completed", {"agent": agent_run.agent_name, "company_id": company_id, "status": decision.outcome, "model_used": decision.model_used})
