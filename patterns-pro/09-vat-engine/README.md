# Pattern 09 — Country-scoped policy rules engine ("VAT engine")

A declarative YAML rules file + strict loader + tiny resolver for anything with country-specific fallback semantics. Extracted from a 27-country VAT engine; the shape works for withholding tax, shipping tables, KYC tiers, and jurisdiction feature flags.

Includes the **Norway problem** fix, which is the whole reason this pattern exists as a distinct artifact.

## What you get

- `src/loader.py` — YAML loader with 2-letter-ISO validation, decimal-rate range check, unknown-region-reference check, and stable SHA-256 content hash.
- `src/engine.py` — `resolve(TaxContext) → ResolutionResult` with an explicit fallback ladder (country reduced → country standard → reverse-charge → region reduced → region standard → default) and a `source` field naming which layer resolved.
- `example/vat_rules.yaml` — 7 illustrative countries (DE, FR, NL, NO, HU, GB, US) plus the EU region, with the Norway trap already avoided by convention.
- `example/run.py` — runnable demo. `python example/run.py` prints 8 scenarios with rate + trace.
- `tests/` — 18 pytest cases, no docker required. Covers Norway-trap rejection, unquoted-YES also caught, rate-range validation, unknown-region rejection, every layer of the fallback ladder, and content-hash stability across whitespace.
- `ADR.md` — the full Norway-problem incident write-up and every design choice justified.

## When to use this pattern

- You issue invoices, tax filings, disclosures, or any output where the *what* depends on *where*.
- Non-engineers (tax counsel, accountants, compliance) need to review or edit the rules directly.
- Audit / regulator asks "what were your rules at time T for country X?" is a plausible future question.
- The rules change often enough that a code deploy per change is unpleasant.

More broadly: any time you find yourself writing `if country == "DE" ...` more than twice, this is the right shape.

## When NOT to use this pattern

- You're already integrated with a tax API (Avalara, TaxJar, Stripe Tax). Use the API. This pattern is for the case *before* that dependency is justified, or the fallback path when the API is down.
- Your rules aren't country-scoped. If the axis of variation is customer segment, product SKU, or subscription tier, a rules engine is still right — but this specific loader/validator combo assumes country codes.
- You need runtime rate changes without a restart. The loader is startup-time. You can add a file-watcher, but re-verify the audit story before you do — an auditable step-change is often *better* than a rolling live-update.

## The Norway problem, in one sentence

`NO:` in unquoted YAML parses as `False:` — silently making Norway's entire ruleset unreachable — and this loader crashes at startup with a message that literally says "probably the Norway problem" so the next engineer doesn't spend three days debugging it. See [`ADR.md`](ADR.md) § "The Norway problem" for the full incident.

## How it works (30-second version)

```yaml
# vat_rules.yaml
version: "2026.06"
default_rate: 0.00

regions:
  'EU':
    rate: 0.20
    reduced_rates: {books: 0.05}

countries:
  'DE':
    rate: 0.19
    region: 'EU'
    reduced_rates: {books: 0.07, food: 0.07}
    reverse_charge: true
  'NO':  # QUOTED. Always. Every time.
    rate: 0.25
    reduced_rates: {food: 0.15}
```

```python
from src.loader import load_rules
from src.engine import Engine, TaxContext

rules = load_rules("vat_rules.yaml")
engine = Engine(rules)

r = engine.resolve(TaxContext(country="DE", product_kind="books"))
# r.rate    == 0.07
# r.source  == "country_reduced"
# r.detail  == "DE:reduced[books]"

# Log this alongside every invoice for audit:
invoice.vat_ruleset_version = rules.version         # "2026.06"
invoice.vat_ruleset_hash    = rules.content_hash    # "b8b801ff..."
```

## How to adapt it to your system

1. **Rename the concept.** If you're using this for withholding-tax or shipping, `TaxContext` and `vat_rules.yaml` are just names. Rename them in your fork.
2. **Extend `TaxContext` with your own fields.** Currency, invoice date, VAT ID, customer tier — anything the resolution should switch on. Keep the resolver small; complex business logic wraps it, not inside.
3. **Add your countries and rates.** Every country key MUST be a quoted string. Every rate MUST be a decimal in `[0, 1]`. The loader will yell at you if you break either.
4. **Wire up the content hash to your invoice/output.** Persist both `rules.version` (human-readable) and `rules.content_hash` (audit-proof) on every issued document.
5. **Optional: add a startup healthcheck.** Load the rules file at process start; if `load_rules` raises `RulesetError`, refuse to serve traffic. Better to fail on deploy than on first invoice.

## Tradeoffs

| For | Against |
|---|---|
| Non-engineers can review and edit rules directly | Rules file grows linearly with jurisdictions |
| Broken rules fail loudly at startup, not at first invoice | Startup-time reload only — no live updates |
| Every invoice has an audit-safe pointer back to rules-at-time-T | Real VAT law is larger than any engine you'll build |
| Explicit `source` on every resolution — provable "why this rate?" | If your problem isn't country-scoped, another shape fits better |
| Zero infra: PyYAML + Python only, no DB | At 200+ jurisdictions, consider a database |

## Try it in 5 seconds

No docker required — this pattern is pure Python + YAML.

```
pip install -r requirements.txt
PYTHONPATH=. python example/run.py
```

Prints 8 scenarios. Then:

```
PYTHONPATH=. pytest tests/ -v
```

18 tests, all pass in ~0.1 seconds. Verified locally.

## Provenance

Distilled from `invoice-intelligence-hub/src/iih/vat/`, which additionally handles retroactive rate changes with effective dates, live VIES VAT-ID validation, EU distance-selling thresholds, and OSS/IOSS scheme routing. Those are correct extensions to this pattern in *your* app; a template deliberately omits them.

See [`ADR.md`](ADR.md) for the full "Norway problem" incident write-up.

## License

Commercial per-buyer license. See [`../../LICENSE`](../../LICENSE) at the library root.
