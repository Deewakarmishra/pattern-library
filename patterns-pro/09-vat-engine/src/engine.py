"""Resolution engine: given a transaction context, return the
applicable rate + why-this-rate provenance.

The fallback ladder, in order of specificity:
    1. Country-specific reduced_rate for this product_kind
    2. Country-specific standard rate
    3. Country-specific reverse_charge flag (returns 0.0, kind='reverse_charge')
    4. Region rule (via country.region backlink) reduced_rate then standard
    5. Ruleset default_rate

The engine returns a ResolutionResult with the matched source so
downstream (invoice generation, audit log) can prove *why* a given
rate was applied.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .loader import Ruleset


@dataclass(frozen=True)
class TaxContext:
    """The inputs required to resolve a rate.

    Deliberately small. Anything else your business logic needs
    (currency, invoice date, VAT ID validation) is orthogonal and
    lives in the caller. This engine's contract is one function:
    (country, product_kind, is_b2b, is_cross_border) → rate + why."""

    country: str
    """ISO 3166-1 alpha-2 code of the destination country."""

    product_kind: Optional[str] = None
    """Category for reduced-rate lookup, e.g. 'books', 'food'.
    None means: use the standard rate."""

    is_b2b: bool = False
    """True if buyer supplies a valid VAT ID. Combined with
    is_cross_border, triggers reverse-charge lookup."""

    is_cross_border: bool = False
    """True if the buyer's country differs from the seller's country.
    Reverse-charge only applies to cross-border B2B."""


@dataclass(frozen=True)
class ResolutionResult:
    rate: float
    """The rate to apply, as a decimal (0.19 = 19%)."""

    source: str
    """Which layer of the fallback ladder resolved this. One of:
    'country_reduced', 'country_standard', 'country_reverse_charge',
    'region_reduced', 'region_standard', 'default'."""

    detail: str
    """Human-readable trace, e.g. 'DE:reduced[books]' or 'default'.
    Log this alongside the rate on the invoice."""


class Engine:
    def __init__(self, ruleset: Ruleset) -> None:
        self._rs = ruleset

    def resolve(self, ctx: TaxContext) -> ResolutionResult:
        country = self._rs.countries.get(ctx.country)

        if country is not None:
            # Cross-border B2B reverse-charge takes precedence over
            # reduced rate — you don't apply a reduced rate on
            # something you're not charging tax on at all.
            if ctx.is_b2b and ctx.is_cross_border and country.reverse_charge:
                return ResolutionResult(
                    rate=0.0,
                    source="country_reverse_charge",
                    detail=f"{ctx.country}:reverse_charge(b2b_cross_border)",
                )

            if ctx.product_kind and ctx.product_kind in country.reduced_rates:
                return ResolutionResult(
                    rate=country.reduced_rates[ctx.product_kind],
                    source="country_reduced",
                    detail=f"{ctx.country}:reduced[{ctx.product_kind}]",
                )

            return ResolutionResult(
                rate=country.rate,
                source="country_standard",
                detail=f"{ctx.country}:standard",
            )

        # Country not explicitly defined. Try region backlink via
        # any country that happens to name the region — but that's
        # only relevant when we already have a country. Since we
        # don't, we fall through to region-if-country-code-matches-region
        # (rare) or default.
        region = self._rs.regions.get(ctx.country)
        if region is not None:
            if ctx.product_kind and ctx.product_kind in region.reduced_rates:
                return ResolutionResult(
                    rate=region.reduced_rates[ctx.product_kind],
                    source="region_reduced",
                    detail=f"{ctx.country}(region):reduced[{ctx.product_kind}]",
                )
            return ResolutionResult(
                rate=region.rate,
                source="region_standard",
                detail=f"{ctx.country}(region):standard",
            )

        return ResolutionResult(
            rate=self._rs.default_rate,
            source="default",
            detail=f"default (no rule for {ctx.country})",
        )
