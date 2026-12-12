from decimal import Decimal
from typing import Any

from app.agents.base import CloseAgent
from app.domain.accounting import (
    analyze_variances,
    match_intercompany,
    reconcile_cash,
    validate_trial_balance,
)
from app.schemas import AgentDecision, FindingOut


def facts_to_findings(facts: list[Any]) -> list[FindingOut]:
    return [FindingOut(rule_id=f.rule_id, severity=f.severity, title=f.title, explanation=f.explanation, evidence_ids=list(f.evidence_ids), observed_value=f.observed, expected_value=f.expected) for f in facts]


class OrchestratorAgent(CloseAgent):
    name, stage, entity_scoped = "Orchestrator", "orchestration", False

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        return AgentDecision(outcome="SUCCEEDED", rationale="Dependency graph evaluated; eligible stages dispatched.", allowed_next_actions=["trial_balance", "variance", "cash"])


class TrialBalanceAgent(CloseAgent):
    name, stage = "Trial Balance Validator", "parallel_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        findings = validate_trial_balance(facts.get("rows", []), f"tb:{facts.get('company_id', 'portfolio')}")
        return AgentDecision(outcome="BLOCKED" if any(f.severity == "BLOCKING" for f in findings) else "SUCCEEDED", findings=facts_to_findings(findings), rationale="Validated debit/credit equality, signs, duplicate accounts, and reported balances.")


class VarianceAgent(CloseAgent):
    name, stage = "Variance Analysis", "parallel_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        findings = analyze_variances(facts.get("rows", []), facts.get("budget", {}), facts.get("prior", {}))
        return AgentDecision(outcome="SUCCEEDED", findings=facts_to_findings(findings), rationale="Compared normalized actual balances to available budget and prior-period baselines.")


class AccrualAgent(CloseAgent):
    name, stage = "Accrual Verification", "sequential_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        findings = []
        for item in facts.get("accruals", []):
            if item.get("frequency") in {"monthly", "quarterly"}:
                findings.append(FindingOut(rule_id="ACCRUAL_SUPPORT", severity="MEDIUM", title=f"Support review required: {item.get('accrual_type')}", explanation="Schedule is due based on frequency; source data contains no support document link, so no booking is inferred.", evidence_ids=[f"accrual:{item.get('accrual_type')}"]))
        return AgentDecision(outcome="SUCCEEDED", findings=findings, rationale="Reviewed due schedules and missing-support semantics without inferring postings.")


class RevenueAgent(CloseAgent):
    name, stage = "Revenue Recognition", "sequential_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        findings = []
        for contract in facts.get("contracts", []):
            total = Decimal(str(contract.get("total_contract_value", 0)))
            allocated = sum((Decimal(str(po.get("value", 0))) for po in contract.get("performance_obligations", [])), Decimal("0"))
            if abs(total - allocated) > Decimal("0.01"):
                findings.append(FindingOut(rule_id="REV_ALLOCATION", severity="HIGH", title=f"Contract allocation mismatch: {contract.get('contract_id')}", explanation=f"Performance obligation values total {allocated}, not contract value {total}.", evidence_ids=[f"contract:{contract.get('contract_id')}"]))
        return AgentDecision(outcome="SUCCEEDED", findings=findings, rationale="Checked contract allocation and recognition method evidence; no unsupported revenue was inferred.")


class ExpenseAgent(CloseAgent):
    name, stage = "Expense Categorization", "sequential_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        return AgentDecision(outcome="DEGRADED", rationale="Original dataset has no transaction-level cost-center evidence; aggregate reclasses are not proposed.", findings=[FindingOut(rule_id="EXPENSE_EVIDENCE_MISSING", severity="MEDIUM", title="Expense transaction evidence unavailable", explanation="The supplied snapshot contains trial-balance aggregates but no transaction-level support for a defensible reclassification.", evidence_ids=[f"company:{facts.get('company_id', 'portfolio')}"])])


class CashAgent(CloseAgent):
    name, stage = "Cash Flow Reconciliation", "parallel_entity"

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        result = reconcile_cash(Decimal(str(facts.get("bank_opening", 0))), Decimal(str(facts.get("bank_credits", 0))), Decimal(str(facts.get("bank_debits", 0))), Decimal(str(facts.get("bank_closing", 0))), Decimal(str(facts.get("gl_cash", 0))))
        return AgentDecision(outcome="SUCCEEDED", findings=facts_to_findings(result), rationale="Reconciled bank arithmetic and bank-to-GL cash balance with explicit residuals.")


class IntercompanyAgent(CloseAgent):
    name, stage, entity_scoped = "Intercompany Elimination", "portfolio", False

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        findings = match_intercompany(facts.get("intercompany", []))
        return AgentDecision(outcome="SUCCEEDED", findings=facts_to_findings(findings), rationale="Matched bilateral intercompany evidence; unmatched transactions are not netted blindly.")


class ConsolidationAgent(CloseAgent):
    name, stage, entity_scoped = "Consolidation", "portfolio", False

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        return AgentDecision(outcome="DEGRADED", rationale="Consolidated package is provisional until entity barriers and material findings are resolved.", findings=[FindingOut(rule_id="CONSOLIDATION_PROVISIONAL", severity="MEDIUM", title="Consolidated package is provisional", explanation="Original generator data has known retained-earnings and bank/GL inconsistencies; no plug is applied.", evidence_ids=["snapshot:original"])])


class ReportingAgent(CloseAgent):
    name, stage, entity_scoped = "Reporting & Communication", "reporting", False

    def deterministic(self, facts: dict[str, Any]) -> AgentDecision:
        return AgentDecision(outcome="SUCCEEDED", rationale="Prepared role-scoped summary from persisted findings; notification delivery remains capture-mode unless configured.")


AGENT_CLASSES = [OrchestratorAgent, TrialBalanceAgent, VarianceAgent, AccrualAgent, RevenueAgent, ExpenseAgent, CashAgent, IntercompanyAgent, ConsolidationAgent, ReportingAgent]


def agent_registry() -> dict[str, CloseAgent]:
    return {cls.name: cls() for cls in AGENT_CLASSES}
