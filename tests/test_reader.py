"""Model-reader tests with a fake model, in-window 2026-12-11.

No model is needed to run these: the fake is a function. What is pinned
is the contract around the model -- fixed intents, literal evidence,
safer reading on disagreement, labeled keyword fallback -- plus the
draft check that keeps the terms-blank promise off the model.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spine.drafts import make_draft, template_draft  # noqa: E402
from spine.policy import decide, judge_thread  # noqa: E402
from spine.reader import read_message  # noqa: E402

fake = lambda intent, evidence: (lambda text:  # noqa: E731
                                 {"intent": intent, "evidence": evidence})


class ModelContract(unittest.TestCase):
    def test_agreeing_model_reading_is_used_and_labeled(self):
        text = "We went with someone else for the roof"
        r = read_message(text, model_fn=fake("chose_someone_else",
                                             "went with someone else"),
                         model_name="fake-7b")
        self.assertEqual(r.intent, "chose_someone_else")
        self.assertIn("local model fake-7b", r.source)
        self.assertEqual(decide(judge_thread(text, reading=r)).outcome,
                         "ESCALATE_TO_HUMAN")

    def test_model_can_catch_what_keywords_miss(self):
        text = "My brother-in-law is doing it over the holidays"
        r = read_message(text, model_fn=fake("chose_someone_else",
                                             "brother-in-law is doing it"))
        self.assertEqual(r.intent, "chose_someone_else")  # safer than replied
        self.assertIn("disagreed", r.note)

    def test_keyword_stop_is_never_softened_by_the_model(self):
        text = "Stop texting me"
        r = read_message(text, model_fn=fake("replied", "Stop"))
        self.assertEqual(r.intent, "stop")
        self.assertIn("safer reading (stop) wins", r.note)
        self.assertNotEqual(decide(judge_thread(text, reading=r)).outcome,
                            "FOLLOW_UP_DUE")

    def test_evidence_must_be_literally_in_the_message(self):
        r = read_message("Tuesday works for us",
                         model_fn=fake("booked", "Wednesday works"))
        self.assertIn("rejected", r.source)
        self.assertIn("keyword fallback", r.source)

    def test_intent_must_be_on_the_fixed_list(self):
        for bad in ("follow_up", "send_now", "", None):
            r = read_message("hello roof", model_fn=fake(bad, "hello"))
            self.assertIn("rejected", r.source, bad)

    def test_offline_and_unconfigured_are_labeled_fallbacks(self):
        def boom(text):
            raise ConnectionRefusedError
        r = read_message("Not interested anymore", model_fn=boom)
        self.assertEqual(r.intent, "stop")
        self.assertIn("model offline: keyword fallback", r.source)
        with mock.patch.dict(os.environ, {"SPINE_READER_MODEL": ""}):
            r = read_message("Not interested anymore")
        self.assertIn("keyword fallback", r.source)


class DraftSafety(unittest.TestCase):
    def test_rephrase_dropping_terms_blank_note_falls_back(self):
        body, source = make_draft(
            "S-4", 4, offer=True,
            model_fn=lambda base: "Friendly rephrase, 20% off today!")
        self.assertEqual(body, template_draft("S-4", 4, True))
        self.assertIn("dropped the terms-blank note", source)
        self.assertNotIn("20%", body)  # invented terms never ship

    def test_rephrase_keeping_the_note_is_used(self):
        base = template_draft("S-4", 4, True)
        note = base[base.index("["):]
        body, source = make_draft("S-4", 4, offer=True,
                                  model_fn=lambda b: "Short hello.\n" + note)
        self.assertIn(note, body)
        self.assertIn("prose only", source)


if __name__ == "__main__":
    unittest.main()
