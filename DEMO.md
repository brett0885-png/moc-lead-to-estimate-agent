# Demo script outline — MOC Lead-to-Estimate Agent

A walkthrough outline, not a finished video. Voice, cut, and final
draft-wording approval are the owner's calls; nothing here is recorded
or submitted yet. Every claim below is something the code prints or
the tests pin — no accuracy, precision, or time-saved number appears,
because none is claimed (see README, "Verified counts").

## Setup (before recording)

```sh
python3 -m unittest discover -s tests -v   # 29 tests, no model, no network
python3 app.py serve                       # http://127.0.0.1:8788
```

Synthetic sandbox only. Hit **Reset the demo** for a clean take —
it makes a fresh sandbox, so takes never collide with old rows.
`python3 app.py demo` is the same story headless, byte-identical
between runs in the default no-model configuration, if a terminal
shot is wanted.

## Beats

1. **The honest failure first (inbox, S-3).** A follow-up was due,
   but the customer replied 2h ago. Suppression wins: no automation,
   routed to a human. Say it plainly: most follow-up tools would have
   sent anyway; this one is built to stop. Then sweep the rest —
   do-not-contact, stop-contacting escalation, won/lost/dead,
   needs-info, out-of-scope, not-due — each with the rule printed
   next to it. Rules decide; a model never does.
2. **Four states (queue, S-1).** The exact draft sits at PROPOSED.
   Approve the exact wording → execute in the sandbox → verify.
   Point at the read-back rows: "done" only appears after a separate
   step, which imports nothing from the agent, reads the receiving
   SQLite stores back read-only. A draft is never proof of execution.
3. **Deny with a reason (S-4).** Type "too long", deny with reason.
   The reason returns to the proposer, the corrected draft re-enters
   at PROPOSED — never pre-approved. Note the touch-4 offer line:
   terms blank for the owner, never invented. (Blank reason? The gate
   refuses rather than inventing one.)
4. **Judge case.** One click per sample, then type something of your
   own, e.g. "Stop texting me, we hired another roofer". Same rules,
   same sandbox, escaped output. State the honest limit out loud:
   explicit keyword rules, readable in `spine/policy.py`, not a
   language model — a paraphrase outside the phrase list can miss.
5. **Estimate context (S-1).** Three traced lines, $12,680.64
   line-only, and the flag: -40.4% against the single anonymized
   all-in anchor, outside tolerance, because LF/EA lines, waste, tax
   and O&P are not on file. Every omission is named on screen.
   Download the CSV. It is context for a licensed estimating seat —
   not a customer total, no PDF dressing it up, no .ESX claim.
6. **Intake refusal.** Squares = `banana` → NEEDS_INFO naming what
   was expected. Then the qualifying example printed on the page.
   Names and addresses are not accepted at all.
7. **Close on counts, not claims.** The computed counts at the top
   of the page: 11 synthetic threads, 2 due, 0 drafts for threads
   not due, 0 real sends — there is no send path in the code. Say why
   there is no accuracy number: the frozen labels came from a
   superseded cadence, so a score would be divergence dressed as
   accuracy. That restraint is the product.

## Sample judge inputs (also one-click in the UI)

| Input | Expected outcome |
|---|---|
| Please stop contacting us, we picked another contractor | ESCALATE_TO_HUMAN |
| Thanks, when can you start the roof? (+ customer replied) | SUPPRESS_REPLIED |
| Cheap SEO backlinks for your site | OUT_OF_SCOPE |
| Roof estimate question (status: new) | NEEDS_INFO |
| Do not contact me about the roof again | DO_NOT_CONTACT |

## Architecture in one breath

Deterministic policy → exact draft (optional local model, prose only)
→ four-state approval queue → sandbox SQLite mail/job stores →
independent read-only verifier; labeled estimate/audit context and
intake qualification beside it. File-by-file table in the README.

## Not built, said plainly

Live judge URL, video/slides, PDF export, full estimate engine
(LF/EA geometry, waste, tax, O&P), real inbox or any real send.
Draft template wording is pending the owner's final approval.
