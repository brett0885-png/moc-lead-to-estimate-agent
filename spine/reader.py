"""Reading a customer's latest message into one fixed intent.

Reading is not deciding. This module only says what the words look like
(one intent from a fixed list, plus the phrase relied on, quoted
literally from the message); spine/policy.py turns that reading into a
thread and the deterministic rules decide what happens. Every intent
here describes a message that exists, so no reading of a real message
can produce a follow-up: the only path to a follow-up draft is a thread
with no reply at all.

This first slice is the keyword reader. It is deliberately readable and
fails safe: common ways people say no ("went with someone else",
"hired", "not interested", "no longer need") read as stops, and an
ambiguous "please don't stop contacting me" still contains a stop
phrase, so it escalates to a human rather than being chased.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

INTENTS = ("replied", "booked", "chose_someone_else", "stop",
           "do_not_contact", "question", "not_roofing")

# Order is precedence: hard stops first, then lost, then spam, then the
# ordinary ways a customer answers. Phrases, not single ambiguous words,
# except where the single word is the signal ("hired", "unsubscribe").
_PHRASES = (
    ("do_not_contact", ("do not contact", "don't contact", "dont contact",
                        "never contact", "unsubscribe", "remove me",
                        "take me off", "dnc")),
    ("stop", ("stop contacting", "stop calling", "stop texting",
              "stop emailing", "stop messaging", "leave me alone",
              "leave us alone", "not interested", "no longer interested",
              "no longer need", "don't need", "do not need",
              "not needed", "no thanks", "go away", "stop")),
    ("chose_someone_else", ("went with someone else", "went with another",
                            "went with a different", "someone else",
                            "picked another", "chose another",
                            "chosen another", "hired another",
                            "hired someone", "already hired", "hired",
                            "another contractor", "another roofer",
                            "different contractor", "different roofer")),
    ("not_roofing", ("seo", "crypto", "buy followers", "lottery",
                     "backlinks", "wrong number", "wrong person")),
    ("booked", ("come look", "come by", "come out", "see you",
                "sounds good", "book it", "schedule", "appointment",
                "go ahead", "let's do it", "lets do it")),
    ("question", ("when can", "how much", "what does", "what is",
                  "can you", "could you", "question", "wondering", "?")),
)


@dataclass(frozen=True)
class Reading:
    intent: str
    evidence: str   # a literal substring of the message, never paraphrase
    source: str     # who read it, labeled honestly
    note: str = ""  # disagreement / fallback detail, shown to the judge


def _find(text: str, phrase: str) -> str | None:
    """Literal evidence for a phrase, or None.

    Case-insensitive and tolerant of extra whitespace between words, but
    the evidence returned is the message's own characters. Single words
    match on word boundaries so "stopping by" is not a stop.
    """
    if phrase == "?":
        return "?" if "?" in text else None
    pattern = r"\s+".join(re.escape(w) for w in phrase.split())
    m = re.search(r"(?<![A-Za-z])" + pattern + r"(?![A-Za-z])", text,
                  re.IGNORECASE)
    return m.group(0) if m else None


def keyword_read(text: str, source: str = "keyword reader") -> Reading:
    for intent, phrases in _PHRASES:
        for phrase in phrases:
            evidence = _find(text, phrase)
            if evidence is not None:
                return Reading(intent, evidence, source)
    # A message with no stop, spam, booking or question signal is still
    # a reply. That is the whole point: answered means stop automating.
    return Reading("replied", text.strip()[:80], source)
