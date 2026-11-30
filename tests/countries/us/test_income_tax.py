"""Tests for US federal income tax 2026 (Rev. Proc. 2025-32) and 2027 (Rev. Proc. 2026-35)."""

import pytest

from calcnook.countries.us import income_tax


def test_single_60k():
    # 60,000 - 16,100 standard deduction = 43,900 taxable
    # 1,240 + 12% of (43,900 - 12,400) = 1,240 + 3,780 = 5,020
    r = income_tax.calculate(60_000, "single")
    assert r.filing_status == "single"
    assert r.year == 2026
    assert round(r.taxable_income, 2) == 43_900.0
    assert round(r.tax_owed, 2) == pytest.approx(5020.0)


def test_mfj_100k():
    # 100,000 - 32,200 standard deduction = 67,800 taxable
    # 2,480 + 12% of (67,800 - 24,800) = 2,480 + 5,160 = 7,640
    r = income_tax.calculate(100_000, "married_jointly")
    assert r.taxable_income == 67_800.0
    assert round(r.tax_owed, 2) == pytest.approx(7640.0)
    assert r.marginal_rate == 0.12


def test_high_earner_single():
    r = income_tax.calculate(700_000, "single")
    assert r.marginal_rate == 0.37
    assert r.effective_rate < 0.37
    assert r.tax_owed > 0


def test_edge_at_bracket():
    # taxable income exactly at first bracket boundary for single
    # gross = 12,400 + 16,100 = 28,500, so taxable = 12,400
    r = income_tax.calculate(28_500, "single")
    assert round(r.taxable_income, 2) == 12_400.0
    assert r.marginal_rate == 0.10


def test_head_of_household():
    r = income_tax.calculate(50_000, "head_of_household")
    assert r.filing_status == "head_of_household"
    assert r.year == 2026


def test_married_separately():
    r = income_tax.calculate(80_000, "married_separately")
    assert r.filing_status == "married_separately"


def test_zero_income():
    r = income_tax.calculate(0, "single")
    assert r.tax_owed == 0.0
    assert r.effective_rate == 0.0


def test_effective_rate_less_than_marginal():
    r = income_tax.calculate(200_000, "single")
    assert r.effective_rate < r.marginal_rate


def test_to_dict():
    r = income_tax.calculate(80_000, "single")
    d = r.to_dict()
    assert "tax_owed" in d
    assert "bracket_breakdown" in d
    assert isinstance(d["bracket_breakdown"], list)
    assert d["filing_status"] == "single"


def test_invalid_filing_status():
    with pytest.raises(ValueError, match="filing_status"):
        income_tax.calculate(50_000, "joint")


def test_audit_worked_examples():
    # Rev. Proc. 2025-32 tables applied by hand
    assert income_tax.calculate(75_000, "single").tax_owed == pytest.approx(7_670.0)
    assert income_tax.calculate(150_000, "married_jointly").tax_owed == pytest.approx(15_340.0)
    assert income_tax.calculate(700_000, "married_separately").tax_owed == pytest.approx(214_125.25)
    assert income_tax.calculate(16_000, "single").tax_owed == 0.0


def test_2027_tables():
    # 75,000 - 16,600 = 58,400; 5,987 + 22% of (58,400 - 52,025) = 7,389.50
    r = income_tax.calculate(75_000, "single", year=2027)
    assert r.year == 2027
    assert r.tax_owed == pytest.approx(7_389.50)


def test_invalid_year():
    with pytest.raises(ValueError, match="year"):
        income_tax.calculate(50_000, "single", year=2025)


def test_negative_income():
    with pytest.raises(ValueError, match="income"):
        income_tax.calculate(-1, "single")
