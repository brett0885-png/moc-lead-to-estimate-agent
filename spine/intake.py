"""Synthetic lead intake + qualification, written in-window 2026-12-11.

Qualification asks only for facts a roofer needs and refuses to invent
any of them: a lead missing required facts is NEEDS_INFO with the exact
questions still owed. No names, addresses, or phones are accepted into
the demo record at all -- synthetic geometry and scope facts only.
"""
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

def qualify(facts: dict) -> dict:
    clean = {k: str(v).strip()[:80] for k, v in facts.items()
             if k in QUESTIONS or k in OPTIONAL}
    missing = [k for k in QUESTIONS if not clean.get(k)]
    return {
        "status": "NEEDS_INFO" if missing else "QUALIFIED",
        "facts": clean,
        "missing": missing,
        "questions_owed": [QUESTIONS[k] for k in missing],
        "rule": ("Missing required facts -> needs info; nothing estimated "
                 "from invented geometry." if missing else
                 "All required qualification facts present -> qualified for "
                 "a labeled, non-binding estimate context."),
        "synthetic": True,
    }
