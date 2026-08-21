# Is a cheaper model actually cheaper?

A reproducible experiment comparing **token usage and dollar cost** for
**Claude Haiku 4.5**, **Claude Sonnet 5**, and **Claude Opus 5** across **124 machine-graded
tasks** at two difficulty levels.

The folk claim under test: *cheaper models burn more tokens to accomplish the same work, so
the expensive model can end up cheaper.* This measures it directly, and measures the thing
that actually decides the answer — **cost per correct answer**, not cost per call.

## Result

**The claim is false at both difficulty levels.** Haiku 4.5 used *fewer* output tokens than
Opus 5, not more (7.6 vs 9.8 on easy tasks; 13.9 vs 50.8 on medium), because thinking tokens
scale up with model tier. Per correct answer, Haiku was 6.2x cheaper on easy tasks and 6.9x
cheaper on medium ones — harder tasks widened the gap rather than closing it.

| suite | model | accuracy | output tok | thinking | $/1k calls | $/correct | vs Haiku |
|---|---|---|---|---|---|---|---|
| easy | Haiku 4.5 | 96.8% | 7.6 | 0% | $0.140 | $0.00014 | 1.0x |
| easy | Sonnet 5 | 98.6% | 9.0 | 5.5% | $0.520 | $0.00053 | 3.6x |
| easy | Opus 5 | 98.6% | 9.8 | 17.4% | $0.887 | $0.00090 | 6.2x |
| medium | Haiku 4.5 | 64.1% | 13.9 | 0% | $0.200 | $0.00031 | 1.0x |
| medium | Sonnet 5 | 98.0% | 57.4 | 59.5% | $1.343 | $0.00137 | 4.4x |
| medium | Opus 5 | 96.7% | 50.8 | 75.2% | $2.075 | $0.00215 | 6.9x |

Three secondary findings:

* **Tokenizers differ.** Byte-identical prompts count as 102.1 tokens on Haiku 4.5 and 128.6
  on Sonnet 5 / Opus 5 — a factor of 1.26. On short prompts that is a large share of the cost
  gap, and it is invisible from published per-token prices.
* **Sonnet 5 at low effort matches Opus 5's default accuracy for half the cost** (96.1% at
  $1.034/1k vs 96.7% at $2.075/1k). Sonnet's default was the most accurate configuration
  measured anywhere (98.0%), above Opus.
* **Haiku's failures are concentrated, not diffuse** — 12.5% on multi-step word problems and
  33.3% on table aggregation, but 100% on extraction and combinatorics. That makes it a
  routing decision, not a spend decision.

Full write-up: [`ANALYSIS.html`](ANALYSIS.html). Data report with bootstrap intervals and
per-task detail: [`report.qmd`](report.qmd) → `report.html`.

## What it does

* Two suites: **73 easy tasks** across 12 categories (arithmetic, string ops, classification,
  extraction, JSON formatting, one-line code, factual recall, unit conversion, simple logic,
  list wrangling, short text, easy-but-tricky) and **51 medium tasks** across 9 (multi-step
  word problems, code tracing, SQL reasoning, regex authoring, date arithmetic, combinatorics,
  multi-constraint extraction, table aggregation, constrained logic).
* Every task has a **deterministic grader** (numeric / exact / regex / JSON equality, and for
  regex-authoring tasks, *executing* the pattern the model wrote against must-match and
  must-not-match strings). No LLM judge — `python tasks.py` and `python tasks_medium.py`
  self-test every grader against a known-good and a known-bad answer before any API call.
* The medium suite's **answer key is computed at import time**, not typed: code-tracing answers
  come from running the snippet, date answers from `datetime`, counting answers from
  `math.comb`. This caught two bad hand-written fixtures during development.
* Identical system prompt, user prompt, and `max_tokens` for every model. The only thing
  that varies is the model (and, in the optional extra conditions, the effort/thinking flags).
* Token counts are read from each response's `usage` block; cost is computed from the
  checked-in price table in `pricing.json`.
* Every call — including the full response text — is written to `results/raw_<runid>.jsonl`
  so any number in the report can be traced to the text that produced it.

## Reproduce it

```bash
export ANTHROPIC_API_KEY=sk-ant-...      # or: ant auth login
                                         # CLAUDE_API_KEY is accepted as a fallback
./run.sh
open report.html
```

Or step by step:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tasks.py                 # grader self-test, no API calls
python tasks_medium.py          # same for the medium suite
python experiment.py --suite both --configs default,low_effort,no_thinking --reps 3
quarto render report.qmd
```

Requires Python 3.9+ and [Quarto](https://quarto.org/docs/get-started/).

### Cost

The full two-suite sweep reported here was 2,604 calls for **$2.22** (0 errors, 0 truncations,
446 s wall clock at 8 workers). The default single-suite run is 657 calls, roughly $0.20.
`experiment.py` prints a cost estimate and asks for confirmation before spending anything.
Check the plan without calling the API:

```bash
python experiment.py --estimate-only
```

Smoke-test the whole pipeline for a few cents:

```bash
python experiment.py --limit 5 --reps 1 --yes && quarto render report.qmd
```

## Options

```
--suite easy|medium|both          which task suite(s) to run
--models haiku,sonnet,opus        which models to run
--configs default                 comma-separated: default, low_effort, high_effort,
                                  no_thinking, thinking_on
--reps 3                          repetitions per (task, model, config)
--limit N                         first N tasks only
--categories arithmetic,code      category filter
--workers 8                       concurrent requests
--max-tokens 8000                 identical for every model
--pricing list|current            'list' = standard rates (default, stable over time);
                                  'current' = includes promotional rates
--estimate-only                   print the plan and exit
--yes                             skip the confirmation prompt
```

The interesting follow-up run, which separates "the model is expensive" from "the model
chose to think":

```bash
python experiment.py --configs default,low_effort,no_thinking --reps 5
```

`(model, config)` pairs where the flag is a no-op are skipped rather than silently re-run
under a different name — Haiku 4.5 has no `effort` parameter and does not think by default,
so it only appears under `default` (its thinking can be turned *on* with `--configs thinking_on`).

## Files

| file | what it is |
|---|---|
| `tasks.py` | the 73 easy tasks, all graders, and the grader self-test |
| `tasks_medium.py` | the 51 medium tasks, with a computed answer key |
| `ANALYSIS.html` | narrative write-up: method, findings, limits |
| `experiment.py` | the runner: builds the job list, calls the API, records usage and cost |
| `pricing.json` | USD per million tokens, list and promotional tables |
| `report.qmd` | Quarto report — renders to `report.html` |
| `run.sh` | venv + install + run + render |
| `results/results.csv` | one row per API call (the report reads this) |
| `results/raw_*.jsonl` | same rows plus the full response text |
| `results/meta_*.json` | run provenance: prices, prompt, SDK version, platform, totals |

## Known limits

* Single-turn calls with short prompts. Real workloads carry system prompts, tools, and
  history, which shifts cost toward the input side. Do not extrapolate to agentic loops — a
  weak model retrying and thrashing in a multi-turn loop is the strongest surviving case for
  the original claim, and nothing here measures it.
* The shared system prompt instructs terse, answer-only replies. That keeps the comparison
  clean but suppresses exactly the verbosity the folk claim is partly about.
* Cost per correct answer prices a wrong answer as a wasted call. It does not price a retry
  policy, a fallback to a larger model, or human cleanup — all of which make failures more
  expensive than this metric shows.
* Graders are strict and shallow; a substantively correct answer can be graded wrong. Raw
  responses are kept so you can check.
* No prompt caching (prompts are below the ~1024-token minimum cacheable prefix).
* Prices change. Sonnet 5 carries a promotional rate expiring 2026-08-31.

## Results in this repo

`results/` holds the actual run behind the numbers above: `results.csv` (one row per call) and
`raw_*.jsonl` (the same rows plus every full response). Re-running `experiment.py` rebuilds
`results.csv` as the union of every `raw_*.jsonl` present, so suites accumulate rather than
overwrite. Delete `results/` for a clean slate.
