"""Australia income tax + Medicare Levy + HECS-HELP repayment for FY 2026/27.

Reference (all read on legislation.gov.au, 1 Dec 2026):
    Rates: Income Tax Rates Act 1986 Sch 7 as amended by Act 28 of 2025 Sch 1.
    Medicare levy: Medicare Levy Act 1986 s 3, 6, 7 (compilation 53, thresholds
        from Act 58 of 2026 Sch 5, which applies to 2025-26 and later years).
    Low income tax offset: ITAA 1997 s 61-110 and 61-115.
    HELP thresholds: C2026G00249 (69,528 and 129,717 for 2026-27).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


# ---------------------------------------------------------------------------
# FY 2026/27 AU income tax brackets
# ---------------------------------------------------------------------------
# Bracket structure: (lower_bound, upper_bound, fixed_tax_at_lower, marginal_rate)
_BRACKETS = [
    (0, 18_200, 0, 0.0),
    (18_201, 45_000, 0, 0.15),
    (45_001, 135_000, 4_020, 0.30),
    (135_001, 190_000, 31_020, 0.37),
    (190_001, float("inf"), 51_370, 0.45),
]

# Medicare Levy
MEDICARE_RATE = 0.02
MEDICARE_PHASE_IN_LOWER = 28_011.0  # singles threshold: at or below, no levy
MEDICARE_PHASE_IN_UPPER = 35_013.0  # full 2% levy above this
MEDICARE_PHASE_IN_RATE = 0.10       # of the excess over the lower threshold

# Low income tax offset (non-refundable)
LITO_MAX = 700.0
LITO_FULL_LIMIT = 37_500.0
LITO_MID = 325.0
LITO_MID_LIMIT = 45_000.0
LITO_CUT_OUT = 66_667.0
LITO_TAPER_1 = 0.05
LITO_TAPER_2 = 0.015

# HECS-HELP and other study/training loan thresholds for FY 2026/27.
HECS_FIRST_THRESHOLD = 69_528
HECS_SECOND_THRESHOLD = 129_717
HECS_THIRD_THRESHOLD = 186_050
HECS_FIRST_RATE = 0.15
HECS_SECOND_BASE = 9_028.35  # HESA 2003 s 154-20(2)(a): 15% of (129,717 - 69,528)
HECS_SECOND_RATE = 0.17
HECS_TOP_RATE = 0.10


@dataclass(frozen=True)
class AUBracketDetail:
    """Single income-tax bracket contribution."""
    rate: float
    income_in_bracket: float
    tax_in_bracket: float

    def to_dict(self) -> dict:
        return {
            "rate": self.rate,
            "income_in_bracket": round(self.income_in_bracket, 2),
            "tax_in_bracket": round(self.tax_in_bracket, 2),
        }


@dataclass(frozen=True)
class AUIncomeTaxResult:
    """Result of an Australian income tax calculation."""
    gross_income: float
    year: int
    has_hecs_debt: bool
    income_tax: float
    medicare_levy: float
    hecs_repayment: float
    total_tax: float
    effective_rate: float
    take_home: float
    bracket_breakdown: tuple
    low_income_tax_offset: float = 0.0  # amount actually used against income_tax

    def to_dict(self) -> dict:
        return {
            "gross_income": round(self.gross_income, 2),
            "year": self.year,
            "has_hecs_debt": self.has_hecs_debt,
            "income_tax": round(self.income_tax, 2),
            "medicare_levy": round(self.medicare_levy, 2),
            "hecs_repayment": round(self.hecs_repayment, 2),
            "total_tax": round(self.total_tax, 2),
            "effective_rate": round(self.effective_rate, 6),
            "take_home": round(self.take_home, 2),
            "bracket_breakdown": [b.to_dict() for b in self.bracket_breakdown],
            "low_income_tax_offset": round(self.low_income_tax_offset, 2),
        }


def _low_income_tax_offset(income: float) -> float:
    """Maximum LITO for a taxable income (ITAA 1997 s 61-115)."""
    if income <= LITO_FULL_LIMIT:
        return LITO_MAX
    if income <= LITO_MID_LIMIT:
        return LITO_MAX - (income - LITO_FULL_LIMIT) * LITO_TAPER_1
    if income <= LITO_CUT_OUT:
        return max(0.0, LITO_MID - (income - LITO_MID_LIMIT) * LITO_TAPER_2)
    return 0.0


def calculate(
    income: float,
    has_hecs_debt: bool = False,
    year: int = 2027,
    help_debt: Optional[float] = None,
    cash_deduction: float = 0.0,
) -> AUIncomeTaxResult:
    """Compute Australian income tax, Medicare Levy, and optional HECS-HELP repayment.

    Uses the resident tax brackets effective from 1 July 2026 for FY 2026/27
    and applies the Low Income Tax Offset (LITO), which can reduce income tax
    to zero but does not reduce the Medicare levy. ``income_tax`` is the amount
    before LITO; ``total_tax`` and ``take_home`` are after it. Other offsets
    (such as SAPTO) and the Medicare levy surcharge are not included.

    HECS-HELP note: compulsory repayment is based on your Repayment Income
    (broadly, taxable income + reportable fringe benefits + total net investment
    losses). We use gross income as an approximation. The FY 2026/27 marginal
    schedule is implemented using the thresholds above.

    Medicare Levy: 2% of income. A single person pays nothing up to $28,011,
    then 10% of the excess up to $35,013. Family and senior thresholds are not
    modelled.

    Args:
        income: Annual taxable income in AUD, after deductions. From 2026-27 an
            employee can take a standard deduction of up to $1,000 for
            work-related expenses (ITAA 1997 s 25-130); subtract it first.
        has_hecs_debt: Whether HECS-HELP compulsory repayment applies.
        year: Only 2027 (FY 2026/27) is supported.
        help_debt: HELP debt balance. The repayment is never more than the debt
            (HESA 2003 s 154-20(1)(c)). None means unknown, so no cap.
        cash_deduction: Part of the deductions already taken off ``income`` that
            was never spent (the standard deduction). It lowers tax but not the
            cash received, so it is added back to ``take_home``.

    Returns:
        AUIncomeTaxResult.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = calculate(80_000)
        >>> round(r.income_tax, 2)
        14_520.0
    """
    if income < 0:
        raise ValueError("income must be >= 0")
    if help_debt is not None and help_debt < 0:
        raise ValueError("help_debt must be >= 0")
    if cash_deduction < 0:
        raise ValueError("cash_deduction must be >= 0")
    if year != 2027:
        raise ValueError("Only year=2027 (FY 2026/27) is available in this version")

    # Income tax via brackets
    breakdown: List[AUBracketDetail] = []
    it = 0.0
    for lower, upper, base, rate in _BRACKETS:
        lower_exclusive = 0 if lower == 0 else lower - 1
        if lower > 0 and income <= lower_exclusive:
            break
        chunk = min(income, upper if upper != float("inf") else income) - lower_exclusive
        chunk = max(0.0, chunk)
        if rate == 0.0:
            breakdown.append(AUBracketDetail(rate=0.0, income_in_bracket=chunk, tax_in_bracket=0.0))
            continue
        # Re-derive from base + marginal for clarity
        chunk_tax = chunk * rate
        it += chunk_tax
        breakdown.append(AUBracketDetail(rate=rate, income_in_bracket=chunk, tax_in_bracket=chunk_tax))

    # Medicare Levy with phase-in
    if income <= MEDICARE_PHASE_IN_LOWER:
        ml = 0.0
    elif income <= MEDICARE_PHASE_IN_UPPER:
        # s 7(2): the levy shall not exceed 10% of the excess
        ml = min(
            income * MEDICARE_RATE,
            (income - MEDICARE_PHASE_IN_LOWER) * MEDICARE_PHASE_IN_RATE,
        )
    else:
        ml = income * MEDICARE_RATE

    # HECS-HELP compulsory repayment
    hecs = 0.0
    if has_hecs_debt:
        if income <= HECS_FIRST_THRESHOLD:
            hecs = 0.0
        elif income <= HECS_SECOND_THRESHOLD:
            hecs = (income - HECS_FIRST_THRESHOLD) * HECS_FIRST_RATE
        elif income <= HECS_THIRD_THRESHOLD:
            hecs = (
                HECS_SECOND_BASE
                + (income - HECS_SECOND_THRESHOLD) * HECS_SECOND_RATE
            )
        else:
            hecs = income * HECS_TOP_RATE
        if help_debt is not None:
            hecs = min(hecs, help_debt)

    lito = min(it, _low_income_tax_offset(income))

    total_tax = it - lito + ml + hecs
    effective_rate = total_tax / income if income > 0 else 0.0
    take_home = income + cash_deduction - total_tax

    return AUIncomeTaxResult(
        gross_income=income,
        year=year,
        has_hecs_debt=has_hecs_debt,
        income_tax=it,
        medicare_levy=ml,
        hecs_repayment=hecs,
        total_tax=total_tax,
        effective_rate=effective_rate,
        take_home=take_home,
        bracket_breakdown=tuple(breakdown),
        low_income_tax_offset=lito,
    )
