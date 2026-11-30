"""US retirement account calculators for 2026 and 2027.

Covers 401(k) traditional pre-tax and Roth IRA with MAGI phase-out.

Reference: IRS Notice 2025-67 (2026 limits), IRS Notice 2026-66 (2027 limits),
IRS Publication 590-A Worksheet 2-2 (reduced Roth IRA limit).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# 2026 contribution limits
# ---------------------------------------------------------------------------
_401K_ELECTIVE_DEFERRAL_LIMIT = 24_500
_401K_CATCH_UP_50_PLUS = 8_000
_401K_CATCH_UP_60_TO_63 = 11_250
_401K_ANNUAL_ADDITIONS_LIMIT = 72_000
_401K_ANNUAL_COMPENSATION_LIMIT = 360_000
_ROTH_LIMIT_UNDER_50 = 7_500
_ROTH_LIMIT_50_PLUS = 8_600         # includes $1,100 catch-up for 50+

# Roth IRA MAGI phase-out ranges for 2026
_ROTH_PHASEOUT = {
    "single": (153_000, 168_000),
    "married_jointly": (242_000, 252_000),
    "married_separately": (0, 10_000),       # always near-full phase-out
    "head_of_household": (153_000, 168_000),
    # Married filing separately, did not live with spouse at any time in the year
    # (Publication 590-A): same range as single.
    "married_separately_apart": (153_000, 168_000),
}

# Roth catch-up rule, section 414(v)(7)(A): catch-up contributions must be Roth
# when the prior year's FICA wages from that employer exceed this amount.
_ROTH_CATCH_UP_WAGE_THRESHOLD = 150_000

_LIMITS_BY_YEAR = {
    2026: {
        "elective": _401K_ELECTIVE_DEFERRAL_LIMIT,
        "catch_up_50": _401K_CATCH_UP_50_PLUS,
        "catch_up_60_63": _401K_CATCH_UP_60_TO_63,
        "additions": _401K_ANNUAL_ADDITIONS_LIMIT,
        "compensation": _401K_ANNUAL_COMPENSATION_LIMIT,
        "roth_catch_up_wages": _ROTH_CATCH_UP_WAGE_THRESHOLD,
        "ira_under_50": _ROTH_LIMIT_UNDER_50,
        "ira_50_plus": _ROTH_LIMIT_50_PLUS,
        "roth_phaseout": _ROTH_PHASEOUT,
    },
    2027: {
        "elective": 25_500,
        "catch_up_50": 8_500,
        "catch_up_60_63": 11_750,
        "additions": 75_000,
        "compensation": 375_000,
        "roth_catch_up_wages": 155_000,
        "ira_under_50": 7_500,
        "ira_50_plus": 8_600,
        "roth_phaseout": {
            "single": (158_000, 173_000),
            "married_jointly": (250_000, 260_000),
            "married_separately": (0, 10_000),
            "head_of_household": (158_000, 173_000),
            "married_separately_apart": (158_000, 173_000),
        },
    },
}


def _limits(year: int) -> dict:
    if year not in _LIMITS_BY_YEAR:
        raise ValueError(f"year must be one of {sorted(_LIMITS_BY_YEAR)}, got {year!r}")
    return _LIMITS_BY_YEAR[year]


def _401k_catch_up_limit(age: int, year: int = 2026) -> int:
    limits = _limits(year)
    if 60 <= age <= 63:
        return limits["catch_up_60_63"]
    if age >= 50:
        return limits["catch_up_50"]
    return 0


@dataclass(frozen=True)
class Traditional401kResult:
    """Result of a traditional 401(k) contribution analysis."""
    employee_contribution: float
    employer_contribution: float
    total_contribution: float
    employee_limit: float
    elective_deferral_limit: float
    catch_up_limit: float
    annual_additions_limit: float
    total_limit: float
    compensation_limit: float
    compensation_used: float
    is_employee_maxed: bool
    is_total_maxed: bool
    tax_savings_now: float          # estimated immediate tax savings (marginal bracket)
    marginal_rate_used: float
    age: int
    year: int = 2026
    roth_catch_up: float = 0.0      # part of the deferral that must be Roth

    def to_dict(self) -> dict:
        return {
            "employee_contribution": round(self.employee_contribution, 2),
            "employer_contribution": round(self.employer_contribution, 2),
            "total_contribution": round(self.total_contribution, 2),
            "employee_limit": self.employee_limit,
            "elective_deferral_limit": self.elective_deferral_limit,
            "catch_up_limit": self.catch_up_limit,
            "annual_additions_limit": self.annual_additions_limit,
            "total_limit": self.total_limit,
            "compensation_limit": self.compensation_limit,
            "compensation_used": self.compensation_used,
            "is_employee_maxed": self.is_employee_maxed,
            "is_total_maxed": self.is_total_maxed,
            "tax_savings_now": round(self.tax_savings_now, 2),
            "marginal_rate_used": self.marginal_rate_used,
            "age": self.age,
            "year": self.year,
            "roth_catch_up": round(self.roth_catch_up, 2),
        }


@dataclass(frozen=True)
class RothIRAResult:
    """Result of a Roth IRA contribution eligibility check."""
    requested_contribution: float
    effective_contribution: float   # after phase-out
    contribution_limit: float
    phase_out_factor: float         # 1.0 = fully eligible, 0.0 = fully phased out
    magi: float
    filing_status: str
    age: int
    phase_out_low: float
    phase_out_high: float
    year: int = 2026
    reduced_limit: float = 0.0      # limit after phase-out (Worksheet 2-2 line 8)

    def to_dict(self) -> dict:
        return {
            "requested_contribution": round(self.requested_contribution, 2),
            "effective_contribution": round(self.effective_contribution, 2),
            "contribution_limit": self.contribution_limit,
            "phase_out_factor": round(self.phase_out_factor, 6),
            "magi": round(self.magi, 2),
            "filing_status": self.filing_status,
            "age": self.age,
            "phase_out_low": self.phase_out_low,
            "phase_out_high": self.phase_out_high,
            "year": self.year,
            "reduced_limit": round(self.reduced_limit, 2),
        }


def traditional_401k(
    contribution: float,
    salary: float,
    employer_match_percent: float,
    employer_match_cap: float,
    age: int,
    marginal_tax_rate: float = 0.22,
    year: int = 2026,
    prior_year_fica_wages: Optional[float] = None,
) -> Traditional401kResult:
    """Analyse a traditional (pre-tax) 401(k) contribution for 2026 or 2027.

    The contribution is capped at the employee elective deferral limit and at
    the employee's pay.
    Employer match is computed as ``employer_match_percent`` of salary up to
    ``employer_match_cap`` percent of salary (e.g. 50% match up to 6% of salary).
    The §415 annual-additions limit is $72,000 for 2026 ($75,000 for 2027), or
    the employee's pay if that is lower, before catch-up contributions. Employer matching considers at most $360,000
    ($375,000 for 2027) of annual compensation.

    Tax savings are estimated using the supplied ``marginal_tax_rate`` on the
    employee contribution (pre-tax deferral reduces W-2 income by that amount).
    Catch-up contributions must be Roth, so they save no tax now, when the prior
    year's FICA wages from that employer were above $150,000 (for 2026;
    $155,000 for 2027).

    Args:
        contribution: Employee's desired annual contribution in USD.
        salary: Employee's annual gross salary.
        employer_match_percent: Employer matches this fraction of employee contribution
            (e.g. 0.50 = 50-cent-per-dollar match).
        employer_match_cap: Employer match applies only up to this % of salary
            (e.g. 0.06 = up to 6% of salary is matched).
        age: Employee's age; determines catch-up contribution eligibility.
        marginal_tax_rate: Estimated marginal federal rate for tax savings calc.
        year: 2026 or 2027.
        prior_year_fica_wages: Social Security wages from this employer in the
            previous calendar year. If omitted, ``salary`` is used as a proxy.

    Returns:
        Traditional401kResult.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = traditional_401k(10_000, 80_000, 0.50, 0.06, 35, 0.22)
        >>> r.employer_contribution
        2400.0
    """
    if contribution < 0:
        raise ValueError("contribution must be >= 0")
    if salary < 0:
        raise ValueError("salary must be >= 0")
    if not 0 <= employer_match_percent <= 1:
        raise ValueError("employer_match_percent must be between 0 and 1")
    if not 0 <= employer_match_cap <= 1:
        raise ValueError("employer_match_cap must be between 0 and 1")
    if age < 0:
        raise ValueError("age must be >= 0")
    if not 0 <= marginal_tax_rate < 1:
        raise ValueError("marginal_tax_rate must be between 0 and 1")

    if prior_year_fica_wages is not None and prior_year_fica_wages < 0:
        raise ValueError("prior_year_fica_wages must be >= 0")

    limits = _limits(year)
    catch_up_limit = _401k_catch_up_limit(age, year)
    employee_limit = limits["elective"] + catch_up_limit
    # 26 U.S.C. 415(c)(1): the lesser of the dollar limit and 100% of pay.
    # Catch-up sits outside that limit, 414(v)(3)(A).
    additions_limit = min(limits["additions"], salary)
    total_limit = additions_limit + catch_up_limit
    compensation_used = min(salary, limits["compensation"])
    employee_contrib = min(contribution, employee_limit, salary)

    employer_contrib = employer_match_percent * min(
        employee_contrib,
        compensation_used * employer_match_cap,
    )

    total = employee_contrib + employer_contrib
    if total > total_limit:
        # Reduce employer to stay within total limit
        employer_contrib = total_limit - employee_contrib
        total = total_limit

    wages = salary if prior_year_fica_wages is None else prior_year_fica_wages
    roth_catch_up = 0.0
    if wages > limits["roth_catch_up_wages"]:
        roth_catch_up = float(max(0.0, employee_contrib - limits["elective"]))
    tax_savings = (employee_contrib - roth_catch_up) * marginal_tax_rate

    return Traditional401kResult(
        employee_contribution=employee_contrib,
        employer_contribution=employer_contrib,
        total_contribution=total,
        employee_limit=float(employee_limit),
        elective_deferral_limit=float(limits["elective"]),
        catch_up_limit=float(catch_up_limit),
        annual_additions_limit=float(additions_limit),
        total_limit=float(total_limit),
        compensation_limit=float(limits["compensation"]),
        compensation_used=float(compensation_used),
        is_employee_maxed=(employee_contrib >= employee_limit),
        is_total_maxed=(total > 0 and total >= total_limit),
        tax_savings_now=tax_savings,
        marginal_rate_used=marginal_tax_rate,
        age=age,
        year=year,
        roth_catch_up=roth_catch_up,
    )


def roth_ira(
    contribution: float,
    age: int,
    magi: float,
    filing_status: str = "single",
    year: int = 2026,
) -> RothIRAResult:
    """Check Roth IRA contribution eligibility and phase-out for 2026 or 2027.

    The annual limit (age-dependent) is reduced pro rata within the MAGI
    phase-out range, rounded up to the nearest $10 and never below $200 while
    inside the range (Publication 590-A Worksheet 2-2). The allowed contribution
    is the lesser of the desired amount and that reduced limit. Taxable
    compensation and other IRA contributions, which can lower it further, are
    not modelled.

    MAGI phase-out ranges for 2026:
    - Single / HoH: $153,000 to $168,000
    - Married filing jointly: $242,000 to $252,000
    - Married filing separately: $0 to $10,000
    - Married filing separately and did not live with spouse at any time in the
      year: same as single ("married_separately_apart")

    2027: $158,000 to $173,000 and $250,000 to $260,000.

    Args:
        contribution: Desired contribution amount.
        age: Contributor's age; determines limit ($7,500 under 50, $8,600 at 50+).
        magi: Modified Adjusted Gross Income.
        filing_status: One of the four standard filing statuses, or
            "married_separately_apart".
        year: 2026 or 2027.

    Returns:
        RothIRAResult.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = roth_ira(7_500, 30, 160_500, "single")
        >>> round(r.phase_out_factor, 4)
        0.5
    """
    if contribution < 0:
        raise ValueError("contribution must be >= 0")
    if age < 0:
        raise ValueError("age must be >= 0")
    if magi < 0:
        raise ValueError("magi must be >= 0")
    limits = _limits(year)
    phaseouts = limits["roth_phaseout"]
    if filing_status not in phaseouts:
        raise ValueError(f"filing_status must be one of {sorted(phaseouts)}, got {filing_status!r}")

    limit = limits["ira_50_plus"] if age >= 50 else limits["ira_under_50"]

    low, high = phaseouts[filing_status]
    phaseout_range = high - low

    if magi <= low:
        factor = 1.0
    elif magi >= high:
        factor = 0.0
    else:
        factor = 1.0 - (magi - low) / phaseout_range

    if factor >= 1.0:
        reduced = float(limit)
    elif factor <= 0.0:
        reduced = 0.0
    else:
        raw = limit - limit * (magi - low) / phaseout_range
        reduced = max(200.0, math.ceil(raw / 10 - 1e-9) * 10.0)

    effective = min(contribution, reduced)

    return RothIRAResult(
        requested_contribution=contribution,
        effective_contribution=effective,
        contribution_limit=float(limit),
        phase_out_factor=factor,
        magi=magi,
        filing_status=filing_status,
        age=age,
        phase_out_low=float(low),
        phase_out_high=float(high),
        year=year,
        reduced_limit=reduced,
    )
