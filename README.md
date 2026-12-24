# OptiCare D: independent benchmark validators and a negative result for certified local branching

Code, protocols, raw run logs and analysis scripts accompanying the manuscript
*Independent Validation of Workforce Scheduling Benchmarks and a Negative Result
for Certified Local Branching* (C. Tritham, Ch. Tritham, P. Soontornpipit).

## Contents

| Path | What it is |
|---|---|
| `src/opticare/` | Solver-free validators (aviation, nurse rostering) and the certification rule |
| `tests/` | Unit tests, including hand-constructed invalid schedules |
| `scripts/` | Experiment scripts (baselines, experiments 1–3, phase-split ablation X3, 600 s budget X1), re-analysis and figures |
| `results/ar11/` | Protocols written before each run (`*_protocol.json`), raw run logs (`*.jsonl`) and analysis outputs |

## Data

The benchmark instances are **not** redistributed. Download them from the
original sources (hashes and the aviation commit are checked):

```
python scripts/acquire_data.py
```

## Reproduce

```
python -m pip install -e ".[dev,solver]"
pip install -r requirements.lock      # exact environment used
python -m pytest
python scripts/reanalyze_nurse_ci.py  # bootstrap intervals for experiments 1-2
python scripts/analyze_x3.py          # phase-split / radius ablation
```

Runs used four CP-SAT workers on one Windows 11 workstation. Some runs shared
the machine with an unrelated computational job, so the workload was not
controlled; wall-clock overruns, runs without a schedule, and cases where the
solver's reported objective exceeded the validated penalty are kept in the logs
and reported in the paper.

## Status of results

v1.0.0 contains all completed experiments. The 600 s budget experiment (X1) was
still running at release time; only its protocol is included, and its logs will
be added in a later version.

## Licence

Code: MIT (`LICENSE`). Results and protocols: CC BY 4.0 (`LICENSE-DATA.md`).
