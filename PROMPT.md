# Original prompt

The verbatim request that produced this repository.

> it seems like using a smaller cheaper model for easier quick tasks would be cheaper but I
> heard that the cheaper models acutally use more tokens to accomplish the same work. so I
> want to compare token usage and overall cost for hiku, sonnet, and opus for a variety of
> tasks of low complexity (easy things to do) and see if there is a trend where opus is
> actually cheaper. write this as a reproducible python program that anyone can run to
> reproduce the results of the experiment. use a large set of simple tasks to make sure we
> are not getting a fluke. summarize results in an html file generated from quarto.

## How the request maps onto the repo

| ask | where it lives |
|---|---|
| compare token usage and cost for Haiku, Sonnet, Opus | `experiment.py` — `MODELS`, one row per API call with the raw `usage` block |
| variety of low-complexity tasks | `tasks.py` — 73 tasks across 11 categories |
| large set, not a fluke | 73 tasks x 3 reps x 3 configs, with cluster-bootstrap CIs in the report |
| is Opus actually cheaper | the `$/correct answer` metric and the break-even table in `report.qmd` |
| reproducible program anyone can run | `run.sh`, `requirements.txt`, `pricing.json`, `README.md` |
| HTML summary from Quarto | `report.qmd` -> `report.html` |
