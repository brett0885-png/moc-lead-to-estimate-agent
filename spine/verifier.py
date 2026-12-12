"""Independent verifier.

Deliberately imports nothing from the acting components (no policy,
drafts, stores, or actions). It opens the receiving SQLite files
read-only, the way an outside auditor would, and reports only what the
stores themselves say. An agent log line or a flag the agent set is
evidence of nothing.
"""
import sqlite3
from contextlib import closing
from pathlib import Path


def _ro(path):
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)


def verify(mail_path, jobs_path, action_id, thread_id, expected_body, touch):
    try:
        with closing(_ro(mail_path)) as c:
            mail = c.execute("SELECT thread_id, recipient, body, touch FROM mail "
                             "WHERE action_id=?", (action_id,)).fetchone()
        with closing(_ro(jobs_path)) as c:
            job = c.execute("SELECT status, touches_sent, last_action_id FROM jobs "
                            "WHERE thread_id=?", (thread_id,)).fetchone()
    except sqlite3.Error as exc:
        return {"ok": False, "reason": f"receiving store unreadable: {exc}",
                "mail": None, "job": None}
    if mail is None:
        return {"ok": False, "reason": "no row in mail store for this action",
                "mail": None, "job": job}
    if mail[0] != thread_id or mail[2] != expected_body or mail[3] != touch:
        return {"ok": False, "reason": "mail store row does not match approved action",
                "mail": mail, "job": job}
    if job is None or job[1] != touch or job[2] != action_id:
        return {"ok": False, "reason": "job store does not show this action applied",
                "mail": mail, "job": job}
    return {"ok": True, "reason": "read back directly from mail.db and jobs.db",
            "mail": mail, "job": job}
