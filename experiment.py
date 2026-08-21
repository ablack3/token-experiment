#!/usr/bin/env python3
"""Compare token usage and cost across Claude Haiku / Sonnet / Opus on many simple tasks.

The question: for easy work, is a smaller/cheaper model actually cheaper, or does
it burn enough extra tokens (and fail often enough) that a larger model wins?

Design
------
* 73 low-complexity tasks with deterministic graders (see tasks.py) — no LLM judge.
* Every model gets the *identical* system prompt, user prompt, and max_tokens.
* Each (task, model, config) is repeated `--reps` times to expose run-to-run variance.
* Every API response's `usage` block is recorded verbatim; cost is computed from a
  checked-in price table (pricing.json), never from a model's self-report.
* Raw responses are written to JSONL so any result in the report can be traced back
  to the exact text that produced it.

Usage
-----
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...       # or: ant auth login
    python experiment.py                       # ~440 calls, roughly $1-2
    quarto render report.qmd

    python experiment.py --configs default,low_effort,no_thinking --reps 5   # fuller sweep
    python experiment.py --limit 5 --reps 1 --yes                            # smoke test
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import anthropic

from tasks import TASKS, grade, self_test
from tasks_medium import TASKS_MEDIUM
from tasks_medium import self_test as self_test_medium

SUITES = {"easy": TASKS, "medium": TASKS_MEDIUM}

# --------------------------------------------------------------------------- #
# Models and request configurations
# --------------------------------------------------------------------------- #

# `tier` is used only for ordering in the report.
MODELS = {
    "haiku": dict(
        id="claude-haiku-4-5", label="Haiku 4.5", tier=1,
        supports_effort=False,        # `output_config.effort` errors on Haiku 4.5
        thinking_default="off",       # no thinking unless budget_tokens is set
        thinking_style="budget",      # pre-4.6 style: {"type":"enabled","budget_tokens":N}
    ),
    "sonnet": dict(
        id="claude-sonnet-5", label="Sonnet 5", tier=2,
        supports_effort=True,
        thinking_default="adaptive",
        thinking_style="adaptive",
    ),
    "opus": dict(
        id="claude-opus-5", label="Opus 5", tier=3,
        supports_effort=True,
        thinking_default="adaptive",  # thinking is ON by default on Opus 5
        thinking_style="adaptive",
    ),
}

# Shared across every request so the only thing varying is the model/config.
SYSTEM_PROMPT = (
    "You are answering short, simple questions.\n"
    "Reply with the final answer only. No preamble, no explanation, no restating "
    "the question, no markdown headings. If the answer is a number, give just the "
    "number. If the answer is asked for as JSON, output only the JSON.\n"
    "Do not include internal or system XML tags in your response."
)


def build_request_kwargs(model_key: str, config: str) -> "dict | None":
    """Extra request kwargs for a (model, config) pair.

    Returns None when the config cannot be expressed on that model (e.g. `effort`
    on Haiku 4.5), or when it would be byte-identical to `default` — those pairs
    are skipped rather than silently re-running the default condition under
    another name.
    """
    m = MODELS[model_key]
    if config == "default":
        return {}
    if config == "low_effort":
        if not m["supports_effort"]:
            return None
        return {"output_config": {"effort": "low"}}
    if config == "high_effort":
        if not m["supports_effort"]:
            return None
        return {"output_config": {"effort": "high"}}  # explicit; also the API default
    if config == "no_thinking":
        if m["thinking_default"] == "off":
            return None                    # already off by default -> same as `default`
        return {"thinking": {"type": "disabled"}}
    if config == "thinking_on":
        if m["thinking_style"] == "budget":
            return {"thinking": {"type": "enabled", "budget_tokens": 2048}}
        return None                        # adaptive models already think by default
    raise ValueError(f"unknown config: {config}")


ALL_CONFIGS = ["default", "low_effort", "high_effort", "no_thinking", "thinking_on"]

# Only used to print a pre-flight cost estimate; actuals come from the API.
# `easy` values are the measured means from the 2026-08-21 run; `medium` is a guess.
_EST_OUTPUT_TOKENS = {
    "easy": {"haiku": 8, "sonnet": 9, "opus": 10},
    "medium": {"haiku": 120, "sonnet": 400, "opus": 700},
}
_EST_INPUT_TOKENS = {"easy": 115, "medium": 200}

# --------------------------------------------------------------------------- #
# Pricing
# --------------------------------------------------------------------------- #


def load_pricing(path: str, table: str) -> dict:
    with open(path) as f:
        data = json.load(f)
    if table not in data:
        raise SystemExit(f"pricing table {table!r} not in {path}")
    return data[table]


def cost_usd(prices: dict, model_id: str, in_tok: int, out_tok: int) -> float:
    p = prices[model_id]
    return in_tok * p["input"] / 1e6 + out_tok * p["output"] / 1e6


# --------------------------------------------------------------------------- #
# One API call
# --------------------------------------------------------------------------- #

_print_lock = threading.Lock()


def call_once(client, task, model_key, config, rep, max_tokens):
    m = MODELS[model_key]
    extra = build_request_kwargs(model_key, config)
    row = dict(
        suite=task.get("suite", "easy"),
        task_id=task["id"], category=task["category"], difficulty=task["difficulty"],
        model=model_key, model_id=m["id"], model_label=m["label"], tier=m["tier"],
        config=config, rep=rep, max_tokens=max_tokens,
        request_extra=json.dumps(extra, sort_keys=True),
    )
    t0 = time.perf_counter()
    try:
        resp = client.messages.create(
            model=m["id"],
            max_tokens=max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": task["prompt"]}],
            **extra,
        )
    except anthropic.NotFoundError as e:
        return {**row, "error": f"not_found: {e}", "ok": False}
    except anthropic.RateLimitError as e:
        return {**row, "error": f"rate_limit: {e}", "ok": False}
    except anthropic.APIStatusError as e:
        return {**row, "error": f"status_{e.status_code}: {e}", "ok": False}
    except anthropic.APIConnectionError as e:
        return {**row, "error": f"connection: {e}", "ok": False}
    latency = time.perf_counter() - t0

    text = "".join(b.text for b in resp.content if b.type == "text")
    u = resp.usage
    return {
        **row,
        "ok": True,
        "error": "",
        "response_id": resp.id,
        "stop_reason": resp.stop_reason,
        "truncated": resp.stop_reason == "max_tokens",
        "input_tokens": u.input_tokens,
        "output_tokens": u.output_tokens,
        "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
        "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
        "n_content_blocks": len(resp.content),
        "has_thinking_block": any(b.type in ("thinking", "redacted_thinking")
                                  for b in resp.content),
        "latency_s": round(latency, 3),
        "response_text": text,
        "response_chars": len(text),
        "correct": bool(grade(task, text)),
    }


def mock_once(_client, task, model_key, config, rep, max_tokens):
    """Synthetic row with the same schema as call_once — pipeline validation only.

    Draws token counts from crude per-model distributions and flips correctness with a
    fixed seed derived from the job identity, so a mock run is deterministic.
    """
    import hashlib
    import random

    m = MODELS[model_key]
    seed = int(hashlib.sha256(
        f"{task['id']}|{model_key}|{config}|{rep}".encode()).hexdigest()[:12], 16)
    rnd = random.Random(seed)
    in_tok = 85 + rnd.randint(-8, 25)
    mu = {"haiku": 25, "sonnet": 140, "opus": 320}[model_key]
    if config in ("low_effort",):
        mu = int(mu * 0.45)
    if config == "no_thinking":
        mu = int(mu * 0.15) + 12
    if config == "thinking_on":
        mu = mu * 8
    out_tok = max(3, int(rnd.gauss(mu, mu * 0.55)))
    p_correct = {"haiku": 0.86, "sonnet": 0.94, "opus": 0.97}[model_key]
    if task["difficulty"] == "tricky":
        p_correct = {"haiku": 0.45, "sonnet": 0.8, "opus": 0.92}[model_key]
    return dict(
        suite=task.get("suite", "easy"),
        task_id=task["id"], category=task["category"], difficulty=task["difficulty"],
        model=model_key, model_id=m["id"], model_label=m["label"], tier=m["tier"],
        config=config, rep=rep, max_tokens=max_tokens,
        request_extra=json.dumps(build_request_kwargs(model_key, config), sort_keys=True),
        ok=True, error="", response_id=f"mock_{seed:x}", stop_reason="end_turn",
        truncated=False, input_tokens=in_tok, output_tokens=out_tok,
        cache_creation_input_tokens=0, cache_read_input_tokens=0,
        n_content_blocks=1, has_thinking_block=(mu > 40),
        latency_s=round(0.4 + out_tok / 120.0, 3),
        response_text="[MOCK — no API call was made]",
        response_chars=30, correct=rnd.random() < p_correct,
    )


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #

FIELDS = [
    "run_id", "mock", "suite", "task_id", "category", "difficulty", "model", "model_id", "model_label",
    "tier", "config", "rep", "max_tokens", "request_extra", "ok", "error", "response_id",
    "stop_reason", "truncated", "input_tokens", "output_tokens",
    "cache_creation_input_tokens", "cache_read_input_tokens", "n_content_blocks",
    "has_thinking_block", "latency_s", "response_chars", "correct",
    "price_in_per_mtok", "price_out_per_mtok", "cost_usd",
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", default="easy",
                    help="task suite: easy, medium, or both")
    ap.add_argument("--models", default="haiku,sonnet,opus",
                    help="comma-separated subset of: " + ",".join(MODELS))
    ap.add_argument("--configs", default="default",
                    help="comma-separated subset of: " + ",".join(ALL_CONFIGS))
    ap.add_argument("--reps", type=int, default=3, help="repetitions per (task, model, config)")
    ap.add_argument("--limit", type=int, default=0, help="use only the first N tasks (smoke test)")
    ap.add_argument("--categories", default="", help="comma-separated category filter")
    ap.add_argument("--workers", type=int, default=8, help="concurrent requests")
    ap.add_argument("--max-tokens", type=int, default=8000,
                    help="identical for every model; large enough that thinking is not truncated")
    ap.add_argument("--pricing-file", default="pricing.json")
    ap.add_argument("--pricing", default="list", choices=["list", "current"],
                    help="'list' = standard rates (stable, reproducible); "
                         "'current' = includes time-limited promotional rates")
    ap.add_argument("--outdir", default="results")
    ap.add_argument("--yes", action="store_true", help="skip the cost-estimate confirmation")
    ap.add_argument("--estimate-only", action="store_true", help="print the plan and exit")
    ap.add_argument("--mock", action="store_true",
                    help="generate synthetic rows WITHOUT calling the API, to validate the "
                         "pipeline end-to-end. Output is labelled mock=true everywhere and "
                         "the report prints a warning banner. Never a substitute for a real run.")
    args = ap.parse_args()

    suites = ["easy", "medium"] if args.suite == "both" else [args.suite]
    for sname in suites:
        if sname not in SUITES:
            raise SystemExit(f"unknown suite {sname!r}; choose easy, medium, or both")
    if "easy" in suites:
        self_test()
    if "medium" in suites:
        self_test_medium()

    model_keys = [m.strip() for m in args.models.split(",") if m.strip()]
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    for k in model_keys:
        if k not in MODELS:
            raise SystemExit(f"unknown model {k!r}")
    for c in configs:
        if c not in ALL_CONFIGS:
            raise SystemExit(f"unknown config {c!r}")

    tasks = [t for sname in suites for t in SUITES[sname]]
    if args.categories:
        keep = {c.strip() for c in args.categories.split(",")}
        tasks = [t for t in tasks if t["category"] in keep]
    if args.limit:
        tasks = tasks[:args.limit]

    prices = load_pricing(args.pricing_file, args.pricing)

    # Build the full job list, dropping (model, config) pairs that are no-ops.
    jobs, skipped = [], []
    for cfg in configs:
        for mk in model_keys:
            if build_request_kwargs(mk, cfg) is None:
                skipped.append((mk, cfg))
                continue
            for t in tasks:
                for rep in range(1, args.reps + 1):
                    jobs.append((t, mk, cfg, rep))

    est = sum(
        cost_usd(prices, MODELS[mk]["id"],
                 _EST_INPUT_TOKENS[t.get("suite", "easy")],
                 _EST_OUTPUT_TOKENS[t.get("suite", "easy")][mk])
        for (t, mk, _c, _r) in jobs
    )
    print(f"suites={suites}  tasks={len(tasks)}  models={model_keys}  "
          f"configs={configs}  reps={args.reps}")
    print(f"planned API calls: {len(jobs)}")
    if skipped:
        print("skipped (config is a no-op for that model): " +
              ", ".join(f"{m}/{c}" for m, c in skipped))
    print(f"rough cost estimate: ${est:,.2f} at '{args.pricing}' pricing "
          f"(order-of-magnitude only; actuals are measured)")
    if args.estimate_only:
        return 0
    if not args.yes:
        if input("proceed? [y/N] ").strip().lower() not in ("y", "yes"):
            print("aborted")
            return 1

    if args.mock:
        client = None
        print("\n*** MOCK MODE: no API calls. Numbers below are synthetic. ***\n")
    else:
        # Standard resolution is ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / `ant auth login`.
        # CLAUDE_API_KEY is accepted as a convenience fallback.
        if not os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("CLAUDE_API_KEY"):
            os.environ["ANTHROPIC_API_KEY"] = os.environ["CLAUDE_API_KEY"]
            print("using CLAUDE_API_KEY (ANTHROPIC_API_KEY was unset)")
        try:
            client = anthropic.Anthropic(max_retries=4, timeout=120.0)
        except anthropic.AnthropicError as e:
            raise SystemExit(f"could not build client: {e}\n"
                             "Set ANTHROPIC_API_KEY or run `ant auth login`.")

        # Preflight: one cheap call, so a bad key / empty credit balance / wrong model
        # id fails in one request instead of after a thousand.
        try:
            client.messages.create(
                model=MODELS[model_keys[0]]["id"], max_tokens=16,
                messages=[{"role": "user", "content": "ping"}],
            )
            print("preflight ok")
        except anthropic.APIStatusError as e:
            raise SystemExit(
                f"preflight call failed ({e.status_code}); not starting the sweep.\n"
                f"  {str(e)[:400]}"
            )
        except anthropic.APIConnectionError as e:
            raise SystemExit(f"preflight call could not reach the API: {e}")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.mock:
        run_id = "MOCK" + run_id
    os.makedirs(args.outdir, exist_ok=True)
    raw_path = os.path.join(args.outdir, f"raw_{run_id}.jsonl")
    csv_path = os.path.join(args.outdir, "results.csv")
    meta_path = os.path.join(args.outdir, f"meta_{run_id}.json")

    rows, done = [], 0
    t_start = time.time()
    with open(raw_path, "w") as raw_f, ThreadPoolExecutor(max_workers=args.workers) as pool:
        fn = mock_once if args.mock else call_once
        futures = {
            pool.submit(fn, client, t, mk, cfg, rep, args.max_tokens): (t, mk, cfg, rep)
            for (t, mk, cfg, rep) in jobs
        }
        for fut in as_completed(futures):
            r = fut.result()
            r["run_id"] = run_id
            r["mock"] = bool(args.mock)
            if r["ok"]:
                r["price_in_per_mtok"] = prices[r["model_id"]]["input"]
                r["price_out_per_mtok"] = prices[r["model_id"]]["output"]
                r["cost_usd"] = cost_usd(prices, r["model_id"],
                                         r["input_tokens"], r["output_tokens"])
            raw_f.write(json.dumps(r) + "\n")
            raw_f.flush()
            rows.append(r)
            done += 1
            with _print_lock:
                if done % 20 == 0 or done == len(jobs):
                    spent = sum(x.get("cost_usd", 0.0) for x in rows)
                    print(f"  {done}/{len(jobs)} calls  ${spent:,.4f} spent  "
                          f"{time.time() - t_start:,.0f}s elapsed", flush=True)

    # results.csv is rebuilt as the union of every raw_*.jsonl in the output directory, so
    # separate runs (e.g. the easy suite and the medium suite) accumulate into one table
    # instead of overwriting each other. Delete results/ for a clean slate.
    import glob
    all_rows, seen = [], set()
    for path in sorted(glob.glob(os.path.join(args.outdir, "raw_*.jsonl"))):
        for line in open(path):
            rec = json.loads(line)
            rec.setdefault("suite", "easy")   # rows written before the suite column existed
            key = (rec.get("run_id"), rec.get("suite"), rec.get("task_id"),
                   rec.get("model"), rec.get("config"), rec.get("rep"))
            if key in seen:
                continue
            seen.add(key)
            all_rows.append(rec)
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in all_rows:
            w.writerow(r)
    print(f"results.csv rebuilt from {len(glob.glob(os.path.join(args.outdir, 'raw_*.jsonl')))} "
          f"raw file(s): {len(all_rows)} rows")

    n_err = sum(1 for r in rows if not r["ok"])
    n_trunc = sum(1 for r in rows if r.get("truncated"))
    total_cost = sum(r.get("cost_usd", 0.0) for r in rows)
    meta = dict(
        run_id=run_id, started_utc=run_id, n_calls=len(rows), n_errors=n_err,
        n_truncated=n_trunc, total_cost_usd=round(total_cost, 6),
        wall_clock_s=round(time.time() - t_start, 1),
        mock=bool(args.mock),
        models={k: MODELS[k] for k in model_keys}, configs=configs, reps=args.reps,
        suites=suites, n_tasks=len(tasks), max_tokens=args.max_tokens, workers=args.workers,
        pricing_table=args.pricing, prices=prices, system_prompt=SYSTEM_PROMPT,
        anthropic_sdk_version=getattr(anthropic, "__version__", "unknown"),
        python_version=sys.version.split()[0], platform=platform.platform(),
        skipped_model_config_pairs=[{"model": m, "config": c} for m, c in skipped],
    )
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)
    with open(os.path.join(args.outdir, "meta_latest.json"), "w") as f:
        json.dump(meta, f, indent=2)

    print(f"\ncalls={len(rows)}  errors={n_err}  truncated={n_trunc}  "
          f"total_cost=${total_cost:,.4f}")
    print(f"raw : {raw_path}\ncsv : {csv_path}\nmeta: {meta_path}")
    if n_err:
        print("\nfirst errors:")
        for r in [x for x in rows if not x["ok"]][:5]:
            print(f"  {r['model']}/{r['config']}/{r['task_id']}: {r['error'][:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
