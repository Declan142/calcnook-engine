"""Saudi Arabia End of Service Award (EOSG) calculator.

Based on the Saudi Labor Law published by HRSD, Articles 2, 80 and 84-87:
https://www.hrsd.gov.sa/sites/default/files/2023-02/Labor.pdf
https://www.hrsd.gov.sa/en/knowledge-centre/articles/317

Accrual (Article 84), on the last wage:
    - First 5 years: half a month's wage per year
    - After 5 years: one month's wage per year

The wage is the basic wage plus all other due increases. Only commissions,
sales percentages and similar variable components can be excluded, and only by
agreement (Article 86).

Entitlement by end_reason:
    - "termination": 100% of the accrued award
    - "resignation" (Article 85):
        under 2 years:              nothing
        2 years up to and incl. 5:  one third
        over 5 and under 10 years:  two thirds
        10 years or more:           full award
    - "article_80": dismissal for one of the Article 80 causes, no award
    - "article_87": force majeure, or a woman ending the contract within six
      months of marriage or three months of giving birth, full award
"""

from __future__ import annotations

from dataclasses import dataclass

VALID_END_REASONS = frozenset({"termination", "resignation", "article_80", "article_87"})


@dataclass(frozen=True)
class SAGratuityResult:
    """Result of a Saudi EOSG calculation."""
    monthly_basic_salary: float
    years_of_service: float
    end_reason: str
    accrued_gratuity_full: float    # 100% entitlement before modifier
    entitlement_factor: float       # 0, 1/3, 2/3, or 1.0
    gratuity_sar: float             # final payable amount
    formula_note: str
    fixed_allowances: float = 0.0   # monthly due allowances counted in the wage
    monthly_wage: float = 0.0       # basic + fixed_allowances

    def to_dict(self) -> dict:
        return {
            "monthly_basic_salary": round(self.monthly_basic_salary, 2),
            "years_of_service": round(self.years_of_service, 4),
            "end_reason": self.end_reason,
            "accrued_gratuity_full": round(self.accrued_gratuity_full, 2),
            "entitlement_factor": round(self.entitlement_factor, 6),
            "gratuity_sar": round(self.gratuity_sar, 2),
            "formula_note": self.formula_note,
            "fixed_allowances": round(self.fixed_allowances, 2),
            "monthly_wage": round(self.monthly_wage, 2),
        }


def calculate(
    monthly_basic_salary: float,
    years_of_service: float,
    end_reason: str = "termination",
    fixed_allowances: float = 0.0,
) -> SAGratuityResult:
    """Compute the Saudi end-of-service award under Articles 84-87.

    Full accrual formula:
        wage = monthly_basic_salary + fixed_allowances
        first_5_gratuity = min(years, 5) * (wage / 2)
        beyond_5_gratuity = max(0, years - 5) * wage
        accrued_full = first_5_gratuity + beyond_5_gratuity

    Resignation entitlement factor:
        under 2y       0.0
        2y to 5y       1/3 (exactly 5 years is still one third)
        over 5y to 10y 2/3
        10y+           1.0

    Termination by the employer pays in full unless it is under Article 80.

    Args:
        monthly_basic_salary: Monthly basic wage in SAR.
        years_of_service: Total years of service (fractional years accepted).
        end_reason: "termination", "resignation", "article_80" or "article_87".
        fixed_allowances: Monthly due allowances (housing, transport and so on)
            that are part of the last wage, in SAR.

    Returns:
        SAGratuityResult.

    Raises:
        ValueError: if inputs are invalid.

    Example:
        >>> r = calculate(5_000, 3, "resignation")
        >>> round(r.gratuity_sar, 2)
        2500.0
    """
    if monthly_basic_salary < 0:
        raise ValueError("monthly_basic_salary must be >= 0")
    if years_of_service < 0:
        raise ValueError("years_of_service must be >= 0")
    if fixed_allowances < 0:
        raise ValueError("fixed_allowances must be >= 0")
    if end_reason not in VALID_END_REASONS:
        raise ValueError(f"end_reason must be one of {sorted(VALID_END_REASONS)}, got {end_reason!r}")

    # Full accrual (100% baseline)
    years_first = min(years_of_service, 5.0)
    years_extra = max(0.0, years_of_service - 5.0)

    wage = monthly_basic_salary + fixed_allowances
    accrued = (years_first * wage / 2.0) + (years_extra * wage)

    # Entitlement factor
    if end_reason == "termination":
        factor = 1.0
        note = "termination_full_entitlement"
    elif end_reason == "article_80":
        factor = 0.0
        note = "article_80_no_award"
    elif end_reason == "article_87":
        factor = 1.0
        note = "article_87_full_award"
    else:
        # Resignation
        if years_of_service < 2.0:
            factor = 0.0
            note = "resignation_under_2_years_no_gratuity"
        elif years_of_service <= 5.0:
            factor = 1.0 / 3.0
            note = "resignation_2_to_5_years_one_third"
        elif years_of_service < 10.0:
            factor = 2.0 / 3.0
            note = "resignation_5_to_10_years_two_thirds"
        else:
            factor = 1.0
            note = "resignation_10_plus_years_full"

    gratuity = accrued * factor

    return SAGratuityResult(
        monthly_basic_salary=monthly_basic_salary,
        years_of_service=years_of_service,
        end_reason=end_reason,
        accrued_gratuity_full=accrued,
        entitlement_factor=factor,
        gratuity_sar=gratuity,
        formula_note=note,
        fixed_allowances=fixed_allowances,
        monthly_wage=wage,
    )
