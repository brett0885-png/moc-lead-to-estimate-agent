"""Draft prose. Deterministic template by default.

Optional small local model: set SPINE_OLLAMA_MODEL (e.g. qwen2.5:0.5b)
and optionally SPINE_OLLAMA_PORT (default 11434, localhost only) to have
a local model rephrase the template. Policy is never delegated to it,
tests never require it, and any model failure -- including a rephrase
that drops the bracketed terms-blank note -- falls back to the exact
template, labeled. The offer-blank promise never depends on the model. Model wording may vary between runs; determinism is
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


def _model_rephrase(base: str, model: str, port: int) -> str:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("POST", "/api/generate",
                     body=json.dumps({"model": model, "stream": False,
                             "prompt": "Rephrase this roofing follow-up politely, "
                                       "keeping every fact and bracketed note:\n\n" + base}),
                     headers={"Content-Type": "application/json"})
        return json.loads(conn.getresponse().read()).get("response", "").strip()
    finally:
        conn.close()


def make_draft(thread_id: str, touch: int, offer: bool, short: bool = False,
               model_fn=None):
    """Return (exact_text, source_label). `model_fn` is for tests."""
    base = template_draft(thread_id, touch, offer, short)
    model = os.environ.get("SPINE_OLLAMA_MODEL", "").strip()
    if model_fn is None and not model:
        return base, "deterministic template (no model configured)"
    if model_fn is None:
        port = os.environ.get("SPINE_OLLAMA_PORT", "11434")
        port = int(port) if port.isdigit() and 1 <= int(port) <= 65535 else 11434
        model_fn = lambda b: _model_rephrase(b, model, port)  # noqa: E731
    try:
        text = (model_fn(base) or "").strip()
    except Exception as exc:  # labeled fallback, never silent invention
        return base, f"deterministic template (model unavailable: {type(exc).__name__})"
    if not text:
        return base, "deterministic template (model returned nothing)"
    note = base[base.index("["):] if "[" in base else ""
    if note and note not in text:
        # The bracketed terms-blank note is the promise; a rephrase that
        # drops or rewrites it is thrown away whole, not patched.
        return base, ("deterministic template (model rephrase dropped "
                      "the terms-blank note)")
    label = f"local model {model}" if model else "local model"
    return text, f"{label} (prose only; policy stayed with rules)"
