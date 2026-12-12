# Live local-model checks — Dec 11, 2026

Not a benchmark. These required a local model on the owner's main PC, so
this repository alone cannot reproduce them; tests in the repo use a fake
model and need no model at all.

## Why two different numbers appeared

There were two earlier runs, and the copy mixed them:

1. **Earlier run, development machine reaching the PC's local model over
   a tunnel.** The first call hit a 5-second timeout and fell back,
   labeled; after the timeout was raised to 10 seconds the retry took
   3.16s in the written run record. Commit `7f83682` rounded that to
   "3.2s" in README/DEMO. No screenshot or terminal capture was saved.
2. **On the PC itself, after that copy was pushed.** Fresh public clone
   at `7f83682`, Python 3.13.16: "My brother-in-law is doing it over the
   holidays" read as `chose_someone_else`, page label "local model
   qwen2.5:7b-instruct-q4_K_M + keyword check", keyword reader said
   `replied`, safer reading won, `ESCALATE_TO_HUMAN`, 3.08s in the
   written run record. No screenshot or terminal capture was saved for
   this run either.

So 3.2s and 3.08s were different runs, neither with a saved capture.
Neither timing is claimed in README/DEMO anymore.

## The captured run (the only timing claimed)

Re-run Dec 11, 2026 at 22:16 America/Chicago on the owner's main PC,
fresh public clone at `b09120d`, calling the repo's reader directly.
Terminal output, copied exactly:

```
commit: b09120d629f9f224d5e7919a811c8478a87c130b
python: 3.13.16
local_time: 2026-12-11T22:16:57-06:00
model: qwen2.5:7b-instruct-q4_K_M (local Ollama, localhost only)
input: 'My brother-in-law is doing it over the holidays'
intent: chose_someone_else
evidence: 'My brother-in-law is doing it over the holidays'
source: local model qwen2.5:7b-instruct-q4_K_M + keyword check
note: Readers disagreed (model: chose_someone_else, keyword: replied); the safer reading (chose_someone_else) wins and a human gets the thread.
elapsed_seconds: 3.09
```

The script that printed that capture is
[`live_model_check.py`](live_model_check.py), added to the repo after
the run. It was recovered from where it was saved, with two
sanitization changes stated in its header: the hard-coded clone path
on the owner's PC became the repository root derived from the script's
own location, and the forced model/port became environment-overridable
defaults with the same values. Its calls and output lines are otherwise
the original's. With no local model it prints the reader's labeled
keyword fallback instead; only a run on a machine with the model can
confirm the model answer above.

That is one call on one synthetic message. It shows the local model
actually gave that answer on that machine at that time; it is not an
accuracy or speed benchmark, and a reader-only call does not by itself
show the page.

Before recording any demo, re-run the check through the page on the
recording machine and confirm the on-screen label says the model ran;
do not present the timing above as that fresh run.
