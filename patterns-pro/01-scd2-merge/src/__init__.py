"""SCD Type 2 dimension loader — idempotent MERGE with late-arriving update support.

This is a drop-in template. Copy this whole package into your project,
rename the dimension_table and natural_key to match your schema, edit
the tracked_columns list, and you're done.

See ../README.md for the full walkthrough of what/why/tradeoffs and
../ADR.md for the incidents that shaped the design.

Commercial license — see repo root LICENSE. Not MIT.
"""

from __future__ import annotations

from .loader import Scd2Config, Scd2Loader, Scd2Result

__all__ = ["Scd2Config", "Scd2Loader", "Scd2Result"]
