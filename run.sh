#!/usr/bin/env bash
# One-command reproduction: set up a venv, run the experiment, render the report.
#
#   export ANTHROPIC_API_KEY=sk-ant-...   (or: ant auth login)
#   ./run.sh                              # default sweep, ~440 calls
#   ./run.sh --configs default,low_effort,no_thinking --reps 5   # fuller sweep
#
# Any arguments are passed straight through to experiment.py.
set -euo pipefail
cd "$(dirname "$0")"

PY=${PYTHON:-python3}
if [ ! -d .venv ]; then
  echo "==> creating .venv"
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
echo "==> installing dependencies"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "==> checking graders"
python tasks.py

echo "==> running experiment"
python experiment.py "$@"

echo "==> rendering report"
if ! command -v quarto >/dev/null 2>&1; then
  echo "quarto not found on PATH. Install from https://quarto.org/docs/get-started/ then run:"
  echo "  quarto render report.qmd"
  exit 1
fi
quarto render report.qmd
echo "==> done: report.html"
