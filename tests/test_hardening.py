"""Judge-eye hardening tests, in-window 2026-12-11 (evening audit).

Each test pins breakage the audit actually reproduced first: nonsense
intake qualifying, bad UTF-8 dropping the connection, unknown routes
answering 200, a non-deterministic demo, an invented denial reason,
no way to reset, and buttons for moves the state machine forbids.
"""
import csv
import io
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402
from spine.audit import estimate_csv  # noqa: E402
from spine.estimate import estimate_s1  # noqa: E402
from spine.intake import qualify  # noqa: E402
from spine.policy import decide, judge_thread  # noqa: E402

FULL = {"roof_type": "architectural shingles", "squares": "32", "layers": "1",
        "claim_or_retail": "retail", "solar": "no", "timeline": "spring"}


class IntakeValidation(unittest.TestCase):
    def test_nonsense_does_not_qualify(self):
        r = qualify({**FULL, "squares": "banana", "layers": "-3",
                     "claim_or_retail": "maybe", "solar": "perhaps"})
        self.assertEqual(r["status"], "NEEDS_INFO")
        self.assertEqual(sorted(r["invalid"]),
                         ["claim_or_retail", "layers", "solar", "squares"])
        self.assertTrue(any("banana" in q for q in r["questions_owed"]))

    def test_edges(self):
        for bad in ({"squares": "0"}, {"squares": "NaN"}, {"squares": "-1"},
                    {"layers": "1.5"}, {"layers": "9"}):
            self.assertEqual(qualify({**FULL, **bad})["status"], "NEEDS_INFO", bad)
        self.assertEqual(qualify({**FULL, "squares": "32.5",
                                  "claim_or_retail": "Claim"})["status"],
                         "QUALIFIED")


class DemoAndQueue(unittest.TestCase):
    def test_demo_output_is_byte_identical_and_rerunnable_in_same_dir(self):
        with mock.patch.dict(os.environ, {"SPINE_OLLAMA_MODEL": "", "SPINE_READER_MODEL": ""}):
            d = tempfile.mkdtemp()
            self.assertEqual(app.run_demo(d), app.run_demo(d))  # no id collision
            self.assertEqual(app.run_demo(), app.run_demo())

    def test_counts_are_computed_and_claim_no_accuracy(self):
        with mock.patch.dict(os.environ, {"SPINE_OLLAMA_MODEL": "", "SPINE_READER_MODEL": ""}):
            d = app.Demo(tempfile.mkdtemp())
            c = app.verified_counts(d)
            self.assertEqual((c["synthetic_threads"], c["follow_up_due"],
                              c["drafts_for_threads_not_due"], c["real_sends"]),
                             (11, 2, 0, 0))
            self.assertEqual(sum(c["outcomes"].values()), 11)
            self.assertNotIn("accuracy", [k for k in c if k != "outcomes"])
            self.assertIn("no accuracy number", app._counts_text(d))

    def test_blank_denial_reason_is_not_invented(self):
        d = app.Demo(tempfile.mkdtemp())
        a = next(iter(d.actions.values()))
        with self.assertRaises(ValueError):
            d.act(a.id, "deny_reason", "   ")
        self.assertEqual(a.state, "PROPOSED")

    def test_reset_gives_a_fresh_queue_and_sandbox(self):
        d = app.Demo(tempfile.mkdtemp())
        a = next(x for x in d.actions.values() if x.thread_id == "S-1")
        d.act(a.id, "approve"); d.act(a.id, "execute"); d.act(a.id, "verify")
        old = d.sandbox.dir
        d.reset()
        self.assertNotEqual(d.sandbox.dir, old)
        self.assertEqual(d.sandbox.dir.parent, old)  # never litters the repo
        self.assertTrue(all(x.state == "PROPOSED" for x in d.actions.values()))
        b = next(x for x in d.actions.values() if x.thread_id == "S-1")
        d.act(b.id, "approve"); d.act(b.id, "execute")  # no stale-row collision
        self.assertTrue(b.verify(d.sandbox)["ok"])

    def test_page_offers_only_legal_moves_and_shows_timeout(self):
        d = app.Demo(tempfile.mkdtemp())
        a = next(x for x in d.actions.values() if x.thread_id == "S-1")
        self.assertNotIn('value="execute"', app.page(d).split("S-4")[0]
                         .split("Approval queue")[1])
        a.created_at -= a.timeout_seconds + 1
        rendered = app.page(d)  # timeout is applied on view, not just approve
        self.assertEqual(a.state, "DENIED")
        self.assertIn("approval timeout", rendered)

    def test_stop_phrases_a_judge_actually_types(self):
        for text, want in [("Stop texting me", "ESCALATE_TO_HUMAN"),
                           ("We hired another roofer", "ESCALATE_TO_HUMAN"),
                           ("Unsubscribe", "DO_NOT_CONTACT"),
                           ("Don't contact me again", "DO_NOT_CONTACT"),
                           ("Leave me alone", "ESCALATE_TO_HUMAN")]:
            self.assertEqual(decide(judge_thread(text)).outcome, want, text)

    def test_csv_parses_as_csv(self):
        rows = list(csv.reader(io.StringIO(estimate_csv(estimate_s1()))))
        self.assertTrue(all(len(r) == 6 for r in rows))
        self.assertEqual(rows[-1][4], "12680.64")
        self.assertIn("State Farm, Oct 2026", rows[1][5])  # comma survived

    def test_cli(self):
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(app.main(["--help"]), 0)
            self.assertEqual(app.main(["bogus"]), 2)
            self.assertEqual(app.main(["serve", "notaport"]), 2)
            self.assertEqual(app.main(["serve", "99999"]), 2)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.demo = app.create_server(0, tempfile.mkdtemp())
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.opener = urllib.request.build_opener(NoRedirect)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def req(self, path, data=None, raw=None):
        body = raw if raw is not None else (
            urllib.parse.urlencode(data).encode() if data is not None else None)
        try:
            with self.opener.open(urllib.request.Request(self.base + path, data=body),
                                  timeout=5) as r:
                return r.status, r.read().decode(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), dict(e.headers)

    def test_routes_and_status_codes(self):
        self.assertEqual(self.req("/")[0], 200)
        self.assertIn("3-minute tour", self.req("/")[1])
        self.assertEqual(self.req("/health")[:2], (200, "ok\n"))
        code, body, head = self.req("/estimate.csv")
        self.assertEqual(code, 200); self.assertIn("12680.64", body)
        self.assertIn("attachment", head["Content-Disposition"])
        self.assertEqual(self.req("/nope")[0], 404)
        self.assertEqual(self.req("/nope", {"a": "1"})[0], 404)

    def test_malformed_input_gets_an_answer_not_a_dropped_socket(self):
        self.assertEqual(self.req("/judge", raw=b"text=\xff\xfe")[0], 400)
        self.assertEqual(self.req("/judge", raw=b"text=" + b"x" * 20000)[0], 413)
        self.assertEqual(self.req("/health")[0], 200)  # still alive

    def test_post_redirects_and_gate_error_shows_once(self):
        code, _b, head = self.req("/judge", {"text": "Stop texting me"})
        self.assertEqual((code, head["Location"]), (303, "/#judge"))
        self.assertIn("ESCALATE_TO_HUMAN", self.req("/")[1])
        self.req("/act", {"id": "nope", "verb": "approve"})
        self.assertIn("Gate refused", self.req("/")[1])
        self.assertNotIn("Gate refused", self.req("/")[1])  # not sticky
        self.req("/intake", {**FULL, "squares": "banana"})
        page = self.req("/")[1]
        self.assertIn("NEEDS_INFO", page); self.assertIn("banana", page)

    def test_full_queue_over_http_then_reset(self):
        self.req("/reset", {})
        a = next(x for x in self.demo.actions.values() if x.thread_id == "S-1")
        for verb in ("approve", "execute", "verify"):
            self.assertEqual(self.req("/act", {"id": a.id, "verb": verb})[0], 303)
        self.assertIn("INDEPENDENTLY VERIFIED", self.req("/")[1])
        self.req("/reset", {})
        self.assertTrue(all(x.state == "PROPOSED"
                            for x in self.demo.actions.values()))


if __name__ == "__main__":
    unittest.main()
