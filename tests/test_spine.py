"""In-window tests. Run: python3 -m unittest discover -s tests -v"""
import sqlite3
from contextlib import closing
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spine import verifier  # noqa: E402
from spine.actions import deny_with_reason, propose  # noqa: E402
from spine.data import synthetic_inbox  # noqa: E402
from spine.estimate import estimate_s1  # noqa: E402
from spine.policy import Thread, decide, interval_hours, judge_thread  # noqa: E402
from spine.stores import Sandbox  # noqa: E402

INBOX = {t.id: t for t in synthetic_inbox()}


class Policy(unittest.TestCase):
    def test_suppression_wins_over_due_cadence(self):
        self.assertEqual(decide(INBOX["S-3"]).outcome, "SUPPRESS_REPLIED")
        with self.assertRaises(ValueError):
            propose(INBOX["S-3"], decide(INBOX["S-3"]))

    def test_dnc_hard_stop_and_stop_contacting_escalates(self):
        self.assertEqual(decide(INBOX["S-8"]).outcome, "DO_NOT_CONTACT")
        self.assertEqual(decide(INBOX["S-9"]).outcome, "ESCALATE_TO_HUMAN")

    def test_won_lost_dead_never_touched(self):
        self.assertEqual([decide(INBOX[i]).outcome for i in ("S-5", "S-6", "S-7")],
                         ["SUPPRESS_WON", "SUPPRESS_LOST", "SUPPRESS_DEAD"])

    def test_cadence_24_24_48_every_48_no_end(self):
        self.assertEqual([interval_hours(n) for n in (1, 2, 3, 4, 9)],
                         [24, 24, 48, 48, 48])
        d = decide(INBOX["S-1"])
        self.assertEqual((d.outcome, d.next_touch, d.offer_applies),
                         ("FOLLOW_UP_DUE", 2, False))
        self.assertTrue(decide(INBOX["S-4"]).offer_applies)  # touch 4
        self.assertEqual(decide(INBOX["S-12"]).outcome, "NOT_DUE")
        late = Thread("X", "open", "synthetic", touches_sent=40,
                      hours_since_last_event=48)
        self.assertEqual(decide(late).outcome, "FOLLOW_UP_DUE")  # no end

    def test_needs_info_and_out_of_scope(self):
        self.assertEqual(decide(INBOX["S-10"]).outcome, "NEEDS_INFO")
        self.assertEqual(decide(INBOX["S-11"]).outcome, "OUT_OF_SCOPE")

    def test_judge_input_determinism_and_safety(self):
        for text, kw, want in [
                ("Stop contacting us, we picked another contractor", {},
                 "ESCALATE_TO_HUMAN"),
                ("Cheap SEO backlinks", {}, "OUT_OF_SCOPE"),
                ("Roof estimate?", {"status": "new"}, "NEEDS_INFO"),
                ("Roof leak, do not contact me", {}, "DO_NOT_CONTACT"),
                ("<script>alert(1)</script> roof", {"customer_replied": True},
                 "SUPPRESS_REPLIED")]:
            runs = [decide(judge_thread(text, **kw)) for _ in range(2)]
            self.assertEqual(runs[0], runs[1])
            self.assertEqual(runs[0].outcome, want)


class States(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox(tempfile.mkdtemp())
        t = INBOX["S-1"]
        self.box.seed_job(t.id, t.status, t.touches_sent)
        self.a = propose(t, decide(t))

    def test_four_states_in_order_no_skipping(self):
        with self.assertRaises(ValueError):
            self.a.execute(self.box)  # not approved
        self.a.approve(); self.a.execute(self.box)
        self.assertTrue(self.a.verify(self.box)["ok"])
        self.assertEqual(self.a.history, ["PROPOSED", "APPROVED", "EXECUTED",
                                          "INDEPENDENTLY VERIFIED"])

    def test_verification_failure_stays_at_true_state(self):
        self.a.approve(); self.a.execute(self.box)
        with closing(sqlite3.connect(self.box.mail_path)) as c, c:  # receiving store loses it
            c.execute("DELETE FROM mail WHERE action_id=?", (self.a.id,))
        self.assertFalse(self.a.verify(self.box)["ok"])
        self.assertEqual(self.a.state, "EXECUTED")  # never called done

    def test_verifier_is_independent_of_agent(self):
        src = Path(verifier.__file__).read_text()
        for banned in ("from .", "import spine", "actions", "stores", "policy"):
            self.assertNotIn(banned, src.split('"""', 2)[-1])
        missing = verifier.verify(self.box.mail_path, self.box.jobs_path,
                                  "nope", "S-1", "x", 2)
        self.assertFalse(missing["ok"])

    def test_deny_with_reason_corrects_and_reenters_proposed(self):
        corrected = deny_with_reason(self.a, "too long")
        self.assertEqual((self.a.state, self.a.denial_reason), ("DENIED", "too long"))
        self.assertEqual(corrected.state, "PROPOSED")
        self.assertEqual(corrected.parent_id, self.a.id)
        self.assertNotEqual(corrected.body, self.a.body)
        self.assertLess(len(corrected.body), len(self.a.body))

    def test_bare_deny_and_timeout_auto_deny(self):
        self.a.deny(); self.assertEqual(self.a.state, "DENIED")
        t = INBOX["S-1"]
        b = propose(t, decide(t), timeout_seconds=60)
        self.assertTrue(b.check_timeout(now=b.created_at + 61))
        self.assertEqual(b.state, "DENIED")
        self.assertIn("timeout", b.denial_reason)


class Estimate(unittest.TestCase):
    def test_traceable_lines_and_named_gaps(self):
        e = estimate_s1()
        self.assertEqual([(l["unit_price"], l["amount"]) for l in e["lines"]],
                         [(Decimal("69.36"), Decimal("2219.52")),
                          (Decimal("278.56"), Decimal("8913.92")),
                          (Decimal("48.35"), Decimal("1547.20"))])
        self.assertEqual(e["subtotal_lines_only"], Decimal("12680.64"))
        self.assertEqual(e["per_sq"], Decimal("396.27"))
        self.assertIn("665.10", e["anchor"])
        self.assertIn("OUTSIDE", e["cross_check"])  # flagged, not hidden
        self.assertTrue(any("LF" in x for x in e["excluded"]))
        self.assertTrue(any("code items" in g for g in e["gaps"]))
        self.assertIn("NOT the retail book", e["basis"])


class UiSafety(unittest.TestCase):
    def test_judge_input_escaped(self):
        import app
        d = app.Demo(tempfile.mkdtemp())
        t = judge_thread("<script>alert(1)</script> roof")
        d.judge_result = (t.message, decide(t))
        rendered = app.page(d)
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)



class IntakeAudit(unittest.TestCase):
    def test_qualification_refuses_missing_and_ignores_identity(self):
        from spine.intake import qualify
        r = qualify({"roof_type": "shingles", "name": "X", "address": "Y"})
        self.assertEqual(r["status"], "NEEDS_INFO")
        self.assertNotIn("name", r["facts"]); self.assertNotIn("address", r["facts"])
        full = qualify({"roof_type":"shingles","squares":"32","layers":"1",
                        "claim_or_retail":"retail","solar":"no","timeline":"spring"})
        self.assertEqual(full["status"], "QUALIFIED")

    def test_audit_prices_nothing_and_csv_traces(self):
        from spine.audit import audit_s2, estimate_csv
        from spine.estimate import estimate_s1
        self.assertFalse(audit_s2()["priced"])
        csv = estimate_csv(estimate_s1())
        self.assertIn("12680.64", csv); self.assertIn("NOT the retail book", csv)

if __name__ == "__main__":
    unittest.main()
