"""X3 ablation analysis, following results/ar11/hcx3/nurse_x3_protocol.json.

Per arm vs A: per-instance median validated penalty over seeds, W/L/T counts,
median relative difference, two-sided Wilcoxon (descriptive), bootstrap 95% CI
of the median relative difference, violations, certification, budget overruns.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1] / "results" / "ar11" / "hcx3"
proto = json.loads((ROOT / "nurse_x3_protocol.json").read_text(encoding="utf8"))
rows = [json.loads(l) for l in (ROOT / "nurse_x3.jsonl").read_text(encoding="utf8").splitlines() if l.strip()]

budget = proto["budget_s"]
rng = np.random.default_rng(20261224)


def per_instance(arm):
    out = {}
    for i in proto["instances"]:
        vals = [r["objective"] for r in rows if r["arm"] == arm and r["id"] == i and r.get("objective") is not None]
        if len(vals) == len(proto["seeds"]):
            out[i] = float(np.median(vals))
    return out


base = per_instance("A")
res = {"n_rows": len(rows), "expected_rows": len(proto["arms"]) * len(proto["instances"]) * len(proto["seeds"]), "arms": {}}
for arm in proto["arms"]:
    ar = [r for r in rows if r["arm"] == arm]
    entry = {
        "runs": len(ar),
        "violations_runs": sum(r.get("violations", 0) > 0 for r in ar),
        "missing_objective": sum(r.get("objective") is None for r in ar),
        "certified_runs": sum(bool(r.get("certified")) for r in ar),
        "over_budget_runs": sum(r.get("wall_s", 0) > budget * 1.05 for r in ar),
        "max_wall_s": max((r.get("wall_s", 0) for r in ar), default=None),
        "claimed_gt_true": sum(r.get("claimed") is not None and r.get("objective") is not None and r["claimed"] > r["objective"] + 1e-6 for r in ar),
    }
    if arm != "A":
        pi = per_instance(arm)
        common = sorted(set(pi) & set(base))
        b = np.array([pi[i] for i in common]); a = np.array([base[i] for i in common])
        rel = np.where(a > 0, (b - a) / np.where(a > 0, a, 1) * 100, 0.0)
        d = b - a
        entry.update({
            "n_instances": len(common),
            "worse": int((d > 0).sum()), "better": int((d < 0).sum()), "ties": int((d == 0).sum()),
            "median_rel_diff_pct": float(np.median(rel)) if len(rel) else None,
        })
        if len(rel) >= 5:
            boots = np.median(rng.choice(rel, (10000, len(rel)), replace=True), axis=1)
            entry["boot95_median_rel_pct"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
            entry["wilcoxon_p_two_sided"] = float(wilcoxon(rel, zero_method="wilcox").pvalue) if np.any(rel != 0) else 1.0
    res["arms"][arm] = entry

out = ROOT / "analysis_x3.json"
if "--dry" not in sys.argv:
    out.write_text(json.dumps(res, indent=1), encoding="utf8")
print(json.dumps(res, indent=1))
