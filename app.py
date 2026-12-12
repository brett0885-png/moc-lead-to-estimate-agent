#!/usr/bin/env python3
"""MOC lead-to-estimate agent -- in-window spine demo.

  python3 app.py demo            headless end-to-end pass (sandbox only)
  python3 app.py serve [port]    local web UI on 127.0.0.1 (default 8788)

Stdlib only. No CDN, no secrets, no real send path: execution writes
local SQLite sandbox stores, and verification reads them back directly.
"""
import html
import os
import sqlite3
import sys
import tempfile
import threading
from collections import Counter
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from spine.actions import DENIED, EXECUTED, VERIFIED, deny_with_reason, propose
from spine.data import synthetic_inbox
from spine.estimate import estimate_s1
from spine.policy import decide, interval_hours, judge_thread
from spine.reader import read_message
from spine.stores import Sandbox
from spine.audit import audit_s2, estimate_csv
from spine.intake import qualify

USAGE = ("usage: python3 app.py demo            headless end-to-end pass\n"
         "       python3 app.py serve [port]    web UI on 127.0.0.1 "
         "(default 8788)\n"
         "       python3 -m unittest discover -s tests -v")
MAX_FORM_BYTES = 16384
# Only the moves the four-state machine actually allows from each state.
VERBS = {"PROPOSED": (("approve", "Approve exact wording"),
                      ("deny", "Deny"),
                      ("deny_reason", "Deny with reason (type it first)")),
         "APPROVED": (("execute", "Execute in sandbox"),),
         "EXECUTED": (("verify", "Verify by independent read-back"),
                      ("lose_delivery", "Simulate a lost delivery"))}
# (label, text, status, mode). Text is the customer's latest message
# unless the sample explicitly simulates no reply.
JUDGE_SAMPLES = (
    ("Stop-contacting", "Please stop contacting us, we picked another contractor", "open", "message"),
    ("Replied already", "Thanks, when can you start the roof?", "open", "message"),
    ("Went with someone else", "We went with someone else for the roof", "open", "message"),
    ("Spam", "Cheap SEO backlinks for your site", "open", "message"),
    ("Brand-new lead", "Roof estimate question", "new", "message"),
    ("Do not contact", "Do not contact me about the roof again", "open", "message"),
    ("Quiet lead, no reply", "", "open", "no_reply"),
)


class Demo:
    def __init__(self, directory, deterministic_ids=False, _base=None):
        self.sandbox = Sandbox(directory)
        self._base = Path(_base) if _base else self.sandbox.dir
        self.inbox = synthetic_inbox()
        self.actions = {}
        self.judge_result = None
        self.intake_result = None
        self.error = None
        self._proposed = {}  # action id -> outcome when it was proposed
        self._judge_n = 0
        for t in self.inbox:
            self.sandbox.seed_job(t.id, t.status, t.touches_sent)
        for tid in ("S-1", "S-4"):  # queue: one to approve, one to deny
            t = next(x for x in self.inbox if x.id == tid)
            # Fixed ids only for the headless demo, which always runs in a
            # fresh sandbox, so its output is byte-identical between runs.
            # The server keeps random ids: its sandbox persists, and a
            # reused id would collide with a row already in mail.db.
            self._queue(t, decide(t),
                        action_id=f"A-DEMO-{tid}" if deterministic_ids else None)

    def _queue(self, thread, decision, action_id=None):
        a = propose(thread, decision, action_id=action_id)
        self.actions[a.id] = a
        self._proposed[a.id] = decision.outcome
        return a

    def inbox_view(self):
        """Inbox rows read from the job store, not just the seed list.

        A row flips only when the store's last action is one that reached
        INDEPENDENTLY VERIFIED: touches come from jobs.db and the cadence
        clock restarts at that verified send. Executed-but-unverified is
        shown as exactly that, never as done.
        """
        jobs = self.sandbox.jobs()
        view = []
        for t in self.inbox:
            row = jobs.get(t.id, {})
            last = self.actions.get(row.get("last_action_id"))
            if last is not None and last.state == VERIFIED:
                eff = replace(t, touches_sent=row["touches_sent"],
                              hours_since_last_event=0.0)
                dec = decide(eff)
                note = (f"touch {dec.next_touch} due in "
                        f"{interval_hours(dec.next_touch)}h (read from job "
                        f"store: touches_sent={row['touches_sent']}, "
                        f"last_action_id={row['last_action_id']})")
            else:
                eff, dec = t, decide(t)
                note = f"job store: touches_sent={row.get('touches_sent')}"
                if last is not None and last.state == EXECUTED:
                    note += (" -- executed, not yet verified; this row "
                             "flips only after the read-back")
            view.append((eff, dec, note))
        return view

    def judge(self, text, status="open", mode="message"):
        """One judge case. A due no-reply thread is queued for real."""
        if mode == "no_reply":
            self._judge_n += 1
            tid = f"JUDGE-{self._judge_n}"
            t = judge_thread(text, mode=mode, thread_id=tid)
            self.sandbox.seed_job(t.id, t.status, t.touches_sent)
            dec = decide(t)
            a = self._queue(t, dec)
            shown = text or "(no reply yet, 30h since our last touch)"
            self.judge_result = (
                shown, dec, None,
                f"Draft queued below as {tid} touch {a.touch} at "
                "PROPOSED -- approve, execute and verify it in the queue.")
        else:
            reading = read_message(text)
            t = judge_thread(text, status=status, mode=mode, reading=reading)
            self.judge_result = (t.message, decide(t), reading, "")
        return self.judge_result

    def reset(self):
        """Fresh sandbox + fresh queue, so a judge can start over in-page."""
        self._base.mkdir(parents=True, exist_ok=True)
        fresh = tempfile.mkdtemp(prefix="run-", dir=self._base)
        self.__init__(fresh, _base=self._base)  # stays inside the sandbox dir

    def refresh_timeouts(self):
        for a in self.actions.values():
            a.check_timeout()  # an unanswered approval is never a pending yes

    def act(self, action_id, verb, reason=""):
        self.refresh_timeouts()
        if action_id not in self.actions:
            raise ValueError("unknown action -- it may predate a reset; "
                             "use the queue below")
        a = self.actions[action_id]
        if verb == "approve":
            a.approve()
        elif verb == "deny":
            a.deny()
        elif verb == "deny_reason":
            if not reason.strip():
                raise ValueError("type a denial reason first -- the agent "
                                 "will not invent one for you")
            t = next((x for x in self.inbox if x.id == a.thread_id), None)
            offer = decide(t).offer_applies if t else a.touch >= 4
            c = deny_with_reason(a, reason, offer=offer)
            self.actions[c.id] = c
            self._proposed[c.id] = self._proposed.get(a.id, "FOLLOW_UP_DUE")
        elif verb == "execute":
            a.execute(self.sandbox)
        elif verb == "verify":
            a.verify(self.sandbox)
        elif verb == "lose_delivery":
            if a.state != EXECUTED:
                raise ValueError("a delivery can only be lost after execute")
            gone = self.sandbox.simulate_lost_delivery(a.id)
            a.verification = None
            a.note = ("Simulated lost delivery: the sandbox mail row was "
                      f"deleted ({gone} row). Now verify -- it should "
                      "refuse to call this done.")
        else:
            raise ValueError(f"unknown action {verb!r}")


def verified_counts(d: Demo) -> dict:
    """Counts computed from this run, and only counts.

    No accuracy: the frozen labels were rule-derived under a superseded
    cadence, so a score against them would be divergence, not accuracy
    (see README). Nothing here is typed in by hand.
    """
    outcomes = {t.id: dec.outcome for t, dec, _n in d.inbox_view()}
    return {
        "synthetic_threads": len(d.inbox),
        "outcomes": dict(sorted(Counter(outcomes.values()).items())),
        "follow_up_due": sum(o == "FOLLOW_UP_DUE" for o in outcomes.values()),
        "drafts_in_queue": len(d.actions),
        # Judged when proposed: a verified send makes its own row
        # NOT_DUE afterwards, which is the loop closing, not a bad draft.
        "drafts_for_threads_not_due": sum(
            d._proposed.get(a.id, outcomes.get(a.thread_id)) != "FOLLOW_UP_DUE"
            for a in d.actions.values()),
        "independently_verified": sum(a.state == VERIFIED
                                      for a in d.actions.values()),
        "denied": sum(a.state == DENIED for a in d.actions.values()),
        "real_sends": 0,  # structural: no send path exists in the code
    }


def _counts_text(d: Demo) -> str:
    c = verified_counts(d)
    return (f"{c['synthetic_threads']} synthetic threads -> "
            + ", ".join(f"{k} x{v}" for k, v in c["outcomes"].items())
            + f". Drafts in queue: {c['drafts_in_queue']} "
              f"({c['drafts_for_threads_not_due']} proposed for threads not due). "
              f"Independently verified: {c['independently_verified']}. "
              f"Denied: {c['denied']}. Real sends: {c['real_sends']} "
              "(no send path exists). Counts only -- no accuracy number "
              "is claimed; see README.")


def run_demo(directory=None):
    if directory:  # a fresh run dir every time: never reuse a mail.db
        Path(directory).mkdir(parents=True, exist_ok=True)
        directory = tempfile.mkdtemp(prefix="demo-", dir=directory)
    d = Demo(directory or tempfile.mkdtemp(prefix="spine-sandbox-"),
             deterministic_ids=True)
    out = ["== Synthetic inbox: decision + rule (S-3 honest failure first) ==\n"
           "   (the customer already replied, so automation must stop)"]
    for t in d.inbox:
        dec = decide(t)
        out.append(f"{t.id} [{t.status}] {dec.outcome}: {dec.rule}")
    s1 = next(a for a in d.actions.values() if a.thread_id == "S-1")
    out += ["", f"== S-1 exact draft ({s1.state}, {s1.draft_source}) ==\n"
            "   (template wording is pending the owner's final approval; "
            "nothing here is sent)", s1.body]
    s1.approve(); s1.execute(d.sandbox); result = s1.verify(d.sandbox)
    out += ["", f"S-1 trail: {' -> '.join(s1.history)}",
            f"Independent read-back: ok={result['ok']} ({result['reason']})",
            f"  mail store row: {result['mail']}",
            f"  job store row:  {result['job']}",
            "  inbox row after verify: " + next(
                f"{t.id} {dec.outcome} -- {note}"
                for t, dec, note in d.inbox_view() if t.id == "S-1")]
    s4 = next(a for a in d.actions.values() if a.thread_id == "S-4")
    corrected = deny_with_reason(s4, "too long -- make it short", offer=True,
                                 action_id="A-DEMO-S-4-CORRECTED")
    d.actions[corrected.id] = corrected
    d._proposed[corrected.id] = "FOLLOW_UP_DUE"
    out += ["", f"S-4 {s4.state} with reason {s4.denial_reason!r}; short-template re-"
            f"draft re-enters at {corrected.state} (parent {corrected.parent_id}):",
            corrected.body, "", "== Judge-supplied input, same rules =="]
    for _label, text, status, mode in JUDGE_SAMPLES:
        reading = read_message(text) if mode == "message" else None
        dec = decide(judge_thread(text, status=status, mode=mode,
                                  reading=reading))
        read = (f"read as {reading.intent} (evidence {reading.evidence!r}, "
                f"{reading.source}) -> " if reading else "")
        shown = text or "(simulate: no reply yet, 30h since our last touch)"
        out.append(f"Judge input {shown!r} {read}{dec.outcome}: {dec.rule}")
    e = estimate_s1()
    out += ["", f"== Estimate CONTEXT, {e['lead']} ==", e["basis"]]
    out += [f"  {l['item']}: {l['qty']} {l['unit']} x ${l['unit_price']} = ${l['amount']:,}"
            for l in e["lines"]]
    out += [f"  Line-only subtotal ${e['subtotal_lines_only']:,} (${e['per_sq']}/SQ)",
            f"  Anchor: {e['anchor']}", f"  {e['cross_check']}",
            "  Excluded: " + "; ".join(e["excluded"]),
            "  Gaps: " + "; ".join(e["gaps"]),
            "", "== Intake qualification (synthetic, missing facts refused) ==",
            str(qualify({"roof_type": "architectural shingles", "claim_or_retail": "retail"})),
            str(qualify({"roof_type": "architectural shingles", "squares": "banana",
                         "layers": "1", "claim_or_retail": "retail", "solar": "no",
                         "timeline": "spring"})),
            str(qualify({"roof_type": "architectural shingles", "squares": "32", "layers": "1", "claim_or_retail": "retail", "solar": "no", "timeline": "spring"})),
            "", f"== Insurance audit context, {audit_s2()['lead']} =="]
    out += ["  FLAG: " + f for f in audit_s2()["flags"]] + ["  " + audit_s2()["destination"],
            "", "== Estimate CSV context ==", estimate_csv(e).rstrip(),
            "", "== Verified counts (computed from this run) ==", _counts_text(d),
            "", "Sandbox only: nothing was sent to any real customer."]
    return "\n".join(out)


def page(d: Demo) -> str:
    d.refresh_timeouts()
    e = html.escape
    rows = "".join(
        f"<tr><td>{e(t.id)}</td><td>{e(t.summary)}</td><td><b>{e(dec.outcome)}"
        f"</b><br>{e(dec.rule)}<br><i>{e(note)}</i></td></tr>"
        for t, dec, note in d.inbox_view())
    cards = ""
    for a in d.actions.values():
        verbs = VERBS.get(a.state, ())
        buttons = "".join(f'<button name="verb" value="{v}">{e(label)}</button> '
                          for v, label in verbs)
        reason = ('<input name="reason" placeholder="denial reason, e.g. too long"> '
                  if a.state == "PROPOSED" else "")
        form = (f'<form method="post" action="/act"><input type="hidden" name="id" '
                f'value="{e(a.id)}">{reason}{buttons}</form>' if verbs else
                "<p><i>Terminal state -- no further moves. Reset below to run it again.</i></p>")
        failed = ("" if not a.verification or a.verification["ok"] else
                  "<p><b>Verification failed -- not done. This stays "
                  "EXECUTED and is returned to the owner.</b></p>")
        ver = failed + (f"<p>Read-back: ok={a.verification['ok']} -- "
               f"{e(str(a.verification['reason']))}<br>mail: {e(str(a.verification['mail']))}"
               f"<br>job: {e(str(a.verification['job']))}</p>") if a.verification else ""
        cards += (f"<section><h3>{e(a.thread_id)} touch {a.touch} -- {e(a.state)}</h3>"
                  f"<p>Trail: {e(' -> '.join(a.history))}"
                  f"{'<br>Denial reason: ' + e(a.denial_reason) if a.denial_reason else ''}</p>"
                  f"<pre>{e(a.body)}</pre>"
                  f"{'<p><i>' + e(a.note) + '</i></p>' if a.note else ''}"
                  f"{ver}{form}</section>")
    est = estimate_s1()
    lines = "".join(f"<li>{e(l['item'])}: {l['qty']} {l['unit']} x ${l['unit_price']} "
                    f"= ${l['amount']:,}</li>" for l in est["lines"])
    samples = "".join(
        f'<form method="post" action="/judge" style="display:inline">'
        f'<input type="hidden" name="text" value="{e(text)}">'
        f'<input type="hidden" name="status" value="{e(status)}">'
        f'<input type="hidden" name="mode" value="{e(mode)}">'
        f'<button>{e(label)}</button></form> '
        for label, text, status, mode in JUDGE_SAMPLES)
    judge = ""
    if d.judge_result:
        text, dec, reading, extra = (*d.judge_result, None, "")[:4]
        read = ""
        if reading is not None:
            read = (f"<br>Read as <b>{e(reading.intent)}</b> -- evidence "
                    f"&quot;{e(reading.evidence)}&quot; ({e(reading.source)})"
                    + (f"<br>{e(reading.note)}" if reading.note else ""))
        judge = (f"<p>Judge input: {e(text)}{read}<br><b>{e(dec.outcome)}</b> -- "
                 f"{e(dec.rule)}"
                 f"{'<br><b>' + e(extra) + '</b>' if extra else ''}</p>")
    return f"""<!doctype html><meta charset=utf-8><title>Follow-Up Agent That Knows When to Stop</title>
<style>body{{font-family:system-ui;max-width:60rem;margin:2rem auto;padding:0 1rem;line-height:1.45}}
table{{border-collapse:collapse}}td{{border:1px solid #999;padding:.4rem;vertical-align:top}}
section{{border:1px solid #999;padding:1rem;margin:1rem 0}}pre{{white-space:pre-wrap}}
.err{{border:2px solid #b00;padding:.6rem}} label{{display:block;margin:.3rem 0}}</style>
<h1>Follow-Up Agent That Knows When to Stop</h1>
{f'<p class="err"><b>{e(d.error)}</b></p>' if d.error else ""}
<p>Synthetic sandbox only. Nothing sends to a real customer -- there is no send
path in the code. An optional local model reads customer messages and may
rephrase draft prose; rules decide who gets contacted. Draft template wording is pending the owner's final approval.</p>
<h2>The 3-minute tour</h2><ol>
<li><a href="#inbox">Inbox</a>: read S-3 first. The customer replied 2h ago, so
suppression stops automation even though a follow-up was due.</li>
<li><a href="#queue">Approval queue</a>: approve S-1's exact wording, execute it
in the sandbox, then verify. "Done" appears only after a separate read-only
step reads the receiving SQLite stores back. Watch the S-1 inbox row flip to
NOT_DUE, touch 3 due in 48h, read from the job store. Then reset, run it again
and click "Simulate a lost delivery" before verify: it refuses to say done.</li>
<li>Deny S-4 <i>with a reason</i> (try "too long"): a re-draft (the short template,
whatever the reason) re-enters at PROPOSED, never pre-approved.</li>
<li><a href="#judge">Judge case</a>: type any customer reply -- it is read,
the evidence quoted, and automation stops. Or simulate no reply and take that
draft through approve, execute and verify yourself.</li>
<li><a href="#estimate">Estimate context</a>: every line traced, the -40.4% gap
against the all-in anchor flagged, nothing invented to close it.</li></ol>
<form method="post" action="/reset"><button>Reset the demo (fresh sandbox)</button></form>
<p><b>Verified counts, computed from this run:</b> {e(_counts_text(d))}</p>
<h2 id="inbox">Inbox (S-3 suppression first)</h2><table>{rows}</table>
<h2 id="queue">Approval queue</h2>
<p>Only the moves the state machine allows are offered. An approval left
unanswered auto-denies on timeout -- never a pending yes.</p>{cards}
<h2 id="judge">Judge-supplied case</h2>{judge}
<p>Samples: {samples}</p>
<form method="post" action="/judge">
<label><input type="radio" name="mode" value="message" checked>
This is the customer's latest message</label>
<label><input type="radio" name="mode" value="no_reply">
Simulate: no reply yet, 30h since our last touch</label>
<label>Customer message
<input name="text" size="60" maxlength="500"
placeholder="e.g. Yes please come look at the roof Tuesday, thanks"></label>
<label>Status (message only) <select name="status"><option>open</option><option>new</option><option>won</option>
<option>lost</option></select></label>
<button>Run through the real rules</button></form>
<p><i>Typed text is a customer message by default, so it can never come back
"no customer reply": every reading of a real message stops automation or
routes to a human. Only the explicit no-reply simulation can be due a
follow-up. A local model reads the message when one is configured
(SPINE_READER_MODEL), checked against the keyword reader in spine/reader.py;
the label above says which reader actually ran. The rules that decide are in
spine/policy.py.</i></p>
<h2 id="estimate">Estimate context -- {e(est['lead'])}</h2><p>{e(est['basis'])}</p><ul>{lines}</ul>
<p>Line-only subtotal ${est['subtotal_lines_only']:,} (${est['per_sq']}/SQ).
{e(est['anchor'])}. {e(est['cross_check'])}</p>
<p>Excluded: {e('; '.join(est['excluded']))}</p><p>Gaps: {e('; '.join(est['gaps']))}</p>
<p><a href="/estimate.csv">Download this estimate context as CSV</a>
(non-binding context for a licensed estimating seat; no PDF, no .ESX claim).</p>
<pre>{e(estimate_csv(est))}</pre>
<h2>Insurance audit context</h2><p>{e(audit_s2()['lead'])}</p>
<ul>{''.join('<li>' + e(f) + '</li>' for f in audit_s2()['flags'])}</ul><p>{e(audit_s2()['destination'])}</p>
<h2 id="intake">Synthetic intake / qualification</h2>
<p>Leave a field blank, or type nonsense like squares = banana: it refuses and
names what it still needs. Example that qualifies: architectural shingles, 32,
1, retail, no, spring. Names and addresses are not accepted at all.</p>
{f"<p><b>{e(d.intake_result['status'])}</b> -- {e(d.intake_result['rule'])}<br>Owed: {e('; '.join(d.intake_result['questions_owed']) or 'none')}</p>" if d.intake_result else ""}
<form method="post" action="/intake">
<label>Roof type <input name="roof_type" placeholder="architectural shingles"></label>
<label>Squares <input name="squares" placeholder="32"></label>
<label>Layers <input name="layers" placeholder="1"></label>
<label>Claim or retail <select name="claim_or_retail"><option value="">--</option>
<option>retail</option><option>claim</option></select></label>
<label>Solar <select name="solar"><option value="">--</option><option>no</option>
<option>yes</option></select></label>
<label>Timeline <input name="timeline" placeholder="spring"></label>
<button>Qualify</button></form>"""


def create_server(port=8788, directory=None, host=None):
    d = Demo(directory or os.environ.get("SPINE_DATA_DIR", ".sandbox"))
    lock = threading.Lock()  # threaded server, one demo state: serialize it

    class H(BaseHTTPRequestHandler):
        timeout = 10  # one stalled visitor cannot hold the page
        def _send(self, body, code=200, ctype="text/html; charset=utf-8", extra=()):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            for k, v in extra:
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(data)

        def do_GET(self):
            with lock:
                self._get()

        def _get(self):
            path = urlsplit(self.path).path
            if path == "/":
                body = page(d)
                d.error = None  # a gate refusal is shown once, not forever
                self._send(body)
            elif path == "/health":
                self._send("ok\n", ctype="text/plain; charset=utf-8")
            elif path == "/estimate.csv":
                self._send(estimate_csv(estimate_s1()),
                           ctype="text/csv; charset=utf-8",
                           extra=(("Content-Disposition",
                                   'attachment; filename="estimate-context.csv"'),))
            else:
                self._send("not found\n", 404, "text/plain; charset=utf-8")

        def do_POST(self):
            with lock:
                self._post()

        def _post(self):
            path = urlsplit(self.path).path
            if path not in {"/act", "/judge", "/intake", "/reset"}:
                self._send("not found\n", 404, "text/plain; charset=utf-8"); return
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                self._send("bad Content-Length\n", 400, "text/plain; charset=utf-8"); return
            if length < 0 or length > MAX_FORM_BYTES:
                self._send("form too large\n", 413, "text/plain; charset=utf-8"); return
            try:
                raw = self.rfile.read(length).decode("utf-8")
            except UnicodeDecodeError:
                self._send("form is not UTF-8\n", 400, "text/plain; charset=utf-8"); return
            form = {k: v[0] for k, v in parse_qs(raw).items()}
            d.error = None
            anchor = {"/act": "#queue", "/judge": "#judge",
                      "/intake": "#intake", "/reset": ""}[path]
            try:
                if path == "/reset":
                    d.reset()
                elif path == "/act":
                    if not form.get("id") or not form.get("verb"):
                        raise ValueError("missing action id or verb")
                    d.act(form["id"], form["verb"], form.get("reason", ""))
                elif path == "/judge":
                    text = form.get("text", "").strip()[:500]
                    mode = ("no_reply" if form.get("mode") == "no_reply"
                            else "message")
                    if mode == "message" and not text:
                        raise ValueError("type the customer's message first, "
                                         "or use a sample")
                    d.judge(text, status=form.get("status", "open"), mode=mode)
                else:
                    d.intake_result = qualify(form)
            except (ValueError, sqlite3.Error) as exc:  # shown, not hidden
                d.error = f"Gate refused: {exc}"
            # Post/redirect/get: refreshing the result never resubmits it.
            self.send_response(303)
            self.send_header("Location", "/" + anchor)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass

    # Localhost by default. SPINE_HOST is an explicit opt-in for a
    # host that must bind wider; the demo is synthetic either way.
    host = host or os.environ.get("SPINE_HOST", "127.0.0.1")
    return ThreadingHTTPServer((host, port), H), d


def serve(port=8788):
    server, _d = create_server(port)
    host = server.server_address[0]
    print(f"http://{host}:{port}  "
          f"({'localhost only' if host == '127.0.0.1' else 'SPINE_HOST opt-in'}"
          "; Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


def main(argv):
    if not argv or argv[0] in {"-h", "--help", "help"}:
        print(USAGE); return 0
    if argv[0] == "demo" and len(argv) == 1:
        print(run_demo(os.environ.get("SPINE_DATA_DIR"))); return 0
    if argv[0] == "serve" and len(argv) <= 2:
        try:
            port = int(argv[1]) if len(argv) == 2 else 8788
        except ValueError:
            port = -1
        if not 1 <= port <= 65535:
            print(f"port must be 1-65535\n{USAGE}", file=sys.stderr); return 2
        serve(port); return 0
    print(USAGE, file=sys.stderr); return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
