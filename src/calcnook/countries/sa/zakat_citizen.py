"""Saudi citizen / GCC national Zakat estimator (ZATCA-collected).

IMPORTANT: SIMPLIFIED ESTIMATOR ONLY:
    This module applies the zakat rate to the caller-supplied zakat_base. It is a
    simplified estimator. Real ZATCA zakat computation is significantly more
    complex: the zakat base equals adjusted equity + long-term liabilities
    minus fixed assets minus deferred costs minus certain investments, all per
    ZATCA regulations and GAAP-to-Zakat adjustments. Taxpayers must submit the
    official ZATCA Zakat Return. Consult ZATCA (zatca.gov.sa) for actual filing.

Rate: Implementing Regulations for Zakat Collection (Ministerial Decision 1007
of 19/08/1445H, as amended by 1248 of 11/10/1446H), Article 15. 2.5% for a Hijri
year; for any other fiscal year, 2.5% / days in the Hijri year x days in the
fiscal year.
https://zatca.gov.sa/en/RulesRegulations/Documents/ZAKAT%20COLLECTION.pdf
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

ZAKAT_RATE = 0.025  # for one Hijri year
HIJRI_YEAR_DAYS = 354  # divisor in ZATCA's guideline examples


@dataclass(frozen=True)
class SAZakatCitizenResult:
    """Result of a Saudi citizen Zakat estimation."""
    zakat_base: float
    zakat_due: float
    rate: float
    disclaimer: str

    def to_dict(self) -> dict:
        return {
            "zakat_base": round(self.zakat_base, 2),
            "zakat_due": round(self.zakat_due, 2),
            "rate": self.rate,
            "disclaimer": self.disclaimer,
        }


_DISCLAIMER = (
    "SIMPLIFIED ESTIMATOR: Article 15 zakat rate on the supplied zakat_base. "
    "Real ZATCA zakat base = adjusted equity + long-term liabilities "
    "- fixed assets - deferred costs - certain investments. "
    "Consult ZATCA (zatca.gov.sa) for official filing."
)


def calculate(
    zakat_base: float,
    fiscal_year_days: Optional[int] = None,
    hijri_year_days: int = HIJRI_YEAR_DAYS,
) -> SAZakatCitizenResult:
    """Estimate ZATCA-collected Zakat for Saudi / GCC nationals.

    This applies the Article 15 rate to the supplied ``zakat_base``: 2.5% for a
    Hijri year, or a day-count rate when ``fiscal_year_days`` is given.
    The actual ZATCA zakat base differs significantly from book equity and
    requires full financial statements. Use this for quick estimates only.

    Args:
        zakat_base: Caller-computed zakat-eligible base amount in SAR.
        fiscal_year_days: Days in the fiscal year when it is not a Hijri year
            (365 for an ordinary Gregorian year). Omit for a Hijri year.
        hijri_year_days: Days in the Hijri year, 354 by default.

    Returns:
        SAZakatCitizenResult.

    Raises:
        ValueError: if zakat_base is negative.

    Example:
        >>> r = calculate(1_000_000)
        >>> r.zakat_due
        25000.0
    """
    if zakat_base < 0:
        raise ValueError("zakat_base must be >= 0")

    if fiscal_year_days is not None and fiscal_year_days <= 0:
        raise ValueError("fiscal_year_days must be > 0")
    if hijri_year_days <= 0:
        raise ValueError("hijri_year_days must be > 0")

    rate = ZAKAT_RATE
    if fiscal_year_days is not None:
        rate = ZAKAT_RATE / hijri_year_days * fiscal_year_days
    zakat_due = zakat_base * rate

    return SAZakatCitizenResult(
        zakat_base=zakat_base,
        zakat_due=zakat_due,
        rate=rate,
        disclaimer=_DISCLAIMER,
    )
