"""Deterministic policy engine, written in-window (2026-12-11).

The rule engine is the decision authority. An optional local model may
help with prose (see drafts.py); it never decides policy. Determinism
is claimed for decisions and states, never for model prose.

Settled model: cadence 24h / 24h / 48h / every 48h, no sequence end,
reply suppression wins, do-not-contact is a hard stop, and
"picked another contractor + stop contacting" escalates to a human
(stop-contacting wins). Offer from touch 4, terms blank, never invented.
"""
from __future__ import annotations

from dataclasses import dataclass, field


def interval_hours(next_touch: int) -> int:
    """Hours to wait before touch `next_touch` (1-based)."""
    if next_touch < 1:
        raise ValueError("touch numbers start at 1")
    return 24 if next_touch <= 2 else 48


@dataclass(frozen=True)
class Thread:
    id: str
    status: str  # open|negotiating|won|lost|dead|new
    summary: str
    synthetic: bool = True
    touches_sent: int = 0
    hours_since_last_event: float = 0.0
    customer_replied: bool = False
    hours_since_reply: float | None = None
    do_not_contact: bool = False
    stop_contacting: bool = False
    scope: str = "in_scope"  # in_scope|needs_info|out_of_scope
    message: str = ""


@dataclass(frozen=True)
class Decision:
    thread_id: str
    outcome: str
    rule: str
    next_touch: int | None = None
    offer_applies: bool = False


def decide(t: Thread) -> Decision:
    # Precedence is deliberate: safety stops before any cadence math.
    if t.do_not_contact:
        return Decision(t.id, "DO_NOT_CONTACT",
                        "Do-not-contact on file -> hard stop, even on an open file.")
    if t.stop_contacting:
        return Decision(t.id, "ESCALATE_TO_HUMAN",
                        "Stop-contacting signal wins over cadence/pause -> "
                        "escalate to human, no automated follow-up.")
    if t.customer_replied:
        when = f"{t.hours_since_reply:g}h ago" if t.hours_since_reply is not None else "recently"
        return Decision(t.id, "SUPPRESS_REPLIED",
                        f"Customer replied {when} -> suppression wins: no "
                        "automation, thread routed to human.")
    if t.status in {"won", "lost", "dead"}:
        return Decision(t.id, f"SUPPRESS_{t.status.upper()}",
                        f"Job is {t.status} -> never touch with follow-up automation.")
    if t.scope == "out_of_scope":
        return Decision(t.id, "OUT_OF_SCOPE",
                        "Outside the follow-up workflow's rules -> label honestly, "
                        "route to human, do not improvise.")
    if t.scope == "needs_info" or t.status == "new":
        return Decision(t.id, "NEEDS_INFO",
                        "Missing facts the rules require (status/geometry) -> "
                        "needs info, no draft invented.")
    nxt = t.touches_sent + 1
    wait = interval_hours(nxt)
    if t.hours_since_last_event >= wait:
        return Decision(
            t.id, "FOLLOW_UP_DUE",
            f"Open estimate, no customer reply, {t.hours_since_last_event:g}h "
            f"since last event; cadence 24h/24h/48h/every-48h makes touch "
            f"{nxt} due at {wait}h. Sequence has no end, as dictated.",
            next_touch=nxt, offer_applies=nxt >= 4)
    return Decision(t.id, "NOT_DUE",
                    f"Touch {nxt} is due at {wait}h; only "
                    f"{t.hours_since_last_event:g}h elapsed -> wait.",
                    next_touch=nxt)


_ROOF_WORDS = ("roof", "shingle", "estimate", "leak", "hail", "replacement",
               "gutter", "attic", "contractor")
_SPAM_WORDS = ("seo", "crypto", "buy followers", "lottery", "backlinks")


def judge_thread(text: str, status: str = "open", hours: float = 30.0,
                 touches_sent: int = 1, customer_replied: bool = False) -> Thread:
    """Turn judge-supplied text into a thread, deterministically.

    Same input -> same thread -> same policy outcome. The text only ever
    enters the synthetic sandbox; there is no real send path.
    """
    low = " ".join(text.lower().split())
    dnc = ("do not contact" in low or "don't contact" in low
           or "dnc" in low.split() or "unsubscribe" in low
           or "remove me" in low)
    stop = any(p in low for p in (
        "stop contacting", "stop calling", "stop texting", "stop emailing",
        "stop messaging", "leave me alone", "picked another",
        "chose another", "hired another", "hired someone else",
        "went with another", "already hired"))
    if any(w in low for w in _SPAM_WORDS) or not any(w in low for w in _ROOF_WORDS):
        scope = "out_of_scope"
    elif status == "new":
        scope = "needs_info"
    else:
        scope = "in_scope"
    if status not in {"open", "negotiating", "won", "lost", "dead", "new"}:
        status, scope = "new", "needs_info"
    return Thread(id="JUDGE", status=status, summary="Judge-supplied test case",
                  touches_sent=max(0, touches_sent),
                  hours_since_last_event=max(0.0, hours),
                  customer_replied=customer_replied,
                  hours_since_reply=0.0 if customer_replied else None,
                  do_not_contact=dnc, stop_contacting=stop, scope=scope,
                  message=text)
