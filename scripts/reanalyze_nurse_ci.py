"""Recompute headline nurse-rostering statistics from raw run logs and add
instance-level bootstrap confidence intervals (post hoc, descriptive).

Usage: python scripts/reanalyze_nurse_ci.py [--boot 10000] [--seed 0]
Reads results/ar11/hc/{nurse_certified_lb,nurse_v2,nurse_v3}.jsonl,
writes results/ar11/hc/reanalysis_ci.json and prints a summary.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
HC = ROOT / "results" / "ar11" / "hc"
FILES = {"exp1": "nurse_certified_lb.jsonl", "exp2": "nurse_v2.jsonl", "exp3": "nurse_v3.jsonl"}


def load(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def group_key(r: dict) -> tuple:
    # arm identity plus any design factor that distinguishes rows in exp2
    return (r.get("arm"), r.get("budget_s", r.get("budget")), r.get("radius", r.get("rho")))


def per_instance_medians(rows: list[dict]) -> dict:
    acc: dict = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r.get("objective") is None:
            continue
        acc[group_key(r)][r["id"]].append(r["objective"])
    return {k: {i: st.median(v) for i, v in d.items()} for k, d in acc.items()}


def compare(ref: dict, arm: dict, boot: int, rng: np.random.Generator) -> dict:
    ids = sorted(set(ref) & set(arm))
    rel = np.array([(arm[i] - ref[i]) / ref[i] if ref[i] else 0.0 for i in ids])
    diff = np.array([arm[i] - ref[i] for i in ids])
    out = {"n_instances": len(ids), "better": int((diff < 0).sum()), "worse": int((diff > 0).sum()),
           "tied": int((diff == 0).sum()), "median_rel_diff_pct": round(float(np.median(rel)) * 100, 2)}
    # SciPy default zero_method='wilcox' (zeros dropped, normal approximation when ties/zeros exist)
    out["wilcoxon_p_relative"] = round(float(wilcoxon(rel).pvalue), 4)
    out["wilcoxon_p_absolute"] = round(float(wilcoxon(diff).pvalue), 4)
    bs = np.median(rng.choice(rel, size=(boot, len(rel)), replace=True), axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    out["boot95_median_rel_diff_pct"] = [round(float(lo) * 100, 2), round(float(hi) * 100, 2)]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    report = {"boot": a.boot, "seed": a.seed, "note": "post hoc, instance-level percentile bootstrap; not part of the declared protocols"}
    for exp, fn in FILES.items():
        path = HC / fn
        if not path.exists():
            report[exp] = {"error": f"missing {fn}"}
            continue
        meds = per_instance_medians(load(path))
        keys = sorted(meds, key=str)
        refs = [k for k in keys if str(k[0]).startswith("A") and "lin" not in str(k[0]).lower()]
        res = {"groups": [list(map(str, k)) for k in keys]}
        for ref in refs:
            for k in keys:
                if k == ref or (k[1] != ref[1] and k[1] is not None and ref[1] is not None):
                    continue
                res[f"{k} vs {ref}"] = compare(meds[ref], meds[k], a.boot, rng)
        report[exp] = res
    out = HC / "reanalysis_ci.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
