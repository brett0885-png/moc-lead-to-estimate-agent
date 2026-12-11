"""Estimate as CONTEXT only, traceable line by line.

Basis label, exactly: "Carrier Xactimate reference (State Farm, Oct 2026)"
-- NOT the company's retail book. S-1 synthetic geometry on file is only
32 SQ, 1 layer, no solar, so only square-based lines those facts support
are computed. Lines needing LF/EA counts, waste %, or a second layer are
excluded and named. Tax/O&P are not computed: material tax needs a
labor/material split we do not have, and O&P qualification is not on file.
Nothing is invented to make the total look complete.
"""
from decimal import Decimal

BASIS = "Carrier Xactimate reference (State Farm, Oct 2026)"
SQUARES = Decimal("32")
# Unit prices from the demo data sheet section B (pre-existing input).
SQ_LINES = [("Tear-off", Decimal("69.36")),
            ("Laminated comp shingles", Decimal("278.56")),
            ("30# felt", Decimal("48.35"))]
EXCLUDED = [
    "Remove additional layer ($16.12/SQ): excluded -- S-1 is 1 layer",
    "Drip edge, starter, valley metal, ridge vent, hip/ridge cap, step "
    "flashing (LF lines): excluded -- no LF geometry on file",
    "Pipe jack, power attic vent, turtle vent, rain cap/storm collar, "
    "R&R exhaust cap (EA lines): excluded -- no component counts on file",
    "Waste: excluded -- no waste % in S-1 geometry",
    "Material tax / O&P: not computed -- no labor/material split, "
    "O&P qualification not on file",
]
GAPS = ["No retail rate card (M1)", "No labor/material split (M2)",
        "No code items claimed (M8)", "Xactimate price-list ID unknown (M5)"]
J1_PER_SQ = Decimal("665.10")  # anonymized anchor: 59 SQ, $39,241.04 all-in
J1_TOTAL, J1_SQ = Decimal("39241.04"), Decimal("59")
TOLERANCE_PCT = Decimal("10")


def estimate_s1() -> dict:
    lines = [{"item": n, "qty": SQUARES, "unit": "SQ", "unit_price": p,
              "amount": (SQUARES * p).quantize(Decimal("0.01"))}
             for n, p in SQ_LINES]
    subtotal = sum((l["amount"] for l in lines), Decimal("0"))
    per_sq = (subtotal / SQUARES).quantize(Decimal("0.01"))
    delta = ((per_sq - J1_PER_SQ) / J1_PER_SQ * 100).quantize(Decimal("0.1"))
    return {
        "lead": "S-1 (synthetic geometry: 32 SQ, 1 layer, no solar)",
        "basis": BASIS + " -- NOT the retail book",
        "lines": lines, "subtotal_lines_only": subtotal, "per_sq": per_sq,
        "anchor": f"J1 anonymized anchor ${J1_PER_SQ}/SQ all-in "
                  f"(59 SQ, ${J1_TOTAL:,} total; single data point)",
        "cross_check": (
            f"Line-only ${per_sq}/SQ is {delta}% vs the J1 all-in anchor -- "
            f"OUTSIDE the +/-{TOLERANCE_PCT}% tolerance, as expected: this "
            "subtotal omits every LF/EA line, waste, tax and O&P (named "
            "below). It is context, not a customer total, and is flagged, "
            "not hidden."),
        "excluded": EXCLUDED, "gaps": GAPS,
        "non_binding": True,
    }
