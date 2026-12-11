"""Draft prose. Deterministic template by default.

Optional small local model: set SPINE_OLLAMA_MODEL (e.g. qwen2.5:0.5b)
and optionally SPINE_OLLAMA_PORT (default 11434, localhost only) to have
a local model rephrase the template. Policy is never delegated to it,
tests never require it, and any model failure falls back to the exact
template, labeled. Model wording may vary between runs; determinism is
claimed for decisions and states, not prose.
"""
import json
import os
import http.client


def template_draft(thread_id: str, touch: int, offer: bool, short: bool = False) -> str:
    if short:
        body = ("Hello -- quick follow-up on your roofing estimate. "
                "Happy to answer questions whenever you're ready.\n-- MOC Roofing, Waxahachie, TX")
    else:
        body = ("Hello,\n\nFollowing up on the roofing estimate we sent. "
                "If questions came up about scope or timing, we're happy to "
                "walk through it -- no pressure either way.\n\n"
                "Thanks for considering us.\n-- MOC Roofing, Waxahachie, TX")
    if offer:
        body += ("\n[Touch 4+: an offer applies. Terms are blank for the "
                 "owner to fill in before any real use -- never invented.]")
    return body


def make_draft(thread_id: str, touch: int, offer: bool, short: bool = False):
    """Return (exact_text, source_label)."""
    base = template_draft(thread_id, touch, offer, short)
    model = os.environ.get("SPINE_OLLAMA_MODEL", "").strip()
    if not model:
        return base, "deterministic template (no model configured)"
    port = os.environ.get("SPINE_OLLAMA_PORT", "11434")
    url = "http://127.0.0.1:" + (port if port.isdigit() else "11434")
    try:
        conn = http.client.HTTPConnection("127.0.0.1", int(url.rsplit(":",1)[1]), timeout=30)
        conn.request("POST", "/api/generate",
                     body=json.dumps({"model": model, "stream": False,
                             "prompt": "Rephrase this roofing follow-up politely, "
                                       "keeping every fact and bracketed note:\n\n" + base}),
                     headers={"Content-Type": "application/json"})
        text = json.loads(conn.getresponse().read()).get("response", "").strip()
        conn.close()
        if text:
            return text, f"local model {model} (prose only; policy stayed with rules)"
    except Exception as exc:  # labeled fallback, never silent invention
        return base, f"deterministic template (model unavailable: {type(exc).__name__})"
    return base, "deterministic template (model returned nothing)"
