# Phone-call eval

Measures how the phone agent behaves on real-model calls, before a prompt or model change ships.

- **Cases:** `cases.json` (readable copy: `CASES.md`, regenerate after editing). Each case names a business
  catalog (and optional edits such as a sold-out item), the caller's fixed first line, a brief for the
  simulated caller, code **checks** and judge **rubric** statements.
- **How a call runs:** `run.py` drives the real `PhoneAgent` (same prompt, tools, order code and
  model settings as phone calls) against a fresh in-memory database with the business seeded. A
  simulated caller (`EVAL_CALLER_MODEL`, default Sonnet 5.5) plays the rest of the call from the brief.
- **Grading:** a call passes when every check passes (what was really saved and said: order items and
  quantities, requests and appointments, tool calls, required or forbidden text, script of the reply)
  and every rubric statement is judged true by `EVAL_JUDGE_MODEL` (default Sonnet 5.5, not the
  agent's own model). Metrics: `pass` (headline), `checks` and `judge` (fractions).
- **Output:** `.claude/hillclimb/phone-calls/<variant>/` with `results.jsonl` (one row per case and
  rep), `traces/` (full transcripts with tool calls) and `errors.jsonl` (timeouts and API or harness
  errors, never scored as model failures). Build the report with the claude-api skill's report builder.

```bash
set -a; . ./.env; set +a
.venv/bin/python evals/phone_calls/run.py --variant baseline --reps 2                 # full run
.venv/bin/python evals/phone_calls/run.py --cases da-telugu,fd-appointment --reps 1   # a few cases
.venv/bin/python evals/phone_calls/run.py --variant v1 --model claude-sonnet-5-5      # try another model
```

Runs are resumable (finished case/rep pairs are skipped). The runner refuses to run after it or
`cases.json` changes until a person re-approves it with `--approve-harness`.

Add a case whenever a real call goes wrong: the call's first line, a brief, and the check or
statement that would have caught it.
