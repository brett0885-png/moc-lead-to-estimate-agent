"""Four-state action machine.

PROPOSED -> APPROVED -> EXECUTED -> INDEPENDENTLY VERIFIED.
Approval outcomes: approve, deny, deny-with-reason (the reason returns
to the proposer; a corrected draft re-enters at PROPOSED). An unanswered
approval auto-denies on timeout -- never a pending yes. The fourth state
is reachable only through verifier.verify() reading the receiving
stores; this module cannot assert it on its own.
"""
import uuid
import time
from dataclasses import dataclass, field

from . import verifier
from .drafts import make_draft

PROPOSED, APPROVED, EXECUTED = "PROPOSED", "APPROVED", "EXECUTED"
VERIFIED, DENIED = "INDEPENDENTLY VERIFIED", "DENIED"


@dataclass
class Action:
    thread_id: str
    touch: int
    body: str
    draft_source: str
    id: str = field(default_factory=lambda: "A-" + uuid.uuid4().hex[:8])
    state: str = PROPOSED
    history: list = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    timeout_seconds: float = 86400
    parent_id: str | None = None
    denial_reason: str | None = None
    verification: dict | None = None
    note: str | None = None  # e.g. a simulated lost delivery, shown on the card

    def __post_init__(self):
        self.history.append(PROPOSED)

    def _require(self, state):
        if self.state != state:
            raise ValueError(f"{self.id} is {self.state}, not {state}")

    def _move(self, state):
        self.state = state
        self.history.append(state)

    def approve(self, now=None):
        self.check_timeout(now)
        self._require(PROPOSED)
        self._move(APPROVED)

    def deny(self, reason=None):
        self._require(PROPOSED)
        self.denial_reason = reason
        self._move(DENIED)

    def check_timeout(self, now=None):
        now = time.time() if now is None else now
        if self.state == PROPOSED and now - self.created_at > self.timeout_seconds:
            self.denial_reason = "approval timeout: auto-denied, proposer told"
            self._move(DENIED)
            return True
        return False

    def execute(self, sandbox):
        self._require(APPROVED)
        sandbox.execute_send(self.id, self.thread_id, self.body, self.touch)
        self._move(EXECUTED)

    def verify(self, sandbox):
        self._require(EXECUTED)
        result = verifier.verify(sandbox.mail_path, sandbox.jobs_path, self.id,
                                 self.thread_id, self.body, self.touch)
        self.verification = result
        if result["ok"]:
            self._move(VERIFIED)
        return result  # failure: action stays EXECUTED, its true state


def propose(thread, decision, timeout_seconds=86400, action_id=None):
    if decision.outcome != "FOLLOW_UP_DUE":
        raise ValueError(f"no draft for {decision.outcome}: the gate holds")
    body, source = make_draft(thread.id, decision.next_touch, decision.offer_applies)
    extra = {"id": action_id} if action_id else {}
    return Action(thread.id, decision.next_touch, body, source,
                  timeout_seconds=timeout_seconds, **extra)


def deny_with_reason(action, reason, offer=False, action_id=None):
    """Deny, return the reason to the proposer, re-enter corrected."""
    if not reason or not reason.strip():
        raise ValueError("deny-with-reason needs a reason")
    action.deny(reason.strip())
    short = any(w in reason.lower() for w in ("short", "long", "brief", "trim"))
    body, source = make_draft(action.thread_id, action.touch, offer, short=short)
    if body == action.body:  # a correction must visibly change something
        body, source = make_draft(action.thread_id, action.touch, offer, short=True)
    extra = {"id": action_id} if action_id else {}
    corrected = Action(action.thread_id, action.touch, body, source,
                       parent_id=action.id, **extra)
    return corrected
