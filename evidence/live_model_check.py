"""Print one live local-model reading, for the evidence record beside this.

This is the script that printed the captured run in
live-model-check-2026-12-11.md, recovered from where it was saved, with
two sanitization changes and no other edits to its calls or output lines:

1. The original changed directory to a hard-coded clone path on the
   owner's PC. This copy derives the repository root from its own
   location instead, so it runs from any clone.
2. The original forced SPINE_READER_MODEL and SPINE_READER_PORT. This
   copy uses the same values only as defaults, so the environment can
   override them (setting SPINE_READER_MODEL to an empty string runs
   the labeled keyword fallback).

The reader itself is localhost-only; see spine/reader.py. Run:
    python evidence/live_model_check.py
"""
import datetime
import os
import subprocess
import sys
import time

os.environ.setdefault("SPINE_READER_MODEL", "qwen2.5:7b-instruct-q4_K_M")
os.environ.setdefault("SPINE_READER_PORT", "11435")
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ".")
print("commit:", subprocess.check_output(
    ["git", "rev-parse", "HEAD"], text=True).strip())
print("python:", sys.version.split()[0])
print("local_time:",
      datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
print("model:", os.environ["SPINE_READER_MODEL"],
      "(local Ollama, localhost only)")
from spine.reader import read_message  # noqa: E402

msg = "My brother-in-law is doing it over the holidays"
print("input:", repr(msg))
t = time.time()
r = read_message(msg)
e = time.time() - t
print("intent:", r.intent)
print("evidence:", repr(r.evidence))
print("source:", r.source)
print("note:", r.note)
print(f"elapsed_seconds: {e:.2f}")
