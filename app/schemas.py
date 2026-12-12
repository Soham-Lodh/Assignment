from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

Severity = Literal["INFO", "LOW", "MEDIUM", "HIGH", "BLOCKING"]


class FindingOut(BaseModel):
    rule_id: str
    severity: Severity
    title: str
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)
    observed_value: str | None = None
    expected_value: str | None = None
    hypothesis: str | None = None


class AgentDecision(BaseModel):
    outcome: Literal["SUCCEEDED", "DEGRADED", "BLOCKED", "FAILED"]
    findings: list[FindingOut] = Field(default_factory=list)
    rationale: str = ""
    allowed_next_actions: list[str] = Field(default_factory=list)
    proposed_journals: list[dict[str, Any]] = Field(default_factory=list)
    model_used: bool = False


class CompanyStatus(BaseModel):
    company_id: str
    name: str
    status: str
    finding_count: int
    blocking_count: int


class EventOut(BaseModel):
    id: int
    event_id: str
    event_type: str
    payload: dict[str, Any]
    created_at: str


class FinancialLine(BaseModel):
    account_code: str
    account_name: str
    account_type: str
    debit: Decimal
    credit: Decimal
    balance: Decimal
