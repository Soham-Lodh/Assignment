from decimal import Decimal

from app.domain.accounting import (
    analyze_variances,
    match_intercompany,
    reconcile_cash,
    validate_trial_balance,
)
from app.domain.money import amount, is_material, variance


def test_decimal_rounding_and_variance_thresholds() -> None:
    assert amount("1.005") == Decimal("1.01")
    assert variance(Decimal("110"), Decimal("100")) == (Decimal("10.00"), Decimal("10.00"))
    assert not is_material(Decimal("50000"), Decimal("10"))
    assert is_material(Decimal("50000.01"), Decimal("10"))


def test_trial_balance_detects_balance_and_sign_errors() -> None:
    facts = validate_trial_balance([
        {"account_code": "1000", "debit": "100", "credit": "0", "balance": "99", "account_type": "Asset"},
        {"account_code": "2000", "debit": "0", "credit": "90", "balance": "-90", "account_type": "Liability"},
    ])
    assert {fact.rule_id for fact in facts} >= {"TB_BALANCE", "TB_SIGN_MISMATCH"}


def test_variance_handles_zero_and_missing_baselines() -> None:
    facts = analyze_variances([{"account_code": "4000", "debit": "0", "credit": "100000"}], {"4000": Decimal("0")}, {})
    assert any(f.rule_id == "VAR_MATERIAL" and f.expected == "0" for f in facts)
    assert any(f.rule_id == "VAR_BASELINE_MISSING" for f in facts)


def test_cash_and_intercompany_are_explicit() -> None:
    cash = reconcile_cash(Decimal("100"), Decimal("25"), Decimal("5"), Decimal("119"), Decimal("120"))
    assert {fact.rule_id for fact in cash} == {"CASH_ROLL_FORWARD", "CASH_GL_RECONCILIATION"}
    ic = match_intercompany([{"selling_entity_id": "a", "buying_entity_id": "b", "amount": "10", "transaction_id": "1"}, {"selling_entity_id": "a", "buying_entity_id": "b", "amount": "10", "transaction_id": "2"}])
    assert ic[0].rule_id == "IC_UNMATCHED"
