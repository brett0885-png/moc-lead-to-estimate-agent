# MOC Lead-to-Estimate Agent

A specialized roofing lead-handling agent for Agent Stack 48
(Track 01 — Specialized AI Agents): a messy inbox becomes a
rule-explained follow-up decision, an exact draft in a human approval
queue, and a four-state proof trail. Estimate context is labeled and
traceable. Nothing sends to a real customer.

## Build window

- Window start: **Friday, December 11, 2026, 10:00 America/Chicago**
  (16:00 UTC)
- Window close: Sunday, December 13, 2026, 09:00 America/Chicago
  (15:00 UTC)
- This repository was created in-window on December 11, 2026, and this
  README is its first commit.
- All submitted code in this repository is written in-window. It is not
  copied from any prior harness or prototype.

## Pre-existing inputs, disclosed plainly

The following existed before the window and are inputs/data only, not
submitted code:

- A roofing pricing basis assembled from anonymized completed-job
  totals and a labeled carrier Xactimate reference. No customer names,
  street addresses, phone numbers, or claim/policy IDs are in this
  repository. Job figures, where used, are anonymized totals only.
- The business owner's dictated follow-up model (cadence 24h / 24h /
  48h / every 48h, reply suppression, human approval before any send).
- Synthetic inbox threads and rule-derived labels prepared for research.
  Synthetic data is labeled synthetic.
- A December 7, 2026 research harness used to study the follow-up
  model. Its code is not copied here, and its results are not claimed
  as in-window results. The in-window build is re-measured in-window,
  or no result is claimed.

Planning notes (run sheet, demo design, data sheet) were also staged
before the window. No product code was built before the window for
this submission.

## Trust model

Every action carries one of four states:

1. `PROPOSED` — drafted, nothing done
2. `APPROVED` — a human approved the exact action/wording
3. `EXECUTED` — the action was taken (in the demo, against sandbox
   stores only)
4. `INDEPENDENTLY VERIFIED` — the result was read back directly from
   the receiving store by a step independent of the one that acted

A draft is never presented as proof of execution. If a customer has
replied, suppression wins: automation stops and the thread routes to a
human. Pricing gaps are named, never invented.

## Status

First working spine slice built and tested in-window on December 11,
2026: synthetic inbox with rule-explained decisions (reply suppression
featured first, do-not-contact hard stop, stop-contacting escalation,
won/lost/dead, needs-info, out-of-scope, judge-supplied input), the
four-state approval queue (approve / deny / deny-with-reason / timeout
auto-deny), sandbox SQLite mail + job stores with an independent
read-only verifier, and labeled estimate context for the synthetic
S-1 geometry with gaps named. 15 unit tests pass. Synthetic intake/qualification (missing facts refused, identity fields not accepted), synthetic insurance scope-audit flags (priced: nothing), and traceable estimate CSV context are also in. Not yet done: the
scored full-inbox run, demo video, and any live judge URL — no accuracy
number is claimed: the frozen labels were derived under a superseded
cadence, so a run against them would be divergence, not accuracy, and
minutes-saved is dropped. Labels are rule-derived and disclosed as such.

The deterministic rule engine is the decision authority. A small local
model is optional and prose-only: set `SPINE_OLLAMA_MODEL=qwen2.5:0.5b`
(and optionally `SPINE_OLLAMA_PORT`, default 11434, localhost only)
to have local Ollama rephrase drafts. Without it, exact templates are
used. Determinism is claimed for policy and states, not model prose.

## Run (Python 3.10+, standard library only)

```sh
python3 -m unittest discover -s tests -v   # tests, no model required
python3 app.py demo                        # headless end-to-end pass
python3 app.py serve                       # web UI, http://127.0.0.1:8788
```

The server binds localhost only. Execution writes local sandbox SQLite
stores (`SPINE_DATA_DIR`, default `.sandbox/`); there is no real send
path in the code at all.
