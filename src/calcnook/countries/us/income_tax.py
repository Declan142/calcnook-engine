"""US federal income tax calculator for tax years 2026 and 2027.

Reference: IRS Rev. Proc. 2025-32 (2026) and Rev. Proc. 2026-35 (2027).
https://www.irs.gov/pub/irs-drop/rp-25-32.pdf
https://www.irs.gov/pub/irs-drop/rp-26-35.pdf

Uses the basic standard deduction only. The additional standard deduction for
age 65+ or blindness, and all other deductions and credits, are not modelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List


# ---------------------------------------------------------------------------
# Tax brackets: (upper_bound, rate) on taxable income. Last entry bound = inf.
# 2026: Rev. Proc. 2025-32 section 4.01 tables 1-4 (standard deduction 4.14).
# 2027: Rev. Proc. 2026-35 (same tables).
# ---------------------------------------------------------------------------
_BRACKETS: dict[str, list[tuple[float, float]]] = {
    "single": [
        (12_400, 0.10),
        (50_400, 0.12),
        (105_700, 0.22),
        (201_775, 0.24),
        (256_225, 0.32),
        (640_600, 0.35),
        (float("inf"), 0.37),
    ],
    "married_jointly": [
        (24_800, 0.10),
        (100_800, 0.12),
        (211_400, 0.22),
        (403_550, 0.24),
        (512_450, 0.32),
        (768_700, 0.35),
        (float("inf"), 0.37),
    ],
    "married_separately": [
        (12_400, 0.10),
        (50_400, 0.12),
        (105_700, 0.22),
        (201_775, 0.24),
        (256_225, 0.32),
        (384_350, 0.35),
        (float("inf"), 0.37),
    ],
    "head_of_household": [
        (17_700, 0.10),
        (67_450, 0.12),
        (105_700, 0.22),
        (201_750, 0.24),
        (256_200, 0.32),
        (640_600, 0.35),
        (float("inf"), 0.37),
    ],
}

_STANDARD_DEDUCTION: dict[str, float] = {
    "single": 16_100,
    "married_jointly": 32_200,
    "married_separately": 16_100,
    "head_of_household": 24_150,
}

_BRACKETS_2027: dict[str, list[tuple[float, float]]] = {
    "single": [
        (12_800, 0.10),
        (52_025, 0.12),
        (109_125, 0.22),
        (208_325, 0.24),
        (264_550, 0.32),
        (661_375, 0.35),
        (float("inf"), 0.37),
    ],
    "married_jointly": [
        (25_600, 0.10),
        (104_050, 0.12),
        (218_250, 0.22),
        (416_650, 0.24),
        (529_100, 0.32),
        (793_650, 0.35),
        (float("inf"), 0.37),
    ],
    "married_separately": [
        (12_800, 0.10),
        (52_025, 0.12),
        (109_125, 0.22),
        (208_325, 0.24),
        (264_550, 0.32),
        (396_825, 0.35),
        (float("inf"), 0.37),
    ],
    "head_of_household": [
        (18_250, 0.10),
        (69_650, 0.12),
        (109_100, 0.22),
        (208_300, 0.24),
        (264_550, 0.32),
        (661_350, 0.35),
        (float("inf"), 0.37),
    ],
}

_STANDARD_DEDUCTION_2027: dict[str, float] = {
    "single": 16_600,
    "married_jointly": 33_200,
    "married_separately": 16_600,
    "head_of_household": 24_925,
}

_BRACKETS_BY_YEAR = {2026: _BRACKETS, 2027: _BRACKETS_2027}
_STANDARD_DEDUCTION_BY_YEAR = {
    2026: _STANDARD_DEDUCTION,
    2027: _STANDARD_DEDUCTION_2027,
}

VALID_FILING_STATUSES = frozenset(_BRACKETS.keys())


@dataclass(frozen=True)
class BracketDetail:
    """Single bracket contribution."""
    rate: float
    taxed_in_bracket: float
    tax_in_bracket: float

    def to_dict(self) -> dict:
        return {
            "rate": self.rate,
            "taxed_in_bracket": round(self.taxed_in_bracket, 2),
            "tax_in_bracket": round(self.tax_in_bracket, 2),
        }


@dataclass(frozen=True)
class USIncomeTaxResult:
    """Result of a US federal income tax calculation."""
    gross_income: float
    filing_status: str
    year: int
    taxable_income: float
    tax_owed: float
    effective_rate: float
    marginal_rate: float
    bracket_breakdown: tuple  # tuple of BracketDetail

    def to_dict(self) -> dict:
        return {
            "gross_income": round(self.gross_income, 2),
            "filing_status": self.filing_status,
            "year": self.year,
            "taxable_income": round(self.taxable_income, 2),
            "tax_owed": round(self.tax_owed, 2),
            "effective_rate": round(self.effective_rate, 6),
            "marginal_rate": self.marginal_rate,
            "bracket_breakdown": [b.to_dict() for b in self.bracket_breakdown],
        }


def calculate(
    income: float,
    filing_status: str,
    year: int = 2026,
) -> USIncomeTaxResult:
    """Compute US federal income tax for the given income and filing status.

    Applies the standard deduction to arrive at taxable income, then runs
    progressive bracket calculation. Does NOT include AMT, NIIT, FICA, or
    state taxes.

    Brackets and standard deduction are the published IRS figures for the year.

    Args:
        income: Gross annual income in USD.
        filing_status: One of "single", "married_jointly", "married_separately",
            "head_of_household".
        year: Tax year, 2026 or 2027. Other years raise ValueError.

    Returns:
        USIncomeTaxResult with full breakdown.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = calculate(60_000, "single")
        >>> round(r.tax_owed, 2)
        5020.0
    """
    if income < 0:
        raise ValueError("income must be >= 0")
    if filing_status not in VALID_FILING_STATUSES:
        raise ValueError(
            f"filing_status must be one of {sorted(VALID_FILING_STATUSES)}, "
            f"got {filing_status!r}"
        )
    if year not in _BRACKETS_BY_YEAR:
        raise ValueError(f"year must be one of {sorted(_BRACKETS_BY_YEAR)}, got {year!r}")

    std_deduction = _STANDARD_DEDUCTION_BY_YEAR[year][filing_status]
    taxable = max(0.0, income - std_deduction)

    brackets = _BRACKETS_BY_YEAR[year][filing_status]
    breakdown: List[BracketDetail] = []
    tax = 0.0
    prev_bound = 0.0
    marginal_rate = brackets[0][1]

    for bound, rate in brackets:
        if taxable <= prev_bound:
            break
        chunk = min(taxable, bound) - prev_bound
        if chunk <= 0:
            prev_bound = bound
            continue
        tax_chunk = chunk * rate
        tax += tax_chunk
        breakdown.append(BracketDetail(rate=rate, taxed_in_bracket=chunk, tax_in_bracket=tax_chunk))
        marginal_rate = rate
        prev_bound = bound

    effective_rate = tax / income if income > 0 else 0.0

    return USIncomeTaxResult(
        gross_income=income,
        filing_status=filing_status,
        year=year,
        taxable_income=taxable,
        tax_owed=tax,
        effective_rate=effective_rate,
        marginal_rate=marginal_rate,
        bracket_breakdown=tuple(breakdown),
    )
