"""Pattern 09 — Country-scoped VAT (or any policy) rules engine.

Two entry points:

    load_rules(path)  — reads YAML, validates it, returns a Ruleset
                        with a stable content hash you can log.
    Engine(ruleset).resolve(...)  — looks up the rule for a given
                                    transaction, applying the fallback
                                    ladder (country → region → default).

The name says "VAT" because that's where the pattern was extracted
from, but the shape works for anything with per-country / per-region
policy fallback: withholding tax, shipping rules, KYC tiers, feature
flags gated by jurisdiction.
"""

from .loader import Ruleset, RulesetError, load_rules, ruleset_hash
from .engine import Engine, ResolutionResult, TaxContext

__all__ = [
    "Ruleset",
    "RulesetError",
    "load_rules",
    "ruleset_hash",
    "Engine",
    "ResolutionResult",
    "TaxContext",
]
