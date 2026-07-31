"""YAML rule loader with the Norway-problem fix, strict validation,
and a stable SHA-256 content hash.

The Norway problem: YAML 1.1 parses these bare tokens as booleans:
    NO, no, No, N, n, false, False, FALSE, OFF, Off, off,
    YES, yes, Yes, Y, y, true, True, TRUE, ON, On, on
So a rules file that does:
    countries:
      NO: 0.25
parses as `{False: 0.25}` — the entire Norway ruleset silently
becomes unreachable. PyYAML's safe_load uses YAML 1.1 semantics and
will happily give you back `False` as the key.

Options to fix:
  1. Quote the country code — 'NO': 0.25. Fragile: the next
     engineer forgets.
  2. Use ruamel.yaml with YAML 1.2 semantics — bulkier dependency.
  3. Validate at load time that all country keys are 2-letter ISO
     strings, and reject anything else with a loud error.

We do option 3, always. That way even if someone writes:
    countries:
      NO: 0.25
we crash at load with:
    RulesetError: country key must be a 2-letter ISO code, got: False
which is impossible to misdiagnose.

See ../ADR.md for the incident that motivated this.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import yaml


ISO_CODE_RE = re.compile(r"^[A-Z]{2}$")
"""Two uppercase letters. ISO 3166-1 alpha-2 for countries; ISO 4217
alpha-2 subset for regions like EU."""


class RulesetError(ValueError):
    """Raised when a YAML rules file is structurally invalid or
    semantically wrong (unknown region reference, negative rate, etc)."""


@dataclass(frozen=True)
class Ruleset:
    """A loaded, validated, versioned collection of rules.

    All lookups go through Engine; you don't touch this dict directly."""

    version: str
    """Author-provided version string (semver, date, whatever). Purely
    for humans — the content_hash is what programs compare."""

    default_rate: float
    """Rate returned when no country and no region rule match."""

    regions: Mapping[str, "RegionRule"]
    """Region code → RegionRule. Countries can inherit from a region."""

    countries: Mapping[str, "CountryRule"]
    """ISO country code → CountryRule."""

    content_hash: str
    """SHA-256 of the canonicalized ruleset. Log this on every invoice
    so an auditor can reconstruct which rules were in force at time T."""


@dataclass(frozen=True)
class RegionRule:
    """Fallback rule for a region (e.g. EU, EEA)."""
    rate: float
    reduced_rates: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class CountryRule:
    """Country-specific rule. May reference a region for fallback."""
    rate: float
    """Standard rate for domestic B2C transactions."""

    region: str | None = None
    """Region code this country belongs to (e.g. 'EU'). Used only for
    fallback if this country's rule doesn't cover a specific case."""

    reduced_rates: Mapping[str, float] = field(default_factory=dict)
    """product_kind → reduced rate. e.g. {'books': 0.07}."""

    reverse_charge: bool = False
    """If True, cross-border B2B invoices to this country should
    apply reverse-charge (net 0% at source, buyer self-assesses)."""


# --------------------------------------------------------------- loading


def load_rules(path: str | Path) -> Ruleset:
    """Load and validate a YAML rules file. Raises RulesetError on
    any structural or semantic problem — never silently returns
    partial data."""
    raw_text = Path(path).read_text(encoding="utf-8")
    return _parse(raw_text)


def _parse(raw_text: str) -> Ruleset:
    try:
        raw = yaml.safe_load(raw_text)
    except yaml.YAMLError as e:
        raise RulesetError(f"invalid YAML: {e}") from e

    if not isinstance(raw, Mapping):
        raise RulesetError("top-level must be a mapping")

    version = raw.get("version")
    if not isinstance(version, str) or not version:
        raise RulesetError("'version' must be a non-empty string")

    default_rate = raw.get("default_rate")
    _check_rate(default_rate, "default_rate")

    regions = _parse_regions(raw.get("regions", {}))
    countries = _parse_countries(raw.get("countries", {}), regions)

    return Ruleset(
        version=version,
        default_rate=float(default_rate),
        regions=regions,
        countries=countries,
        content_hash=ruleset_hash(raw_text),
    )


def _parse_regions(node: Any) -> dict[str, RegionRule]:
    if not isinstance(node, Mapping):
        raise RulesetError("'regions' must be a mapping")
    out: dict[str, RegionRule] = {}
    for code, spec in node.items():
        _check_iso_code(code, "region")
        if not isinstance(spec, Mapping):
            raise RulesetError(f"region {code!r} must be a mapping")
        rate = spec.get("rate")
        _check_rate(rate, f"regions.{code}.rate")
        reduced = _parse_reduced(spec.get("reduced_rates"), f"regions.{code}")
        out[code] = RegionRule(rate=float(rate), reduced_rates=reduced)
    return out


def _parse_countries(node: Any, regions: Mapping[str, RegionRule]) -> dict[str, CountryRule]:
    if not isinstance(node, Mapping):
        raise RulesetError("'countries' must be a mapping")
    out: dict[str, CountryRule] = {}
    for code, spec in node.items():
        _check_iso_code(code, "country")
        if not isinstance(spec, Mapping):
            raise RulesetError(f"country {code!r} must be a mapping")
        rate = spec.get("rate")
        _check_rate(rate, f"countries.{code}.rate")

        region = spec.get("region")
        if region is not None:
            if not isinstance(region, str):
                raise RulesetError(f"countries.{code}.region must be a string")
            if region not in regions:
                raise RulesetError(f"countries.{code}.region references unknown region {region!r}")

        reduced = _parse_reduced(spec.get("reduced_rates"), f"countries.{code}")

        reverse_charge = spec.get("reverse_charge", False)
        if not isinstance(reverse_charge, bool):
            raise RulesetError(f"countries.{code}.reverse_charge must be true/false")

        out[code] = CountryRule(
            rate=float(rate),
            region=region,
            reduced_rates=reduced,
            reverse_charge=reverse_charge,
        )
    return out


def _parse_reduced(node: Any, ctx: str) -> dict[str, float]:
    if node is None:
        return {}
    if not isinstance(node, Mapping):
        raise RulesetError(f"{ctx}.reduced_rates must be a mapping")
    out: dict[str, float] = {}
    for product_kind, rate in node.items():
        if not isinstance(product_kind, str) or not product_kind:
            raise RulesetError(f"{ctx}.reduced_rates keys must be non-empty strings")
        _check_rate(rate, f"{ctx}.reduced_rates.{product_kind}")
        out[product_kind] = float(rate)
    return out


def _check_iso_code(value: Any, kind: str) -> None:
    """Rejects the Norway trap: `NO:` unquoted parses as False."""
    if isinstance(value, bool):
        raise RulesetError(
            f"{kind} key parsed as boolean {value!r} — probably the "
            "Norway problem (YAML 1.1 parses NO/YES as bool). "
            "Quote the code: 'NO': ... instead of NO: ..."
        )
    if not isinstance(value, str):
        raise RulesetError(f"{kind} key must be a 2-letter ISO code string, got {value!r}")
    if not ISO_CODE_RE.match(value):
        raise RulesetError(
            f"{kind} key must be 2 uppercase letters (ISO 3166-1 alpha-2 or ISO region), got {value!r}"
        )


def _check_rate(value: Any, ctx: str) -> None:
    if isinstance(value, bool):
        # bool is a subclass of int; catch True/False that PyYAML
        # sometimes produces from YAML 1.1 truthy tokens.
        raise RulesetError(f"{ctx} must be a numeric rate, got boolean {value!r}")
    if not isinstance(value, (int, float)):
        raise RulesetError(f"{ctx} must be a numeric rate, got {value!r}")
    if value < 0 or value > 1:
        raise RulesetError(
            f"{ctx} must be a decimal rate in [0, 1] (e.g. 0.19 for 19%), got {value}. "
            "Common mistake: writing 19 instead of 0.19."
        )


# --------------------------------------------------------------- hashing


def ruleset_hash(raw_text: str) -> str:
    """Stable SHA-256 hash of the ruleset text. Whitespace and
    line-ending normalized so a re-save without semantic change
    doesn't change the hash — which prevents spurious 'the rules
    changed' alerts."""
    canonical = "\n".join(line.rstrip() for line in raw_text.splitlines() if line.strip()) + "\n"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
