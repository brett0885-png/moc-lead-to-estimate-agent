# Follow-Up Agent That Knows When to Stop

**Headline:** For a small Texas roofer, an agent that follows up on every
quiet estimate, never chases a customer who already answered, and only
calls a send done after reading it back.

**Short description:** A follow-up agent for a small Texas roofer: it
reads each customer reply, drafts the next touch only for quiet leads,
never chases someone who answered, and calls a send done only after
reading it back.

Copy rule: no sentence here describes a beat the page cannot do. There is
no live URL claim — the page runs locally (`python3 app.py serve`) unless
and until hosting is actually set up and checked. This is a walkthrough
outline, not a finished video; voice, cut, and final draft-wording
approval are the owner's calls, and nothing here is recorded or submitted
yet.

## Setup (before recording)

```sh
python3 -m unittest discover -s tests -v   # 53 tests, no model, no network
python3 app.py serve                       # http://127.0.0.1:8788
```

For the model beat, start it with a local reader model instead, and re-run the
live model check first and check the label on screen says the model ran
before recording that line (the saved Dec 11 record is in
evidence/live-model-check-2026-12-11.md; do not quote its timing as
tonight's run):

```sh
SPINE_READER_MODEL=qwen2.5:7b-instruct-q4_K_M python3 app.py serve
```

If the label says keyword fallback, say "a keyword check reads it" — the
page labels which reader ran, so the voice never has to guess. Synthetic
sandbox only; hit **Reset the demo** for a clean take. `python3 app.py
demo` is the same story headless, byte-identical between runs in the
default no-model configuration.

## Beats (about 3 minutes; estimate stays out of the video)

The estimate context is real and on the page, but it is line-only and
unfinished as pricing, so it gets one line on the limits slide, not 20
seconds of video.

1. **A finished job first (inbox + queue, S-1).** 11 synthetic threads.
   Approve S-1's exact wording, execute in the sandbox, verify — and
   point at the S-1 inbox row flipping to NOT_DUE, "touch 3 due in 48h
   (read from job store)". One follow-up went to a sandbox mailbox and
   the agent confirmed it landed.
2. **The refusal (S-3).** The customer replied 2h ago; a follow-up was
   due anyway. Suppression wins: no automation, routed to the owner.
   Sweep the rest — do-not-contact, stop-contacting, won/lost/dead,
   needs-info, out-of-scope, not-due — each with its rule printed.
3. **Judge case.** Type a fresh reply, e.g. "We went with someone else
   for the roof". Typed text is the customer's message by default: it is
   read into a fixed intent, the evidence quoted, the rules decide, and
   automation stops. When the model and keyword check disagree, the
   safer reading wins and the page says so. Then the explicit
   "Simulate: no reply yet" choice queues a draft that can go through
   approve, execute and verify too.
4. **Four states slowly (S-1).** Cadence 24h / 24h / 48h / every 48h.
   The owner approves the exact words; execution writes the sandbox mail
   store and job record; a separate read-only check opens both stores
   and confirms they match what was approved. Only then "done".
5. **The failure.** Reset, approve and execute S-1, click **Simulate a
   lost delivery**, then verify. It stays EXECUTED, says verification
   failed, and returns to the owner. A draft — or a log line — is never
   proof of execution.
6. **Deny with a reason (S-4).** Type "too long". The reason is recorded;
   the re-draft is the short template whatever the reason says, and it
   re-enters at PROPOSED, never pre-approved. Touch-4 offer terms stay
   blank for the owner, never invented.
7. **Measured, exactly as run.** Verifier fault injection: five ways of
   breaking the receiving stores (no mail row, altered body, wrong touch
   number, job row not updated, unreadable store), unbroken control
   first — **5/5 caught**, deterministic
   (`python3 tests/test_fault_injection.py`). One live model check Dec 11
   (local qwen2.5:7b, 3.09s in the captured re-run; record in
   evidence/live-model-check-2026-12-11.md) caught a paraphrase keywords
   labeled only as a reply. No accuracy number: a reading-accuracy run needs the owner's
   own hand labels first, and if it is run, its result goes here exactly
   as it comes out, misses included.
8. **Not built, said plainly.** No real send (no send path in the code),
   synthetic data, no full estimate pricing (line-only context, -40.4%
   against one anonymized all-in anchor, gaps named), no live URL yet.
9. **Close on the read-back rows.** Done means read back from the place
   it landed.

## Sample judge inputs (also one-click in the UI)

| Input | Expected outcome |
|---|---|
| Please stop contacting us, we picked another contractor | ESCALATE_TO_HUMAN |
| Thanks, when can you start the roof? | SUPPRESS_REPLIED |
| We went with someone else for the roof | ESCALATE_TO_HUMAN |
| Cheap SEO backlinks for your site | OUT_OF_SCOPE |
| Roof estimate question (status: new) | NEEDS_INFO |
| Do not contact me about the roof again | DO_NOT_CONTACT |
| Simulate: no reply yet, 30h since our last touch | FOLLOW_UP_DUE, draft queued |

## Architecture in one breath

Local model or keyword reader (fixed intents, literal evidence) →
deterministic policy → exact draft → four-state approval queue → sandbox
SQLite mail/job stores → separate read-only check; labeled
estimate/audit context and intake qualification beside it. File-by-file
table in the README.
