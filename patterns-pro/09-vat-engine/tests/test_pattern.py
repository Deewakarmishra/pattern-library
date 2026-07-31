"""Behavior tests for the VAT rules engine.

Properties, in order of importance:

    1. The Norway problem — unquoted NO/YES/etc must fail loudly
       at load time, not silently produce a bool-keyed ruleset.
    2. Rate validation — numbers outside [0, 1] rejected at load.
    3. Unknown-region references rejected at load, not at resolution.
    4. Fallback ladder resolves in correct order:
         country reduced → country standard → country reverse_charge
         → region reduced → region standard → default
    5. Reverse-charge only triggers for cross-border B2B, not domestic
       and not B2C.
    6. Content hash is stable across whitespace / trailing newlines,
       and changes when substance changes.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.engine import Engine, TaxContext
from src.loader import Ruleset, RulesetError, load_rules, ruleset_hash


EXAMPLE_YAML = Path(__file__).resolve().parent.parent / "example" / "vat_rules.yaml"


def _yaml(text: str) -> Ruleset:
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as f:
        f.write(text)
        path = f.name
    return load_rules(path)


# 1. Norway problem


def test_unquoted_NO_rejected_at_load() -> None:
    bad = """
version: "1"
default_rate: 0.0
countries:
  NO:
    rate: 0.25
"""
    with pytest.raises(RulesetError) as exc:
        _yaml(bad)
    msg = str(exc.value).lower()
    assert "norway" in msg or "boolean" in msg, f"error must name the Norway trap, got: {exc.value}"


def test_quoted_NO_loads_correctly() -> None:
    good = """
version: "1"
default_rate: 0.0
countries:
  'NO':
    rate: 0.25
"""
    rs = _yaml(good)
    assert "NO" in rs.countries
    assert rs.countries["NO"].rate == 0.25


def test_unquoted_YES_also_caught() -> None:
    bad = """
version: "1"
default_rate: 0.0
countries:
  YES:
    rate: 0.15
"""
    with pytest.raises(RulesetError):
        _yaml(bad)


# 2. Rate validation


def test_rate_above_1_rejected() -> None:
    bad = """
version: "1"
default_rate: 0.0
countries:
  'DE':
    rate: 19
"""
    with pytest.raises(RulesetError) as exc:
        _yaml(bad)
    assert "decimal" in str(exc.value).lower() or "19" in str(exc.value)


def test_negative_rate_rejected() -> None:
    bad = """
version: "1"
default_rate: 0.0
countries:
  'DE':
    rate: -0.05
"""
    with pytest.raises(RulesetError):
        _yaml(bad)


def test_missing_default_rate_rejected() -> None:
    bad = """
version: "1"
countries:
  'DE':
    rate: 0.19
"""
    with pytest.raises(RulesetError):
        _yaml(bad)


# 3. Unknown region reference


def test_unknown_region_rejected() -> None:
    bad = """
version: "1"
default_rate: 0.0
countries:
  'DE':
    rate: 0.19
    region: 'MARS'
"""
    with pytest.raises(RulesetError) as exc:
        _yaml(bad)
    assert "MARS" in str(exc.value)


# 4-5. Resolution ladder


def _example_engine() -> Engine:
    return Engine(load_rules(EXAMPLE_YAML))


def test_country_standard_rate() -> None:
    r = _example_engine().resolve(TaxContext(country="DE"))
    assert r.rate == 0.19
    assert r.source == "country_standard"


def test_country_reduced_rate_for_product_kind() -> None:
    r = _example_engine().resolve(TaxContext(country="DE", product_kind="books"))
    assert r.rate == 0.07
    assert r.source == "country_reduced"


def test_reverse_charge_triggers_for_cross_border_b2b() -> None:
    r = _example_engine().resolve(TaxContext(country="DE", is_b2b=True, is_cross_border=True))
    assert r.rate == 0.0
    assert r.source == "country_reverse_charge"


def test_reverse_charge_does_not_trigger_for_domestic_b2b() -> None:
    r = _example_engine().resolve(TaxContext(country="DE", is_b2b=True, is_cross_border=False))
    assert r.rate == 0.19
    assert r.source == "country_standard"


def test_reverse_charge_does_not_trigger_for_cross_border_b2c() -> None:
    r = _example_engine().resolve(TaxContext(country="DE", is_b2b=False, is_cross_border=True))
    assert r.rate == 0.19


def test_unknown_country_falls_back_to_default() -> None:
    r = _example_engine().resolve(TaxContext(country="WK"))  # Wakanda
    assert r.rate == 0.0
    assert r.source == "default"


def test_norway_reduced_food_rate() -> None:
    r = _example_engine().resolve(TaxContext(country="NO", product_kind="food"))
    assert r.rate == 0.15
    assert "NO" in r.detail


def test_uk_zero_rated_books() -> None:
    r = _example_engine().resolve(TaxContext(country="GB", product_kind="books"))
    assert r.rate == 0.0
    assert r.source == "country_reduced"


# 6. Content hashing stability


def test_hash_is_stable_across_whitespace() -> None:
    a = "version: '1'\ndefault_rate: 0.0\n"
    b = "version: '1'\n\n\ndefault_rate: 0.0\n"  # extra blank lines
    c = "version: '1'  \ndefault_rate: 0.0  \n"  # trailing whitespace
    assert ruleset_hash(a) == ruleset_hash(b) == ruleset_hash(c)


def test_hash_changes_on_substantive_change() -> None:
    a = "version: '1'\ndefault_rate: 0.0\n"
    b = "version: '1'\ndefault_rate: 0.01\n"
    assert ruleset_hash(a) != ruleset_hash(b)


def test_ruleset_carries_hash() -> None:
    rs = load_rules(EXAMPLE_YAML)
    assert len(rs.content_hash) == 64  # sha256 hex
    assert rs.content_hash == ruleset_hash(EXAMPLE_YAML.read_text(encoding="utf-8"))
