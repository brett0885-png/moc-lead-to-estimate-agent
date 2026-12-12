"""Sandbox receiving stores: two local SQLite files, nothing else.

Structural sandbox: this module has no SMTP, HTTP-send, or real-address
path at all. 'Sending' means inserting a row in mail.db addressed to a
.invalid sandbox address and updating jobs.db.
"""
import sqlite3
from contextlib import closing
from pathlib import Path


class Sandbox:
    def __init__(self, directory):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mail_path = self.dir / "mail.db"
        self.jobs_path = self.dir / "jobs.db"
        with closing(sqlite3.connect(self.mail_path)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS mail (action_id TEXT PRIMARY KEY,"
                      " thread_id TEXT, recipient TEXT, body TEXT, touch INTEGER)")
        with closing(sqlite3.connect(self.jobs_path)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS jobs (thread_id TEXT PRIMARY KEY,"
                      " status TEXT, touches_sent INTEGER, last_action_id TEXT)")

    def seed_job(self, thread_id, status, touches_sent):
        with closing(sqlite3.connect(self.jobs_path)) as c, c:
            c.execute("INSERT OR IGNORE INTO jobs VALUES (?,?,?,NULL)",
                      (thread_id, status, touches_sent))

    def execute_send(self, action_id, thread_id, body, touch):
        with closing(sqlite3.connect(self.mail_path)) as c, c:
            c.execute("INSERT INTO mail VALUES (?,?,?,?,?)",
                      (action_id, thread_id, f"{thread_id.lower()}@sandbox.invalid",
                       body, touch))
        with closing(sqlite3.connect(self.jobs_path)) as c, c:
            cur = c.execute("UPDATE jobs SET touches_sent=?, last_action_id=? "
                            "WHERE thread_id=?", (touch, action_id, thread_id))
            if cur.rowcount != 1:
                raise KeyError(f"no sandbox job row for {thread_id}")

    def jobs(self):
        """Every job row, read from the store -- the inbox's source."""
        with closing(sqlite3.connect(self.jobs_path)) as c:
            return {row[0]: {"status": row[1], "touches_sent": row[2],
                             "last_action_id": row[3]}
                    for row in c.execute(
                        "SELECT thread_id, status, touches_sent, "
                        "last_action_id FROM jobs")}

    def simulate_lost_delivery(self, action_id):
        """Demo fault: the receiving mail store loses the row.

        Exists so verification failure can be shown on screen, not just
        claimed in tests. Sandbox only, like everything here.
        """
        with closing(sqlite3.connect(self.mail_path)) as c, c:
            return c.execute("DELETE FROM mail WHERE action_id=?",
                             (action_id,)).rowcount
