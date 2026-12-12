# Live local-model check — Dec 11, 2026

One saved run record, not a benchmark. It required a local model on the
owner's main PC, so this repository alone cannot reproduce it; tests in
the repo use a fake model and need no model at all.

- Date: December 11, 2026 (evening, America/Chicago)
- Code: fresh public clone at commit `7f83682`, Python 3.13.16
- Reader: local Ollama `qwen2.5:7b-instruct-q4_K_M`, localhost only
- Input (synthetic): "My brother-in-law is doing it over the holidays"
- Result: intent `chose_someone_else`, evidence = the whole message
  (literal substring, as the reader requires)
- Page label: "local model qwen2.5:7b-instruct-q4_K_M + keyword check"
  (not keyword fallback)
- Disagreement note: the keyword reader said `replied`; the safer
  reading won, and the page said so
- Decision by the rules: `ESCALATE_TO_HUMAN`
- Elapsed: 3.08s for that one call

Before recording any demo, re-run this check on the recording machine
and confirm the on-screen label says the model ran; do not present the
timing above as a fresh run.
