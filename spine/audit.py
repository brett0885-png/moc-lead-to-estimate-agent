"""Scope-completeness audit context (synthetic S-2), in-window 2026-12-11.

Flags classic misses as named gaps. It prices nothing: solar detach/reset
has no public price in the basis, steep/high needs geometry, and component
counts are seen-only. A gap is named, never absorbed into a total.
"""
import csv
import io


def audit_s2() -> dict:
    return {
        "lead": "S-2 (synthetic: hail claim, carrier estimate exists, solar present, steep sections flagged)",
        "flags": [
            "Solar detach/reset must be its own lines -- price = GAP, not invented",
            "Steep/high charges: geometry flagged, quantities NOT on file -- measure, do not assume",
            "Component counts (pipe jacks, vents, flashing): seen-only; paper counts are not ground truth",
            "Contract-total reconciliation: any difference is named as a gap, never absorbed",
            "Carrier reference is not the retail book; draft is non-binding",
        ],
        "destination": "Human approval queue. No .ESX claim; CSV context only for fast entry into a licensed seat.",
        "priced": False,
    }


def estimate_csv(est: dict) -> str:
    """Proper CSV (quoted by the csv module, not by hand)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["item", "qty", "unit", "unit_price", "amount", "basis"])
    for l in est["lines"]:
        w.writerow([l["item"], l["qty"], l["unit"], l["unit_price"],
                    l["amount"], est["basis"]])
    w.writerow(["LINE-ONLY SUBTOTAL (gaps named in UI)", "", "", "",
                est["subtotal_lines_only"], "non-binding context"])
    return buf.getvalue()
