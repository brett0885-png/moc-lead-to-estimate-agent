# Follow-Up Agent That Knows When to Stop

MOC lead-to-estimate agent, for a small Texas roofer.

For a small Texas roofer, an agent that follows up on every quiet
estimate, never chases a customer who already answered, and only calls
a send done after reading it back. Built for Agent Stack 48 (Track 01 —
Specialized AI Agents) on an 11-thread synthetic inbox. Estimate context
is labeled and traceable. Nothing sends to a real customer.

**The model reads. The rules decide. You approve, the store proves.**
An optional local model reads a customer's latest message into one fixed
intent, quoting the words it relied on; a keyword reader checks it, and
on disagreement the safer reading wins. The model never decides who gets
contacted. The estimate context is line-only, not a quote.

## Quick start (3 minutes, standard library only; tested on Python 3.12.3)

```sh
python3 -m unittest discover -s tests -v   # 53 tests, no model required
python3 app.py demo                        # headless end-to-end pass
python3 app.py serve                       # web UI, http://127.0.0.1:8788
```

No installs, no keys, no network. The web UI opens with a numbered
3-minute tour and a reset button, and Reset always puts it back
(fresh queue and sandbox; tested).
`python3 app.py demo` is byte-identical between runs in the default
(no-model) configuration and always runs in a fresh sandbox. A script
outline for walking the demo is in [DEMO.md](DEMO.md).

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

Working spine built and tested in-window on December 11, 2026, then
fixed the same evening against two AI-assisted reviews that ran it and
reproduced real breakage. What the page actually does now:

- **Inbox from the job store.** 11 synthetic threads with rule-explained
  decisions (reply suppression first, do-not-contact hard stop,
  stop-contacting escalation, won/lost/dead, needs-info, out-of-scope,
  not-due). After a verified send the S-1 row flips on screen to
  NOT_DUE, "touch 3 due in 48h (read from job store)". Executed but
  unverified is labeled exactly that and does not flip.
- **Judge box.** Typed text is the customer's latest message by default,
  so no typed reply can come back "no customer reply, follow up due" —
  every reading of a real message stops automation or routes to a human.
  The review's exact phrases are tests ("Yes please come look at the roof
  Tuesday, thanks", "We went with someone else for the roof", "Not
  interested anymore" — none is followed up; "Please don't stop
  contacting me" escalates to a human). The explicit "Simulate: no reply
  yet, 30h since our last touch" choice queues a real draft you can
  approve, execute and verify in the queue.
- **Model reader** (`spine/reader.py`). With `SPINE_READER_MODEL` set, a
  local Ollama model (localhost only, 10s timeout) returns one intent
  from a fixed list plus evidence; the answer is rejected unless the
  evidence is literally in the message. Model and keyword reader are
  compared, the safer reading wins, and the page says which reader ran
  (`model offline: keyword fallback` when none answers). Checked live
  Dec 11 against a local `qwen2.5:7b-instruct-q4_K_M`: "My
  brother-in-law is doing it over the holidays" read as
  `chose_someone_else` (3.09s in the captured re-run), where keywords alone said `replied` —
  not a benchmark; captured record, and why earlier 3.2s/3.08s written-record timings are no longer claimed, in
  [evidence/live-model-check-2026-12-11.md](evidence/live-model-check-2026-12-11.md)
  (it needs a local model, so the repo alone cannot reproduce it). Tests use a fake model.
- **Four-state queue.** Approve the exact wording / deny / deny with
  reason. The reason is recorded and returned, but the re-draft is the
  short template whatever the reason says — no wording change is
  pretended. Approval timeout auto-deny is applied whenever the page is
  viewed or an action is attempted (there is no background timer), and
  the card shows it. "Simulate a lost delivery" deletes the sandbox mail
  row after execute; verification then fails, the state stays `EXECUTED`,
  and the card says it is returned to the owner.
- **Separate read-only check.** `spine/verifier.py` imports nothing from
  the agent and opens both receiving stores read-only. It runs in the
  same process, on the files the actor wrote — that is the honest scope
  of "independent" here.
- Intake/qualification (missing or nonsense facts refused, identity
  fields not accepted), insurance scope-audit flags (priced: nothing),
  traceable estimate CSV context, reset, 404/400/413, deterministic
  headless demo.

53 unit tests pass on Python 3.12.3 with zero warnings
(`python3 -W error::ResourceWarning -m unittest discover -s tests`).
Not done: any live judge URL, video in this repository, a reading-
accuracy measurement (that needs the owner's own hand labels, not
invented ones), or a full estimate engine. No accuracy or minutes-saved
number is claimed.

**One deterministic measurement — verifier fault injection.**
`python3 tests/test_fault_injection.py` breaks the receiving stores five
ways (no mail row, altered body, wrong touch number, job row not
updated, unreadable store), with an unbroken control verifying first:
**5/5 caught**, as run Dec 11. A reliability check, not a sample.

## Verified counts (computed, not typed in)

`python3 app.py demo` prints these from the run itself, and the UI
shows them live. The inbox starts at FOLLOW_UP_DUE x2, NOT_DUE x1 (and
one each of DO_NOT_CONTACT, ESCALATE_TO_HUMAN, NEEDS_INFO, OUT_OF_SCOPE,
SUPPRESS_DEAD, SUPPRESS_LOST, SUPPRESS_REPLIED, SUPPRESS_WON); by the
end of the headless demo S-1's verified send has flipped its own row, so
it prints FOLLOW_UP_DUE x1, NOT_DUE x2, 0 drafts proposed for threads
not due, 1 action independently verified, 1 denied with a reason, 0 real
sends (no send path exists in the code). These are
counts of what this synthetic run did. They are not an accuracy,
precision, or time-saved claim, and no such claim is made anywhere in
this repository: the frozen labels were derived under a superseded
cadence, so scoring against them would measure divergence, not
accuracy. Whether to publish a divergence table or re-rule the labels
is the owner's call, still open.

## Architecture

| Piece | File | Job |
|---|---|---|
| Reader | `spine/reader.py` | Optional local model + keyword reader; fixed intents, literal evidence, safer on disagreement |
| Policy | `spine/policy.py` | Deterministic decisions; safety stops before cadence math |
| Drafts | `spine/drafts.py` | Exact template by default; optional local model, prose only |
| Four states | `spine/actions.py` | PROPOSED/APPROVED/EXECUTED/VERIFIED, deny-with-reason, timeout auto-deny |
| Sandbox stores | `spine/stores.py` | Two local SQLite files; no SMTP or send path at all |
| Verifier | `spine/verifier.py` | Imports nothing from the agent; opens the stores read-only |
| Estimate / audit | `spine/estimate.py`, `spine/audit.py` | Labeled line context, named gaps, CSV; audit prices nothing |
| Intake | `spine/intake.py` | Required facts only; missing or invalid facts refused |
| Demo + UI | `app.py` | Headless demo, localhost stdlib server, computed counts |

## Honest limits

- Synthetic data only. No real inbox, customer, send, or live judge
  URL is wired up, and no video is in this repository. If this page is
  ever hosted, it is a public demo page with synthetic data only and no
  send path.
- Without a configured local model, messages are read by explicit
  keyword phrases in `spine/reader.py`, labeled as the fallback: a
  paraphrase can get the wrong label, though every label for a real
  message stops automation or routes to a human. With a model, the
  reading can still be wrong; the evidence quote, the keyword check and
  the safer-on-disagreement rule are the guards, not a guarantee.
- Deny-with-reason records the reason; the re-draft is always the short
  template. Approval timeout is applied on view/action, not by a
  background timer. The verifier is a separate read-only check in the
  same process.
- The estimate is line-only context, -40.4% against a single
  anonymized all-in anchor, with every omission named. It is not a
  customer total, a retail price, or a full estimate engine (no
  LF/EA geometry, waste, tax, or O&P).
- Draft template wording is pending the owner's final approval, and
  touch-4 offer terms are blank. Nothing here is sent.
- One in-memory demo state per server process, with a reset button;
  this is a proof spine, not a multi-user product.

The deterministic rule engine is the decision authority. Two optional
local-model jobs, both localhost-only Ollama and both labeled on screen:
reading (`SPINE_READER_MODEL`, optional `SPINE_READER_PORT`, default
11434) and draft rephrasing (`SPINE_OLLAMA_MODEL`, optional
`SPINE_OLLAMA_PORT`). A rephrase that drops the bracketed terms-blank
note is thrown away for the exact template. Without either, keyword
reading and exact templates are used. Determinism is claimed for policy
and states, not model prose.

## Run (standard library only; tested on Python 3.12.3)

```sh
python3 -m unittest discover -s tests -v   # tests, no model required
python3 app.py demo                        # headless end-to-end pass
python3 app.py serve                       # web UI, http://127.0.0.1:8788
```

The server binds 127.0.0.1 by default; `SPINE_HOST` is an explicit
opt-in for a host that must bind wider (synthetic data either way), and
requests time out after 10s. Execution writes local sandbox SQLite
stores (`SPINE_DATA_DIR`, default `.sandbox/`); there is no real send
path in the code at all.
Routes: `/` (UI), `/health`,
`/estimate.csv` (download); POST `/act`, `/judge`, `/intake`,
`/reset`, each redirecting back to the page so a refresh never
resubmits. Unknown routes 404; forms over 16 KB get 413.
