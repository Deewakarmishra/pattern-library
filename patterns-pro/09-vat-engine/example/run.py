"""End-to-end demo of the VAT engine.

Run with:
    pip install -r requirements.txt
    PYTHONPATH=. python example/run.py

Loads example/vat_rules.yaml and resolves 8 different scenarios.
No database required — pure Python + YAML.
"""

from __future__ import annotations

from pathlib import Path

from src.engine import Engine, TaxContext
from src.loader import load_rules


def main() -> None:
    rules = load_rules(Path(__file__).parent / "vat_rules.yaml")
    engine = Engine(rules)

    print(f"Loaded ruleset version {rules.version}")
    print(f"Content hash: {rules.content_hash[:16]}... (log this on every invoice)")
    print(f"Countries defined: {sorted(rules.countries.keys())}")
    print()

    scenarios = [
        ("Germany, standard product, domestic B2C",
         TaxContext(country="DE")),
        ("Germany, books (reduced rate)",
         TaxContext(country="DE", product_kind="books")),
        ("Germany, cross-border B2B (reverse-charge)",
         TaxContext(country="DE", is_b2b=True, is_cross_border=True)),
        ("Norway, food (reduced rate) — the Norway problem is fixed",
         TaxContext(country="NO", product_kind="food")),
        ("Norway, cross-border B2B — no reverse-charge configured",
         TaxContext(country="NO", is_b2b=True, is_cross_border=True)),
        ("Hungary, medicine (highest reduced difference)",
         TaxContext(country="HU", product_kind="medicine")),
        ("UK, books (0% zero-rated, post-Brexit)",
         TaxContext(country="GB", product_kind="books")),
        ("Wakanda (unknown country) — falls back to default",
         TaxContext(country="WK")),
    ]

    for label, ctx in scenarios:
        result = engine.resolve(ctx)
        pct = f"{result.rate * 100:.2f}%"
        print(f"  {label}")
        print(f"      rate={pct:<8} source={result.source:<26} trace={result.detail}")


if __name__ == "__main__":
    main()
