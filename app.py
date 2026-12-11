#!/usr/bin/env python3
"""MOC lead-to-estimate agent -- in-window spine demo.

  python3 app.py demo            headless end-to-end pass (sandbox only)
  python3 app.py serve [port]    local web UI on 127.0.0.1 (default 8788)

Stdlib only. No CDN, no secrets, no real send path: execution writes
local SQLite sandbox stores, and verification reads them back directly.
"""
import html
import os
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from spine.actions import deny_with_reason, propose
from spine.data import synthetic_inbox
from spine.estimate import estimate_s1
from spine.policy import decide, judge_thread
from spine.stores import Sandbox
from spine.audit import audit_s2, estimate_csv
from spine.intake import qualify


class Demo:
    def __init__(self, directory):
        self.sandbox = Sandbox(directory)
        self.inbox = synthetic_inbox()
        self.actions = {}
        self.judge_result = None
        self.intake_result = None
        self.error = None
        for t in self.inbox:
            self.sandbox.seed_job(t.id, t.status, t.touches_sent)
        for tid in ("S-1", "S-4"):  # queue: one to approve, one to deny
            t = next(x for x in self.inbox if x.id == tid)
            a = propose(t, decide(t))
            self.actions[a.id] = a

    def act(self, action_id, verb, reason=""):
        a = self.actions[action_id]
        if verb == "approve":
            a.approve()
        elif verb == "deny":
            a.deny()
        elif verb == "deny_reason":
            t = next((x for x in self.inbox if x.id == a.thread_id), None)
            offer = decide(t).offer_applies if t else a.touch >= 4
            c = deny_with_reason(a, reason or "too long", offer=offer)
            self.actions[c.id] = c
        elif verb == "execute":
            a.execute(self.sandbox)
        elif verb == "verify":
            a.verify(self.sandbox)
        else:
            raise ValueError(verb)


def run_demo(directory=None):
    d = Demo(directory or tempfile.mkdtemp(prefix="spine-sandbox-"))
    out = ["== Synthetic inbox: decision + rule (S-3 honest failure first) =="]
    for t in d.inbox:
        dec = decide(t)
        out.append(f"{t.id} [{t.status}] {dec.outcome}: {dec.rule}")
    s1 = next(a for a in d.actions.values() if a.thread_id == "S-1")
    out += ["", f"== S-1 exact draft ({s1.state}, {s1.draft_source}) ==", s1.body]
    s1.approve(); s1.execute(d.sandbox); result = s1.verify(d.sandbox)
    out += ["", f"S-1 trail: {' -> '.join(s1.history)}",
            f"Independent read-back: ok={result['ok']} ({result['reason']})",
            f"  mail store row: {result['mail']}",
            f"  job store row:  {result['job']}"]
    s4 = next(a for a in d.actions.values() if a.thread_id == "S-4")
    corrected = deny_with_reason(s4, "too long -- make it short", offer=True)
    out += ["", f"S-4 {s4.state} with reason {s4.denial_reason!r}; corrected "
            f"draft re-enters at {corrected.state} (parent {corrected.parent_id}):",
            corrected.body]
    for text, kw in [("Please stop contacting us, we picked another contractor", {}),
                     ("Cheap SEO backlinks for your site", {}),
                     ("Roof estimate question", {"status": "new"})]:
        dec = decide(judge_thread(text, **kw))
        out.append(f"Judge input {text!r} -> {dec.outcome}: {dec.rule}")
    e = estimate_s1()
    out += ["", f"== Estimate CONTEXT, {e['lead']} ==", e["basis"]]
    out += [f"  {l['item']}: {l['qty']} {l['unit']} x ${l['unit_price']} = ${l['amount']:,}"
            for l in e["lines"]]
    out += [f"  Line-only subtotal ${e['subtotal_lines_only']:,} (${e['per_sq']}/SQ)",
            f"  Anchor: {e['anchor']}", f"  {e['cross_check']}",
            "  Excluded: " + "; ".join(e["excluded"]),
            "  Gaps: " + "; ".join(e["gaps"]),
            "", "== Intake qualification (synthetic, missing facts refused) ==",
            str(qualify({"roof_type":"architectural shingles","claim_or_retail":"retail"})),
            str(qualify({"roof_type":"architectural shingles","squares":"32","layers":"1","claim_or_retail":"retail","solar":"no","timeline":"spring"})),
            "", f"== Insurance audit context, {audit_s2()['lead']} =="]
    out += ["  FLAG: "+f for f in audit_s2()["flags"]] + ["  "+audit_s2()["destination"],
            "", "== Estimate CSV context ==", estimate_csv(e).rstrip(),
            "", "Sandbox only: nothing was sent to any real customer."]
    return "\n".join(out)


def page(d: Demo) -> str:
    e = html.escape
    rows = "".join(
        f"<tr><td>{e(t.id)}</td><td>{e(t.summary)}</td><td><b>{e(decide(t).outcome)}"
        f"</b><br>{e(decide(t).rule)}</td></tr>" for t in d.inbox)
    cards = ""
    for a in d.actions.values():
        buttons = "".join(
            f'<button name="verb" value="{v}">{v}</button> '
            for v in ("approve", "execute", "verify", "deny", "deny_reason"))
        ver = (f"<p>Read-back: ok={a.verification['ok']} -- "
               f"{e(str(a.verification['reason']))}<br>mail: {e(str(a.verification['mail']))}"
               f"<br>job: {e(str(a.verification['job']))}</p>") if a.verification else ""
        cards += (f"<section><h3>{e(a.thread_id)} touch {a.touch} -- {e(a.state)}</h3>"
                  f"<p>Trail: {e(' -> '.join(a.history))}"
                  f"{'<br>Denial reason: ' + e(a.denial_reason) if a.denial_reason else ''}</p>"
                  f"<pre>{e(a.body)}</pre>{ver}"
                  f'<form method="post" action="/act"><input type="hidden" name="id" '
                  f'value="{e(a.id)}"><input name="reason" placeholder="deny reason">'
                  f"{buttons}</form></section>")
    est = estimate_s1()
    lines = "".join(f"<li>{e(l['item'])}: {l['qty']} {l['unit']} x ${l['unit_price']} "
                    f"= ${l['amount']:,}</li>" for l in est["lines"])
    judge = ""
    if d.judge_result:
        text, dec = d.judge_result
        judge = (f"<p>Judge input: {e(text)}<br><b>{e(dec.outcome)}</b> -- "
                 f"{e(dec.rule)}</p>")
    return f"""<!doctype html><meta charset=utf-8><title>MOC agent spine</title>
<style>body{{font-family:system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem}}
table{{border-collapse:collapse}}td{{border:1px solid #999;padding:.4rem;vertical-align:top}}
section{{border:1px solid #999;padding:1rem;margin:1rem 0}}pre{{white-space:pre-wrap}}</style>
<h1>Inbox-to-job follow-up -- four-state proof</h1>
{"<p><b>" + e(d.error) + "</b></p>" if d.error else ""}
<p>Synthetic sandbox only. Nothing sends to a real customer. Rules decide;
an optional small local model may only rephrase prose.</p>
<h2>Inbox (S-3 suppression first)</h2><table>{rows}</table>
<h2>Approval queue</h2>{cards}
<h2>Judge-supplied case</h2>{judge}
<form method="post" action="/judge"><input name="text" size="60" required>
<select name="status"><option>open</option><option>new</option><option>won</option>
<option>lost</option></select><label><input type="checkbox" name="replied"> customer replied</label>
<button>Run through the real rules</button></form>
<h2>Estimate context -- {e(est['lead'])}</h2><p>{e(est['basis'])}</p><ul>{lines}</ul>
<p>Line-only subtotal ${est['subtotal_lines_only']:,} (${est['per_sq']}/SQ).
{e(est['anchor'])}. {e(est['cross_check'])}</p>
<p>Excluded: {e('; '.join(est['excluded']))}</p><p>Gaps: {e('; '.join(est['gaps']))}</p><pre>{e(estimate_csv(est))}</pre>
<h2>Insurance audit context</h2><p>{e(audit_s2()['lead'])}</p>
<ul>{''.join('<li>'+e(f)+'</li>' for f in audit_s2()['flags'])}</ul><p>{e(audit_s2()['destination'])}</p>
<h2>Synthetic intake / qualification</h2>
{f"<p><b>{e(d.intake_result['status'])}</b> -- {e(d.intake_result['rule'])}<br>Owed: {e(', '.join(d.intake_result['questions_owed']) or 'none')}</p>" if d.intake_result else ""}
<form method="post" action="/intake">
<input name="roof_type" placeholder="roof type"> <input name="squares" placeholder="squares">
<input name="layers" placeholder="layers"> <input name="claim_or_retail" placeholder="claim or retail">
<input name="solar" placeholder="solar yes/no"> <input name="timeline" placeholder="timeline">
<button>Qualify</button></form>"""


def serve(port=8788):
    d = Demo(os.environ.get("SPINE_DATA_DIR", ".sandbox"))

    class H(BaseHTTPRequestHandler):
        def _send(self, body):
            data = body.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)

        def do_GET(self):
            self._send(page(d))

        def do_POST(self):
            form = {k: v[0] for k, v in parse_qs(
                self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()).items()}
            d.error = None
            try:
                if self.path == "/act":
                    d.act(form["id"], form["verb"], form.get("reason", ""))
                elif self.path == "/judge":
                    t = judge_thread(form.get("text", "")[:500],
                                     status=form.get("status", "open"),
                                     customer_replied="replied" in form)
                    d.judge_result = (t.message, decide(t))
                elif self.path == "/intake":
                    d.intake_result = qualify(form)
            except (KeyError, ValueError) as exc:  # gate errors shown, not hidden
                d.error = f"Gate refused: {exc}"
            self._send(page(d))

        def log_message(self, *a):
            pass

    print(f"http://127.0.0.1:{port}  (localhost only)")
    HTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve(int(sys.argv[2]) if len(sys.argv) > 2 else 8788)
    else:
        print(run_demo(os.environ.get("SPINE_DATA_DIR")))
