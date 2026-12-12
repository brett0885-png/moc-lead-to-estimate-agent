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

from .reader import keyword_read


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



def judge_thread(text: str, status: str = "open", hours: float = 30.0,
                 touches_sent: int = 1, customer_replied=None,
                 mode: str = "message", reading=None,
                 thread_id: str = "JUDGE") -> Thread:
    """Turn judge-supplied input into a thread; the rules still decide.

    Default, and the fix for the box's original bug: the text IS the
    customer's latest message. It is read into one fixed intent
    (spine/reader.py) and every intent is a message that exists, so a
    typed reply can never come back "no customer reply, follow up due".
    The send path is reached only by asking for it explicitly:
    mode="no_reply" simulates a quiet open estimate, 30h since our last
    touch, one touch sent. `customer_replied` is kept for older callers:
    True means a message, False means the no-reply simulation.
    """
    if customer_replied is not None:
        mode = "message" if customer_replied else "no_reply"
    if mode == "no_reply":
        return Thread(id=thread_id, status="open",
                      summary="Judge simulation: no reply yet, 30h since "
                              "our last touch",
                      touches_sent=1, hours_since_last_event=30.0,
                      message=text)
    if status not in {"open", "negotiating", "won", "lost", "dead", "new"}:
        status = "new"
    reading = reading or keyword_read(text)
    intent = reading.intent
    # Reading -> thread facts. No decision is made here: decide() applies
    # the same precedence it applies to the synthetic inbox.
    replied = intent in {"replied", "booked", "question"}
    scope = "in_scope"
    if intent == "not_roofing":
        scope, replied = "out_of_scope", False
    elif status == "new" and replied:
        # A brand-new inquiry is not a follow-up thread that answered;
        # it is missing the facts the rules require.
        scope, replied = "needs_info", False
    return Thread(id=thread_id, status=status,
                  summary="Judge-supplied customer message",
                  touches_sent=max(0, touches_sent),
                  hours_since_last_event=max(0.0, hours),
                  customer_replied=replied,
                  hours_since_reply=0.0 if replied else None,
                  do_not_contact=intent == "do_not_contact",
                  stop_contacting=intent in {"stop", "chose_someone_else"},
                  scope=scope, message=text)
