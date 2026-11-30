"""UK income tax + National Insurance calculator for the 2026/27 tax year.

``year`` is the calendar year the tax year ends in, so 2027 means 2026/27.
year=2026 (2025/26) is still accepted for England, Wales and Northern Ireland,
where the income tax and National Insurance figures used here are unchanged.

Personal allowance taper:
    For income above £100,000 the personal allowance is reduced by £1 for every
    £2 of income over £100,000. It reaches zero at £125,140.

Reference (2026/27):
    https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2026-to-2027
    https://www.gov.uk/self-employed-national-insurance-rates
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List


# ---------------------------------------------------------------------------
# 2026/27 UK tax constants (England, Wales, Northern Ireland)
# ---------------------------------------------------------------------------
PERSONAL_ALLOWANCE = 12_570.0
BASIC_RATE = 0.20          # up to £37,700 above allowance
HIGHER_RATE = 0.40         # £37,701–£125,140 total income
ADDITIONAL_RATE = 0.45     # above £125,140

BASIC_RATE_BAND = 37_700.0          # width of basic-rate band
ADDITIONAL_RATE_THRESHOLD = 125_140.0

# National Insurance thresholds (employee Class 1)
NI_LOWER = 12_570.0         # Primary Threshold
NI_UPPER = 50_270.0         # Upper Earnings Limit
NI_RATE_MAIN = 0.08         # 8% on earnings between Lower and Upper
NI_RATE_UPPER = 0.02        # 2% above Upper

# Self-employed Class 4 (same 12,570 / 50,270 profit limits)
NI_CLASS4_RATE_MAIN = 0.06
NI_CLASS4_RATE_UPPER = 0.02

# Scottish income tax 2026/27: (name, upper bound of taxable income above the
# personal allowance, rate).
SCOTLAND_BANDS: list[tuple[str, float, float]] = [
    ("starter", 3_967.0, 0.19),
    ("basic", 16_956.0, 0.20),
    ("intermediate", 31_092.0, 0.21),
    ("higher", 62_430.0, 0.42),
    ("advanced", 125_140.0, 0.45),
    ("top", float("inf"), 0.48),
]

VALID_REGIONS = frozenset({"rest_of_uk", "scotland"})
VALID_EMPLOYMENT = frozenset({"employee", "self_employed"})


@dataclass(frozen=True)
class UKBracketDetail:
    """Single income-tax band contribution."""
    name: str
    rate: float
    income_in_band: float
    tax_in_band: float

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "rate": self.rate,
            "income_in_band": round(self.income_in_band, 2),
            "tax_in_band": round(self.tax_in_band, 2),
        }


@dataclass(frozen=True)
class UKIncomeTaxResult:
    """Result of a UK income tax + National Insurance calculation."""
    gross_income: float
    year: int
    personal_allowance_used: float
    taxable_income: float
    income_tax: float
    national_insurance: float
    total_tax: float
    effective_rate: float
    take_home: float
    bracket_breakdown: tuple  # tuple of UKBracketDetail
    region: str = "rest_of_uk"
    employment: str = "employee"

    def to_dict(self) -> dict:
        return {
            "gross_income": round(self.gross_income, 2),
            "year": self.year,
            "personal_allowance_used": round(self.personal_allowance_used, 2),
            "taxable_income": round(self.taxable_income, 2),
            "income_tax": round(self.income_tax, 2),
            "national_insurance": round(self.national_insurance, 2),
            "total_tax": round(self.total_tax, 2),
            "effective_rate": round(self.effective_rate, 6),
            "take_home": round(self.take_home, 2),
            "bracket_breakdown": [b.to_dict() for b in self.bracket_breakdown],
            "region": self.region,
            "employment": self.employment,
        }


def calculate(
    income: float,
    year: int = 2027,
    region: str = "rest_of_uk",
    employment: str = "employee",
) -> UKIncomeTaxResult:
    """Compute UK income tax and National Insurance for 2026/27.

    Personal allowance taper (income > £100,000):
        effective_allowance = max(0, PERSONAL_ALLOWANCE - (income - 100_000) / 2),
        rounded up to a whole pound (HMRC PAYE13080)

    Income tax bands (applied to income above effective personal allowance):
        Basic rate  20%: up to £37,700
        Higher rate 40%: £37,701 to £125,140 total income
        Additional  45%: above £125,140 total income

    Scottish taxpayers use the six Scottish bands (19/20/21/42/45/48%) on
    non-savings, non-dividend income. National Insurance is the same UK-wide.

    National Insurance:
        employee (Class 1):      8% on 12,570 to 50,270, then 2%
        self_employed (Class 4): 6% on 12,570 to 50,270, then 2%
    Class 1 is charged per pay period; this is the annual equivalent for one
    job with even pay. People over State Pension age do not pay it.

    Args:
        income: Gross annual income in GBP.
        year: 2027 (2026/27), or 2026 (2025/26, rest_of_uk only).
        region: "rest_of_uk" (England, Wales, Northern Ireland) or "scotland".
        employment: "employee" (Class 1 NI) or "self_employed" (Class 4 NI).

    Returns:
        UKIncomeTaxResult.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = calculate(30_000)
        >>> round(r.income_tax, 2)
        3486.0
    """
    if income < 0:
        raise ValueError("income must be >= 0")
    if year not in (2026, 2027):
        raise ValueError("year must be 2027 (2026/27) or 2026 (2025/26)")
    if region not in VALID_REGIONS:
        raise ValueError(f"region must be one of {sorted(VALID_REGIONS)}, got {region!r}")
    if employment not in VALID_EMPLOYMENT:
        raise ValueError(
            f"employment must be one of {sorted(VALID_EMPLOYMENT)}, got {employment!r}"
        )
    if region == "scotland" and year != 2027:
        raise ValueError("Scottish bands are only available for year=2027 (2026/27)")

    # Personal allowance — taper above £100K
    taper_threshold = 100_000.0
    if income > taper_threshold:
        reduction = (income - taper_threshold) / 2.0
        # HMRC PAYE13080: pence in an allowance are rounded to the pound above.
        pa = float(math.ceil(max(0.0, PERSONAL_ALLOWANCE - reduction)))
    else:
        pa = PERSONAL_ALLOWANCE

    taxable = max(0.0, income - pa)

    # Income tax bands
    breakdown: List[UKBracketDetail] = []
    it = 0.0

    if region == "scotland":
        bands = SCOTLAND_BANDS
    else:
        # The additional-rate threshold is a total-income figure; the allowance
        # is fully tapered away by then, so the taxable-income bound is the
        # threshold less whatever allowance is left.
        bands = [
            ("basic", BASIC_RATE_BAND, BASIC_RATE),
            ("higher", ADDITIONAL_RATE_THRESHOLD - pa, HIGHER_RATE),
            ("additional", float("inf"), ADDITIONAL_RATE),
        ]

    lower = 0.0
    for name, upper, rate in bands:
        chunk = min(taxable, upper) - lower
        if chunk > 0:
            t = chunk * rate
            it += t
            breakdown.append(UKBracketDetail(name, rate, chunk, t))
        lower = upper

    if employment == "self_employed":
        ni_main, ni_upper = NI_CLASS4_RATE_MAIN, NI_CLASS4_RATE_UPPER
    else:
        ni_main, ni_upper = NI_RATE_MAIN, NI_RATE_UPPER
    ni = 0.0
    if income > NI_LOWER:
        main_band = min(income, NI_UPPER) - NI_LOWER
        ni += main_band * ni_main
    if income > NI_UPPER:
        ni += (income - NI_UPPER) * ni_upper

    total_tax = it + ni
    effective_rate = total_tax / income if income > 0 else 0.0
    take_home = income - total_tax

    return UKIncomeTaxResult(
        gross_income=income,
        year=year,
        personal_allowance_used=pa,
        taxable_income=taxable,
        income_tax=it,
        national_insurance=ni,
        total_tax=total_tax,
        effective_rate=effective_rate,
        take_home=take_home,
        bracket_breakdown=tuple(breakdown),
        region=region,
        employment=employment,
    )
