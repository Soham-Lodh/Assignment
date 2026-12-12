from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0")


def amount(value: object | None) -> Decimal:
    if value in (None, "", "nan"):
        return ZERO
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def signed_balance(debit: Decimal, credit: Decimal) -> Decimal:
    return amount(debit) - amount(credit)


def is_material(difference: Decimal, percent: Decimal | None) -> bool:
    return abs(difference) > Decimal("50000") or (percent is not None and abs(percent) > Decimal("10"))


def variance(actual: Decimal, baseline: Decimal | None) -> tuple[Decimal, Decimal | None]:
    if baseline is None:
        return amount(actual), None
    difference = amount(actual - baseline)
    if baseline == ZERO:
        return difference, None
    return difference, (difference / abs(baseline) * Decimal("100")).quantize(CENT)
