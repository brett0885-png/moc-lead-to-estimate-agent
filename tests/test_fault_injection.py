"""Verifier fault injection, in-window 2026-12-11.

One honest, deterministic measurement: break the receiving stores in
each way the verifier claims to catch, and count what it catches. This
is a reliability check, not a sample and not an accuracy number. Run it
alone to see the table:

    python3 tests/test_fault_injection.py
"""
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spine import verifier  # noqa: E402
from spine.stores import Sandbox  # noqa: E402

BODY = "exact approved wording"


def _sent():
    box = Sandbox(tempfile.mkdtemp())
    box.seed_job("S-1", "open", 1)
    box.execute_send("A-1", "S-1", BODY, 2)
    return box


def _check(box):
    return verifier.verify(box.mail_path, box.jobs_path, "A-1", "S-1", BODY, 2)


def _sql(path, statement):
    with closing(sqlite3.connect(path)) as c, c:
        c.execute(statement)


def run_fault_injection():
    """Return [(fault, caught, verifier_reason)], one fresh sandbox each."""
    def no_mail_row(box):
        _sql(box.mail_path, "DELETE FROM mail WHERE action_id='A-1'")

    def altered_body(box):
        _sql(box.mail_path, "UPDATE mail SET body='different words'")

    def wrong_touch(box):
        _sql(box.mail_path, "UPDATE mail SET touch=3")

    def job_not_updated(box):
        _sql(box.jobs_path,
             "UPDATE jobs SET touches_sent=1, last_action_id=NULL")

    def unreadable_store(box):
        Path(box.mail_path).write_bytes(b"this is not a sqlite file")

    faults = [("no mail row", no_mail_row),
              ("altered body", altered_body),
              ("wrong touch number", wrong_touch),
              ("job row not updated", job_not_updated),
              ("unreadable store", unreadable_store)]
    results = []
    for name, break_it in faults:
        box = _sent()
        assert _check(box)["ok"], f"control failed before {name}"
        break_it(box)
        r = _check(box)
        results.append((name, not r["ok"], r["reason"]))
    return results


class FaultInjection(unittest.TestCase):
    def test_unbroken_control_verifies(self):
        self.assertTrue(_check(_sent())["ok"])

    def test_every_injected_fault_is_caught(self):
        results = run_fault_injection()
        caught = sum(ok for _n, ok, _r in results)
        self.assertEqual((caught, len(results)), (5, 5), results)


if __name__ == "__main__":
    results = run_fault_injection()
    for name, caught, reason in results:
        print(f"{'CAUGHT' if caught else 'MISSED'}  {name}: {reason}")
    print(f"fault injection: {sum(c for _n, c, _r in results)}/"
          f"{len(results)} caught (deterministic; unbroken control "
          "verifies first)")
