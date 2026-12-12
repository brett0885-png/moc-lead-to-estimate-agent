"""Judge-box fixes, in-window 2026-12-11 (AI-assisted review of 41605e5).

The review typed ordinary replies into the box and got FOLLOW_UP_DUE
with the rule text "no customer reply", because reply status came only
from an unchecked checkbox. These tests pin the review's exact phrases:
typed text is the customer's latest message by default, and no reading
of a real message can produce a follow-up.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402
from spine.policy import decide, judge_thread  # noqa: E402
from spine.reader import INTENTS, keyword_read  # noqa: E402


class ExactReviewPhrases(unittest.TestCase):
    def outcome(self, text, **kw):
        return decide(judge_thread(text, **kw)).outcome

    def test_yes_come_look_tuesday_is_never_followed_up(self):
        text = "Yes please come look at the roof Tuesday, thanks"
        self.assertEqual(keyword_read(text).intent, "booked")
        self.assertEqual(self.outcome(text), "SUPPRESS_REPLIED")

    def test_went_with_someone_else_is_never_followed_up(self):
        text = "We went with someone else for the roof"
        self.assertEqual(keyword_read(text).intent, "chose_someone_else")
        self.assertEqual(self.outcome(text), "ESCALATE_TO_HUMAN")

    def test_not_interested_is_never_followed_up(self):
        for text in ("Not interested anymore",
                     "Not interested anymore, thanks"):
            self.assertEqual(keyword_read(text).intent, "stop", text)
            self.assertEqual(self.outcome(text), "ESCALATE_TO_HUMAN", text)

    def test_dont_stop_contacting_me_escalates_safely(self):
        # Ambiguous negation containing a stop phrase: a human decides,
        # automation never chases it either way.
        for text in ("Please don't stop contacting me",
                     "Please don't stop contacting me about the roof estimate"):
            self.assertEqual(self.outcome(text), "ESCALATE_TO_HUMAN", text)

    def test_wider_stop_phrases_fail_safe(self):
        for text, intent in [("We hired a crew yesterday", "chose_someone_else"),
                             ("Already hired, thanks", "chose_someone_else"),
                             ("No longer need a roof", "stop"),
                             ("We no longer need this", "stop"),
                             ("Not interested", "stop")]:
            self.assertEqual(keyword_read(text).intent, intent, text)
            self.assertNotEqual(self.outcome(text), "FOLLOW_UP_DUE", text)

    def test_no_typed_message_can_be_follow_up_due(self):
        for text in ("ok", "Tuesday works", "hmm", "call me", "roof",
                     "Cheap SEO backlinks", "when?", "thanks!"):
            r = keyword_read(text)
            self.assertIn(r.intent, INTENTS)
            self.assertIn(r.evidence, text)  # evidence is literal
            self.assertNotEqual(self.outcome(text), "FOLLOW_UP_DUE", text)

    def test_no_reply_simulation_is_the_only_due_path(self):
        d = decide(judge_thread("", mode="no_reply"))
        self.assertEqual((d.outcome, d.next_touch), ("FOLLOW_UP_DUE", 2))
        self.assertIn("30h", d.rule)

    def test_box_defaults_to_customer_message(self):
        page = app.page(app.Demo(tempfile.mkdtemp()))
        self.assertIn("This is the customer's latest message", page)
        self.assertIn('value="message" checked', page)
        self.assertIn("Simulate: no reply yet, 30h since our last touch", page)
        self.assertNotIn('type="checkbox" name="replied"', page)


if __name__ == "__main__":
    unittest.main()
