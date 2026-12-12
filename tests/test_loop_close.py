"""Loop-closing, lost delivery, and hosting robustness (2026-12-11).

The AI-assisted review's third finding: after S-1 reached INDEPENDENTLY
VERIFIED the inbox row still said FOLLOW_UP_DUE, touch 2, because rows
came from the seed list. Rows now read the job store.
"""
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402


def s1(d):
    return next(a for a in d.actions.values() if a.thread_id == "S-1")


def row(d, tid="S-1"):
    return next((t, dec, n) for t, dec, n in d.inbox_view() if t.id == tid)


class LoopCloses(unittest.TestCase):
    def test_verified_send_flips_the_row_from_the_job_store(self):
        d = app.Demo(tempfile.mkdtemp())
        self.assertEqual(row(d)[1].outcome, "FOLLOW_UP_DUE")
        a = s1(d)
        d.act(a.id, "approve"); d.act(a.id, "execute")
        # Executed is not done: the row must not flip yet.
        self.assertEqual(row(d)[1].outcome, "FOLLOW_UP_DUE")
        self.assertIn("not yet verified", row(d)[2])
        d.act(a.id, "verify")
        t, dec, note = row(d)
        self.assertEqual(dec.outcome, "NOT_DUE")
        self.assertEqual(t.touches_sent, 2)
        # Cadence in code: touch 3 waits 48h (24/24/48/every 48).
        self.assertIn("touch 3 due in 48h (read from job store", note)
        self.assertIn("touch 3 due in 48h", app.page(d))

    def test_judge_no_reply_thread_goes_through_the_queue(self):
        d = app.Demo(tempfile.mkdtemp())
        _shown, dec, _r, extra = d.judge("", mode="no_reply")
        self.assertEqual(dec.outcome, "FOLLOW_UP_DUE")
        self.assertIn("queued", extra)
        a = next(x for x in d.actions.values() if x.thread_id == "JUDGE-1")
        for verb in ("approve", "execute", "verify"):
            d.act(a.id, verb)
        self.assertEqual(a.state, "INDEPENDENTLY VERIFIED")
        self.assertEqual(d.sandbox.jobs()["JUDGE-1"]["touches_sent"], 2)
        d.judge("", mode="no_reply")  # a second case never collides
        self.assertTrue(any(x.thread_id == "JUDGE-2"
                            for x in d.actions.values()))

    def test_lost_delivery_fails_verification_and_returns_to_owner(self):
        d = app.Demo(tempfile.mkdtemp())
        a = s1(d)
        with self.assertRaises(ValueError):
            d.act(a.id, "lose_delivery")  # nothing to lose before execute
        d.act(a.id, "approve"); d.act(a.id, "execute")
        self.assertIn("Simulate a lost delivery", app.page(d))
        d.act(a.id, "lose_delivery"); d.act(a.id, "verify")
        self.assertEqual(a.state, "EXECUTED")  # never called done
        self.assertFalse(a.verification["ok"])
        page = app.page(d)
        self.assertIn("Verification failed -- not done", page)
        self.assertIn("returned to the owner", page)
        self.assertEqual(row(d)[1].outcome, "FOLLOW_UP_DUE")  # no flip

    def test_no_unclosed_sqlite_connections(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", ResourceWarning)
            d = app.Demo(tempfile.mkdtemp())
            a = s1(d)
            d.act(a.id, "approve"); d.act(a.id, "execute"); d.act(a.id, "verify")
            d.inbox_view(); app.page(d)
            del d
            import gc; gc.collect()

    def test_deny_redraft_is_short_template_whatever_the_reason(self):
        from spine.actions import deny_with_reason
        from spine.drafts import template_draft
        d = app.Demo(tempfile.mkdtemp())
        a = s1(d)
        c = deny_with_reason(a, "mention the warranty")
        self.assertEqual(c.body, template_draft("S-1", a.touch, False, short=True))
        self.assertEqual(a.denial_reason, "mention the warranty")

    def test_host_defaults_localhost_and_spine_host_opts_in(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SPINE_HOST", None)
            server, _d = app.create_server(0, tempfile.mkdtemp())
            self.assertEqual(server.server_address[0], "127.0.0.1")
            server.server_close()
        with mock.patch.dict(os.environ, {"SPINE_HOST": "127.0.0.1"}):
            server, _d = app.create_server(0, tempfile.mkdtemp())
            server.server_close()


if __name__ == "__main__":
    unittest.main()
