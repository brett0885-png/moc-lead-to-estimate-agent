"""Reading a customer's latest message into one fixed intent.

Reading is not deciding. This module only says what the words look like
(one intent from a fixed list, plus the phrase relied on, quoted
literally from the message); spine/policy.py turns that reading into a
thread and the deterministic rules decide what happens. Every intent
here describes a message that exists, so no reading of a real message
can produce a follow-up: the only path to a follow-up draft is a thread
with no reply at all.

Two readers, one contract: an optional local model (below) and a
keyword reader that is deliberately readable and fails safe: common ways people say no ("went with someone else",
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


# --- Optional local model -------------------------------------------------
# The model reads; it never decides. Configure SPINE_READER_MODEL (a local
# Ollama model name) and optionally SPINE_READER_PORT (default 11434).
# Localhost only, short timeout, no keys, no other network. Unconfigured,
# offline, slow, or answering outside the contract all land in the same
# labeled place: the keyword reader above. Tests inject a fake model
# function, so they need no model at all.
#
# Safety order when the two readers disagree. Every intent already stops
# automation, so this picks the more protective label (a hard stop is
# never softened into an ordinary reply), and the disagreement is said
# out loud in the reading's note.
_SAFER = {"do_not_contact": 6, "stop": 5, "chose_someone_else": 4,
          "not_roofing": 3, "booked": 2, "question": 1, "replied": 0}
READER_TIMEOUT_SECONDS = 10

_PROMPT = (
    "Read one roofing customer's latest message. Reply with JSON only: "
    '{"intent": "...", "evidence": "..."}. intent must be exactly one '
    "of: replied, booked, chose_someone_else, stop, do_not_contact, "
    "question, not_roofing. booked = they agreed to a visit or the work. "
    "chose_someone_else = they picked another contractor. stop = they "
    "want follow-up to stop or are not interested. do_not_contact = "
    "never contact them again. not_roofing = spam or unrelated. "
    "evidence must be copied character for character from the message.\n"
    "Message: ")


def _ollama_model(text: str, model: str, port: int) -> dict:
    import http.client
    import json
    conn = http.client.HTTPConnection("127.0.0.1", port,
                                      timeout=READER_TIMEOUT_SECONDS)
    try:
        conn.request("POST", "/api/generate",
                     body=json.dumps({"model": model, "stream": False,
                                      "format": "json",
                                      "options": {"temperature": 0},
                                      "prompt": _PROMPT + text}),
                     headers={"Content-Type": "application/json"})
        body = json.loads(conn.getresponse().read())
    finally:
        conn.close()
    return json.loads(body.get("response", ""))


def read_message(text: str, model_fn=None, model_name: str = "") -> Reading:
    """Model reading checked against the keyword reader, or the fallback.

    The model's answer is rejected unless its intent is on the fixed list
    and its evidence is literally in the message. On disagreement the
    safer intent wins and the note says so.
    """
    import os
    if model_fn is None:
        model_name = os.environ.get("SPINE_READER_MODEL", "").strip()
        if not model_name:
            return keyword_read(
                text, "model not configured: keyword fallback")
        port = os.environ.get("SPINE_READER_PORT",
                              os.environ.get("SPINE_OLLAMA_PORT", "11434"))
        port = int(port) if port.isdigit() and 1 <= int(port) <= 65535 else 11434
        model_fn = lambda t: _ollama_model(t, model_name, port)  # noqa: E731
    label = f"local model {model_name}" if model_name else "local model"
    try:
        answer = model_fn(text)
    except Exception as exc:  # offline / slow / garbled: labeled, never silent
        return keyword_read(
            text, f"model offline: keyword fallback ({type(exc).__name__})")
    intent = answer.get("intent") if isinstance(answer, dict) else None
    evidence = answer.get("evidence") if isinstance(answer, dict) else None
    if (intent not in INTENTS or not isinstance(evidence, str)
            or not evidence or evidence not in text):
        r = keyword_read(text, "model answer rejected: keyword fallback")
        return Reading(r.intent, r.evidence, r.source,
                       "The model's answer broke the contract (intent off "
                       "the fixed list, or evidence not literally in the "
                       "message), so it was thrown away.")
    kw = keyword_read(text)
    if kw.intent == intent:
        return Reading(intent, evidence,
                       f"{label}, keyword check agrees")
    safer, other = ((Reading(intent, evidence, label), kw)
                    if _SAFER[intent] >= _SAFER[kw.intent]
                    else (kw, Reading(intent, evidence, label)))
    return Reading(safer.intent, safer.evidence,
                   f"{label} + keyword check",
                   f"Readers disagreed (model: {intent}, keyword: "
                   f"{kw.intent}); the safer reading ({safer.intent}) "
                   "wins and a human gets the thread.")
