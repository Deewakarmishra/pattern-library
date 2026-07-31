# ADR — Country-scoped policy rules engine ("VAT engine")

**Status:** Adopted (pattern-09, v1.0).
**Extracted from:** [invoice-intelligence-hub](https://github.com/Deewakarmishra/invoice-intelligence-hub) — `src/iih/vat/`.

## Context

Any business that invoices across borders needs country-specific rules — most obviously for VAT/GST, but the same shape applies to withholding-tax rates, KYC tiers, shipping-cost tables, feature-flag jurisdictions, disclosure requirements. These rules:

- Change frequently (tax authorities update rates, new reduced-rate categories get added, Brexit happens).
- Are subject to audit — a customer or regulator will ask, months later, "what was your rate schedule when this invoice was issued?"
- Have complex fallback semantics — country → region → default is common; country → union → global is another shape.
- Are the sort of thing non-engineers (tax counsel, accountants) reasonably want to review directly, so a YAML or similar declarative file is the right substrate — not code.

Storing rates as `IF country == "DE" ELIF country == "FR" ...` scattered through the codebase is the anti-pattern. So is a database table without version history. This pattern gives you a declarative file, strict validation, a stable content hash for audits, and a small resolver with an explicit fallback ladder.

## Decision

**Three files, one contract.**

**A YAML rules file** (`example/vat_rules.yaml`) with three top-level sections: `default_rate`, `regions`, `countries`. Every country can optionally reference a region for fallback and can define per-`product_kind` reduced rates.

**A loader** (`src/loader.py`) that:
1. Parses the YAML with `yaml.safe_load`.
2. Validates every country and region key is a 2-letter uppercase ISO code string. This is where the Norway trap dies.
3. Validates every rate is a numeric decimal in `[0, 1]`. Catches the "wrote 19 instead of 0.19" bug at load time.
4. Validates every `country.region` reference resolves to a defined region. Catches typos at load time.
5. Computes a whitespace-normalized SHA-256 content hash. Log this on every invoice.
6. Returns an immutable `Ruleset` dataclass. No caller ever mutates the loaded rules.

**A resolution engine** (`src/engine.py`) with a single method `resolve(TaxContext) -> ResolutionResult` that walks the fallback ladder in a fixed order and returns both the applicable rate *and* a `source` field naming which layer of the ladder produced it — so downstream audit logs can reconstruct not just the rate but *why*.

## The Norway problem (why this pattern exists)

YAML 1.1 — the spec PyYAML implements — parses these bare tokens as booleans:

```
NO, no, No, N, n, false, False, FALSE, OFF, Off, off,
YES, yes, Yes, Y, y, true, True, TRUE, ON, On, on
```

So a naive rules file:

```yaml
countries:
  NO: 0.25
  YES: 0.15
```

parses as:

```python
{'countries': {False: 0.25, True: 0.15}}
```

The entire Norway ruleset — plus Yemen (`YE` is fine but `YES` isn't a country) — becomes unreachable. The engine falls back to default_rate for every Norwegian invoice. You don't notice until your Norwegian accountant asks "why are we charging 0% VAT to consumers in Oslo?" three months later, at which point you owe the Norwegian tax authority interest on every underpaid invoice in the intervening quarter.

This is a real incident. It's happened at more than one company. It's been [written up](https://hitchdev.com/strictyaml/why/implicit-typing-removed/) as one of the canonical reasons to prefer StrictYAML.

**We fix it three ways at once:**

1. Every country code in the example YAML is quoted. Convention says "quote them all so no one forgets Norway."
2. The loader validates that every country/region key is a 2-letter uppercase string. `False` is not that, so it fails loud with a message that literally says "probably the Norway problem."
3. The loader also checks that keys don't parse as booleans specifically, so the error message can call out the trap by name.

Belt, braces, and a message the next engineer will actually understand.

## Why not the alternatives

- **Store rates in a database table.** Reasonable, but you lose the audit-log property that "the file at commit X was in force at time T." A DB row can be silently updated; a committed file cannot. If you *do* choose the DB approach, at minimum add a `history` table and a `content_hash` column so the audit story works.
- **Encode rates in code.** Works until the first time a non-engineer needs to update a rate. Then it doesn't.
- **Use JSON instead of YAML.** JSON has no Norway problem, no anchors, no comments. It's a fine choice if your rules-authors are comfortable editing JSON. YAML is easier for tax counsel to review because comments explain *why* a rate is what it is.
- **Use StrictYAML.** Works — it removes YAML's implicit typing entirely. But it's a heavier dependency and every rate becomes a string you have to cast. The validation-at-load-time approach here achieves the same safety with plain PyYAML.
- **Call a tax API (Avalara, TaxJar, Stripe Tax) instead.** Absolutely the right choice at scale. This pattern is for the case *before* you're willing to depend on an external service for every invoice: startups, internal tools, embedded systems, or the fallback path when the tax API is down.

## Why a content hash

Every invoice you issue is defensible if you can answer, months later, "what was the rate schedule when we issued this?" A version string like `"2026.06"` is a promise but not a proof. The SHA-256 content hash IS the proof:

```python
invoice.vat_ruleset_version = rules.version         # "2026.06"
invoice.vat_ruleset_hash    = rules.content_hash    # "b8b801ff..."
```

Given the hash, you can reconstruct the exact rules file from your git history and re-run the resolution to prove you charged the correct rate. If someone in the future ships a rules file that changes a rate but forgets to bump the version, the hash still catches it.

We normalize whitespace and blank lines before hashing so trivial reformats (an editor adds a trailing newline, an engineer removes blank lines) don't produce spurious "the rules changed" alerts. Substantive change → hash changes. Reformat → hash stays.

## Consequences

**Positive.**
- Non-engineers can read, review, and even edit rules directly.
- Bad rules are impossible to load — the process crashes at startup, not at first invoice.
- Every invoice has an audit-safe pointer back to the exact rules that produced its rate.
- The fallback ladder is explicit and provable — every `ResolutionResult.source` names which layer resolved.
- Zero external dependencies beyond PyYAML — no DB, no cache, no service.

**Negative.**
- The rules file grows linearly with countries. At ~50 countries this is fine; at 200+ jurisdictions with per-product-kind rates, consider a database.
- Reloading is process-scoped — you rebuild the `Ruleset` at startup. To pick up a mid-day rate change, you restart the process. This is normally what you want (auditable step-change) but be aware of it.
- The engine's `TaxContext` is intentionally small. Real VAT law needs to know a lot more (VAT ID validity, invoice date for retroactive rate changes, distance-selling thresholds). This pattern is the *shape*, not the complete VAT code. Layer more logic on top.

## What NOT to change if you fork this

- Do not remove the boolean check in the loader. That's the Norway-problem guard. Deleting it re-introduces the exact bug this pattern exists to fix.
- Do not skip the rate range validation. `0.19` and `19` are the same number as far as YAML is concerned; the range check is your only line of defense.
- Do not add a mutable "override this rate temporarily" API. If a rate needs to change, edit the file and redeploy — audit trail preserved. In-memory overrides are how you end up unable to explain a rate to an auditor.
- Do not remove the `content_hash` from the `Ruleset`. Even if you don't use it today, you'll want it the first time an auditor asks.

## Provenance

Distilled from `invoice-intelligence-hub/src/iih/vat/`, which additionally handles: retroactive rate changes with effective dates, VAT ID validation via VIES, distance-selling threshold rules (post-2021 EU B2C), and OSS/IOSS scheme routing. Those are all correct extensions to this pattern in your app; a template deliberately omits them because their correctness depends on your business's specific VAT-registration profile.
