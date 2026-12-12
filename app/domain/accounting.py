from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.domain.money import amount, is_material, signed_balance, variance


@dataclass(frozen=True)
class Fact:
    rule_id: str
    severity: str
    title: str
    explanation: str
    evidence_ids: tuple[str, ...]
    observed: str | None = None
    expected: str | None = None


def validate_trial_balance(rows: Iterable[dict[str, Any]], evidence_prefix: str = "tb") -> list[Fact]:
    rows_list = list(rows)
    facts: list[Fact] = []
    total_debit = sum((amount(row.get("debit")) for row in rows_list), Decimal("0"))
    total_credit = sum((amount(row.get("credit")) for row in rows_list), Decimal("0"))
    if abs(total_debit - total_credit) > Decimal("0.01"):
        facts.append(Fact("TB_BALANCE", "BLOCKING", "Trial balance is out of balance", f"Debits {total_debit} do not equal credits {total_credit}.", (f"{evidence_prefix}:totals",), str(total_debit), str(total_credit)))
    seen: set[str] = set()
    for row in rows_list:
        code = str(row.get("account_code", ""))
        debit, credit = amount(row.get("debit")), amount(row.get("credit"))
        if code in seen:
            facts.append(Fact("TB_DUPLICATE_ACCOUNT", "HIGH", f"Duplicate account {code}", "Account appears more than once in the imported snapshot.", (f"{evidence_prefix}:{code}",)))
        seen.add(code)
        if debit < 0 or credit < 0:
            facts.append(Fact("TB_NEGATIVE_SIDE", "HIGH", f"Negative debit or credit in {code}", "Canonical debit and credit sides must be non-negative.", (f"{evidence_prefix}:{code}",)))
        balance = amount(row.get("balance"))
        if balance != signed_balance(debit, credit):
            facts.append(Fact("TB_SIGN_MISMATCH", "HIGH", f"Balance sign mismatch in {code}", "Reported balance does not equal debit minus credit.", (f"{evidence_prefix}:{code}",), str(balance), str(signed_balance(debit, credit))))
    return facts


def analyze_variances(actual_rows: Iterable[dict[str, Any]], budget_by_account: dict[str, Decimal], prior_by_account: dict[str, Decimal] | None = None) -> list[Fact]:
    facts: list[Fact] = []
    prior_by_account = prior_by_account or {}
    for row in actual_rows:
        code = str(row["account_code"])
        actual = signed_balance(amount(row.get("debit")), amount(row.get("credit")))
        for label, baseline in (("budget", budget_by_account.get(code)), ("prior month", prior_by_account.get(code))):
            if baseline is None:
                facts.append(Fact("VAR_BASELINE_MISSING", "MEDIUM", f"{label.title()} missing for {code}", f"No {label} baseline is available; percentage variance is unavailable.", (f"tb:{code}",)))
                continue
            diff, pct = variance(actual, baseline)
            if is_material(diff, pct):
                facts.append(Fact("VAR_MATERIAL", "HIGH", f"Material {label} variance in {code}", f"Actual differs from {label} by {diff} ({pct if pct is not None else 'n/a'}%).", (f"tb:{code}", f"{label}:{code}"), str(actual), str(baseline)))
    return facts


def reconcile_cash(opening: Decimal, credits: Decimal, debits: Decimal, closing: Decimal, gl_ending: Decimal) -> list[Fact]:
    expected = amount(opening + credits - debits)
    facts: list[Fact] = []
    if expected != amount(closing):
        facts.append(Fact("CASH_ROLL_FORWARD", "HIGH", "Bank statement does not roll forward", f"Opening plus credits less debits equals {expected}, not {amount(closing)}.", ("bank:rollforward",), str(closing), str(expected)))
    if amount(closing) != amount(gl_ending):
        facts.append(Fact("CASH_GL_RECONCILIATION", "HIGH", "Bank closing balance differs from GL", f"Bank {amount(closing)} differs from GL {amount(gl_ending)}.", ("bank:closing", "tb:1000"), str(closing), str(gl_ending)))
    return facts


def match_intercompany(rows: Iterable[dict[str, Any]]) -> list[Fact]:
    facts: list[Fact] = []
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (str(row.get("selling_entity_id")), str(row.get("buying_entity_id")), str(row.get("amount")))
        grouped.setdefault(key, []).append(row)
    for key, matches in grouped.items():
        if len(matches) != 1:
            facts.append(Fact("IC_UNMATCHED", "HIGH", f"Intercompany match exception {key[0]} → {key[1]}", "Transaction group has no unique bilateral posting evidence; elimination is not proposed.", tuple(f"ic:{m.get('transaction_id')}" for m in matches)))
    return facts


def statement_identity(assets: Decimal, liabilities: Decimal, equity: Decimal) -> Fact | None:
    if amount(assets) != amount(liabilities + equity):
        return Fact("BS_IDENTITY", "BLOCKING", "Balance sheet identity fails", f"Assets {assets} do not equal liabilities plus equity {liabilities + equity}.", ("report:balance-sheet",), str(assets), str(liabilities + equity))
    return None
