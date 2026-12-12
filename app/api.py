import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    AgentRun,
    CloseRun,
    Company,
    Event,
    Finding,
    Notification,
    Snapshot,
    TrialBalance,
)
from app.db.session import get_db
from app.schemas import CompanyStatus, EventOut

router = APIRouter(prefix="/api/v1")


def latest_run(db: Session) -> CloseRun:
    run = db.scalar(select(CloseRun).order_by(CloseRun.created_at.desc()))
    if not run:
        raise HTTPException(503, "No close run is available yet")
    return run


@router.get("/companies", response_model=list[CompanyStatus])
def companies(db: Session = Depends(get_db)) -> list[CompanyStatus]:
    run = latest_run(db)
    result = []
    for company in db.scalars(select(Company).order_by(Company.name)).all():
        finding_count = db.scalar(select(func.count(Finding.id)).where(Finding.run_id == run.id, Finding.company_id == company.id)) or 0
        blocking_count = db.scalar(select(func.count(Finding.id)).where(Finding.run_id == run.id, Finding.company_id == company.id, Finding.severity == "BLOCKING", Finding.status == "OPEN")) or 0
        statuses = db.scalars(select(AgentRun.status).where(AgentRun.run_id == run.id, AgentRun.company_id == company.id)).all()
        status = "BLOCKED" if blocking_count else ("DEGRADED" if "DEGRADED" in statuses else "SUCCEEDED")
        result.append(CompanyStatus(company_id=company.id, name=company.name, status=status, finding_count=finding_count, blocking_count=blocking_count))
    return result


@router.get("/periods")
def periods(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [{"period": s.period, "revision": s.revision, "scenario": s.scenario, "status": s.status} for s in db.scalars(select(Snapshot).order_by(Snapshot.period.desc(), Snapshot.revision.desc())).all()]


@router.get("/runs")
def runs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [{"id": r.id, "period": r.period, "scenario": r.scenario, "status": r.status, "created_at": r.created_at.isoformat()} for r in db.scalars(select(CloseRun).order_by(CloseRun.created_at.desc())).all()]


@router.get("/runs/{run_id}")
def run_detail(run_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(CloseRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {"id": run.id, "period": run.period, "scenario": run.scenario, "status": run.status, "created_at": run.created_at.isoformat()}


@router.get("/runs/{run_id}/agents")
def agents(run_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [{"id": a.id, "agent_name": a.agent_name, "company_id": a.company_id, "stage": a.stage, "status": a.status, "provider_status": a.provider_status, "rationale": a.rationale, "model_name": a.model_name} for a in db.scalars(select(AgentRun).where(AgentRun.run_id == run_id).order_by(AgentRun.company_id, AgentRun.agent_name)).all()]


@router.get("/runs/{run_id}/events", response_model=list[EventOut])
def events(run_id: str, after_id: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)) -> list[EventOut]:
    return [EventOut(id=e.id, event_id=e.event_id, event_type=e.event_type, payload=e.payload, created_at=e.created_at.isoformat()) for e in db.scalars(select(Event).where(Event.run_id == run_id, Event.id > after_id).order_by(Event.id).limit(limit)).all()]


@router.get("/runs/{run_id}/findings")
def findings(run_id: str, entity_id: str | None = None, severity: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    query = select(Finding).where(Finding.run_id == run_id).order_by(Finding.created_at.desc())
    if entity_id:
        query = query.where(Finding.company_id == entity_id)
    if severity:
        query = query.where(Finding.severity == severity)
    return [{"id": f.id, "company_id": f.company_id, "agent_name": f.agent_name, "rule_id": f.rule_id, "severity": f.severity, "status": f.status, "title": f.title, "explanation": f.explanation, "evidence_ids": f.evidence_ids, "observed_value": f.observed_value, "expected_value": f.expected_value} for f in db.scalars(query).all()]


@router.get("/runs/{run_id}/companies/{company_id}/financials")
def financials(run_id: str, company_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(CloseRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    rows = db.scalars(select(TrialBalance).where(TrialBalance.snapshot_id == run.snapshot_id, TrialBalance.company_id == company_id).order_by(TrialBalance.account_code)).all()
    return {"period": run.period, "revision": db.get(Snapshot, run.snapshot_id).revision, "lines": [{"account_code": r.account_code, "account_name": r.account_name, "account_type": r.account_type, "debit": str(r.debit), "credit": str(r.credit), "balance": str(r.balance)} for r in rows]}


@router.get("/notifications")
def notifications(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [{"id": n.id, "recipient": n.recipient, "template": n.template, "subject": n.subject, "status": n.status, "created_at": n.created_at.isoformat()} for n in db.scalars(select(Notification).order_by(Notification.created_at.desc())).all()]


@router.post("/findings/{finding_id}/acknowledge")
def acknowledge_finding(finding_id: str, body: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, str]:
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(404, "Finding not found")
    finding.status = "ACKNOWLEDGED"
    db.commit()
    return {"id": finding.id, "status": finding.status}


@router.get("/findings/{finding_id}/evidence")
def finding_evidence(finding_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(404, "Finding not found")
    return {"finding_id": finding.id, "evidence_ids": finding.evidence_ids, "rule_id": finding.rule_id, "observed_value": finding.observed_value, "expected_value": finding.expected_value}


@router.get("/reports/{report_id}/export")
def export_report(report_id: str, format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"), db: Session = Depends(get_db)) -> StreamingResponse:
    run = db.get(CloseRun, report_id) or latest_run(db)
    rows = db.scalars(select(Finding).where(Finding.run_id == run.id).order_by(Finding.severity.desc())).all()
    headers = ["period", "scenario", "run_status", "company_id", "agent", "severity", "rule_id", "title", "evidence_ids"]
    records: list[list[str]] = []
    for row in rows:
        records.append([run.period, run.scenario, run.status, row.company_id or "portfolio", row.agent_name, row.severity, row.rule_id, row.title, ";".join(row.evidence_ids or [])])
    if format == "xlsx":
        from openpyxl import Workbook
        book = Workbook()
        sheet = book.active
        sheet.title = "Findings"
        sheet.append(headers)
        for record in records:
            sheet.append(record)
        binary = io.BytesIO()
        book.save(binary)
        media_type, filename, content = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"apex-close-{run.period}.xlsx", binary.getvalue()
    elif format == "pdf":
        from reportlab.lib.pagesizes import landscape, letter
        from reportlab.pdfgen.canvas import Canvas
        binary = io.BytesIO()
        canvas = Canvas(binary, pagesize=landscape(letter))
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(36, 560, f"Apex Close findings — {run.period} / {run.scenario} / {run.status}")
        canvas.setFont("Helvetica", 7)
        y = 540
        for record in records[:55]:
            canvas.drawString(36, y, " | ".join(record[3:8])[:180])
            y -= 9
            if y < 30:
                canvas.showPage(); y = 560
        canvas.save()
        media_type, filename, content = "application/pdf", f"apex-close-{run.period}.pdf", binary.getvalue()
    else:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(records)
        media_type, filename, content = "text/csv", f"apex-close-{run.period}.csv", output.getvalue().encode()
    return StreamingResponse(iter([content]), media_type=media_type, headers={"Content-Disposition": f"attachment; filename={filename}"})
