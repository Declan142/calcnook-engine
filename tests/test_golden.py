"""Shared golden cases: the TypeScript engine on calcnook.com reads the same file.

The JSON is byte-identical in both repos and each suite pins its SHA-256, so a
rate cannot be changed on one side only. Expected values come from the published
tables named in each case's ``source``.
"""

import hashlib
import json
from pathlib import Path

import pytest

from calcnook.core.islamic import halal_screen, zakat
from calcnook.countries.au import income_tax as au
from calcnook.countries.ca import income_tax as ca
from calcnook.countries.sa import end_of_service_gratuity, vat, zakat_citizen
from calcnook.countries.uk import income_tax as uk
from calcnook.countries.us import income_tax as us, retirement_accounts

GOLDEN = Path(__file__).parent / "golden" / "engine-golden.json"
GOLDEN_SHA256 = "6e81bbc5e6c07add88b7de9559d45e3d74d9c661eda75ab2fa0cf4266490f14a"

FUNCTIONS = {
    "us_income_tax": us.calculate,
    "uk_income_tax": uk.calculate,
    "au_income_tax": au.calculate,
    "ca_income_tax": ca.calculate,
    "us_401k": retirement_accounts.traditional_401k,
    "us_roth_ira": retirement_accounts.roth_ira,
    "sa_gratuity": end_of_service_gratuity.calculate,
    "sa_zakat": zakat_citizen.calculate,
    "sa_vat": vat.calculate,
    "zakat": zakat.calculate,
    "halal_screen": halal_screen.screen,
}

# golden key -> Python attribute, where they differ
ALIASES = {
    ("sa_gratuity", "gratuity"): "gratuity_sar",
    ("sa_gratuity", "accrued_full"): "accrued_gratuity_full",
    ("zakat", "nisab_threshold"): "nisab_threshold_used",
}

CASES = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]


def test_golden_file_is_the_shared_copy():
    assert hashlib.sha256(GOLDEN.read_bytes()).hexdigest() == GOLDEN_SHA256


def test_every_function_has_cases():
    assert {c["fn"] for c in CASES} == set(FUNCTIONS)


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c['fn']}-{c['args']}")
def test_golden(case):
    fn = FUNCTIONS[case["fn"]]
    if case.get("expect_error"):
        with pytest.raises(ValueError):
            fn(**case["args"])
        return
    result = fn(**case["args"])
    for key, expected in case["expect"].items():
        actual = getattr(result, ALIASES.get((case["fn"], key), key))
        if isinstance(expected, bool):
            assert actual is expected, key
        else:
            assert actual == pytest.approx(expected, abs=0.0051), key
