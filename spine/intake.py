"""Synthetic lead intake + qualification, written in-window 2026-12-11.

Qualification asks only for facts a roofer needs and refuses to invent
any of them: a lead missing required facts is NEEDS_INFO with the exact
questions still owed. No names, addresses, or phones are accepted into
the demo record at all -- synthetic geometry and scope facts only.

Present-but-nonsense facts are refused too (squares="banana", layers=-3,
solar="perhaps" do not qualify): they come back in `invalid` with what
was expected, never silently coerced into a geometry.
"""
from decimal import Decimal, InvalidOperation

QUESTIONS = {
    "roof_type": "Roof type/material?",
    "squares": "Squares, if known?",
    "layers": "How many layers?",
    "claim_or_retail": "Insurance claim or retail?",
    "solar": "Solar present? (yes/no)",
    "timeline": "Timeline?",
}
OPTIONAL = {"age_years": "Roof age?", "pitch": "Pitch/steep sections?",
            "deductible_known": "Deductible known?", "photos": "Photos offered?"}
EXPECTED = {
    "squares": "a positive number of squares, e.g. 32",
    "layers": "a whole number of layers from 1 to 5",
    "claim_or_retail": "'claim' or 'retail'",
    "solar": "'yes' or 'no'",
}


def _invalid(clean: dict) -> list:
    bad = []
    if "squares" in clean:
        try:
            sq = Decimal(clean["squares"])
            if not sq.is_finite() or sq <= 0 or sq > 1000:
                bad.append("squares")
        except InvalidOperation:
            bad.append("squares")
    if "layers" in clean:
        try:
            if not 1 <= int(clean["layers"]) <= 5:
                bad.append("layers")
        except ValueError:
            bad.append("layers")
    if clean.get("claim_or_retail", "retail").lower() not in {
            "claim", "retail", "insurance"}:
        bad.append("claim_or_retail")
    if clean.get("solar", "no").lower() not in {"yes", "no", "y", "n"}:
        bad.append("solar")
    return bad


def qualify(facts: dict) -> dict:
    clean = {k: str(v).strip()[:80] for k, v in facts.items()
             if (k in QUESTIONS or k in OPTIONAL) and str(v).strip()}
    missing = [k for k in QUESTIONS if not clean.get(k)]
    invalid = [k for k in _invalid(clean) if k not in missing]
    owed = [QUESTIONS[k] for k in missing] + [
        f"{QUESTIONS[k]} (got {clean[k]!r}; expected {EXPECTED[k]})"
        for k in invalid]
    if missing or invalid:
        rule = ("Missing or invalid required facts -> needs info; nothing "
                "estimated from invented geometry.")
    else:
        rule = ("All required qualification facts present -> qualified for "
                "a labeled, non-binding estimate context.")
    return {
        "status": "NEEDS_INFO" if (missing or invalid) else "QUALIFIED",
        "facts": clean,
        "missing": missing,
        "invalid": invalid,
        "questions_owed": owed,
        "rule": rule,
        "synthetic": True,
    }
