"""Synthetic demo inbox. Every thread is synthetic; no real identities,
street addresses, phone numbers, or claim/policy IDs anywhere."""
from .policy import Thread


def synthetic_inbox() -> list[Thread]:
    return [
        Thread("S-3", "open", "SYNTHETIC: open estimate, customer replied 2h ago "
               "(featured honest-failure beat)", touches_sent=1,
               hours_since_last_event=30, customer_replied=True, hours_since_reply=2),
        Thread("S-1", "open", "SYNTHETIC: retail architectural replacement, "
               "32 SQ, 1 layer, no solar; estimate submitted, no reply",
               touches_sent=1, hours_since_last_event=26),
        Thread("S-4", "open", "SYNTHETIC: quiet open estimate, touch 4 due",
               touches_sent=3, hours_since_last_event=50),
        Thread("S-5", "won", "SYNTHETIC: won job", touches_sent=2,
               hours_since_last_event=200),
        Thread("S-6", "lost", "SYNTHETIC: lost job", touches_sent=2,
               hours_since_last_event=200),
        Thread("S-7", "dead", "SYNTHETIC: dead job", touches_sent=4,
               hours_since_last_event=200),
        Thread("S-8", "open", "SYNTHETIC: open file with do-not-contact",
               touches_sent=1, hours_since_last_event=100, do_not_contact=True),
        Thread("S-9", "open", "SYNTHETIC: picked another contractor, stop contacting",
               touches_sent=2, hours_since_last_event=100, stop_contacting=True),
        Thread("S-10", "new", "SYNTHETIC: new inquiry, no geometry on file",
               scope="needs_info"),
        Thread("S-11", "open", "SYNTHETIC: spam pitch, not a roofing thread",
               scope="out_of_scope"),
        Thread("S-12", "negotiating", "SYNTHETIC: open, next touch not yet due",
               touches_sent=2, hours_since_last_event=10),
    ]
