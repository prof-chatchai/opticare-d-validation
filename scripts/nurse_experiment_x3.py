"""Experiment X3: phase-split and radius ablation of the certified arm (Bp of experiment 3). Exploratory.
Owner-approved 2026-12-23. Protocol fixed before any run and written to hcx3/nurse_x3_protocol.json.
Clock: end-to-end 30 s including model build, 4 workers, instances 1-18, seeds 1-3.
Arms: A (plain, rerun in the same block as reference) and Bp variants (p1, p2, rho):
  p1 = share of T for the plain first phase, p2 = share for the restricted phase, rho = radius fraction;
  the rest of T is the unrestricted fallback. (1/3, 1/3, 0.2) reproduces Bp.
Primary: per-instance median validated penalty of each variant vs A, two-sided Wilcoxon, descriptive
(no confirmatory claim). Missing schedules counted as failures. Resumable.
Usage: python scripts/nurse_experiment_x3.py"""
import json, time, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
import nurse_experiment_v3 as V3
from ortools.sat.python import cp_model

T = 30.0
VARIANTS = {
    "Bp_s33_33_r20": (1 / 3, 1 / 3, 0.2),   # = experiment 3 Bp
    "Bp_s17_17_r20": (1 / 6, 1 / 6, 0.2),
    "Bp_s50_25_r20": (1 / 2, 1 / 4, 0.2),
    "Bp_s17_50_r20": (1 / 6, 1 / 2, 0.2),
    "Bp_s33_33_r10": (1 / 3, 1 / 3, 0.1),
    "Bp_s33_33_r40": (1 / 3, 1 / 3, 0.4),
}
PROTOCOL = {"experiment": "X3 ablation", "budget_s": T, "clock": "end-to-end incl. model build", "workers": L.WORKERS,
            "instances": list(range(1, 19)), "seeds": [1, 2, 3], "arms": ["A"] + list(VARIANTS),
            "variants": {k: {"p1": v[0], "p2": v[1], "rho": v[2]} for k, v in VARIANTS.items()},
            "status": "exploratory", "test": "two-sided Wilcoxon on per-instance median penalty vs A; descriptive; failures reported as counts",
            "note": "runs sequentially after v4/v5; other machine workload not controlled"}


def arm_variant(inst, seed, t0, p1, p2, rho):
    m, x, E, Sh, H = V3.base_model(inst)
    sv, st, ok = V3.solve(m, t0 + p1 * T, seed)
    if not ok:  # repair as in Bp: plain search with the remaining budget
        sv, st, ok = V3.solve(m, t0 + T, seed)
        return (V3.ros_from({k: sv.Value(v) for k, v in x.items()}, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); cur = {k: sv.Value(v) for k, v in x.items()}
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return V3.ros_from(cur, E, Sh, H), best, True, lb
    r = round(rho * sum(cur.values())); mm = m.clone(); xx = {k: mm.get_bool_var_from_proto_index(v.index) for k, v in x.items()}
    mm.Add(sum((1 - xx[k]) if cur[k] else xx[k] for k in xx) <= r)
    s2, st2, ok2 = V3.solve(mm, min(t0 + (p1 + p2) * T, t0 + T), seed, hint={xx[k]: cur[k] for k in xx})
    if ok2 and s2.ObjectiveValue() <= best:
        best = s2.ObjectiveValue(); cur = {k: s2.Value(v) for k, v in xx.items()}
        if best <= lb + 1e-6: return V3.ros_from(cur, E, Sh, H), best, True, lb
    m3 = m.clone(); x3 = {k: m3.get_bool_var_from_proto_index(v.index) for k, v in x.items()}
    s3, st3, ok3 = V3.solve(m3, t0 + T, seed, hint={x3[k]: cur[k] for k in x3})
    if ok3 and s3.ObjectiveValue() <= best: best = s3.ObjectiveValue(); cur = {k: s3.Value(v) for k, v in x3.items()}
    return V3.ros_from(cur, E, Sh, H), best, False, lb


if __name__ == "__main__":
    V3.T = T
    out = L.root / "results/ar11/hcx3/nurse_x3.jsonl"; out.parent.mkdir(parents=True, exist_ok=True)
    pf = out.parent / "nurse_x3_protocol.json"
    if not pf.exists(): pf.write_text(json.dumps(PROTOCOL, indent=1), encoding="utf-8")
    done = set()
    if out.exists():
        for l in out.open(encoding="utf-8"): r = json.loads(l); done.add((r["id"], r["seed"], r["arm"]))
    with out.open("a", encoding="utf-8") as f:
        for i in PROTOCOL["instances"]:
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            for seed in PROTOCOL["seeds"]:
                for arm in PROTOCOL["arms"]:
                    if (i, seed, arm) in done: continue
                    t0 = time.time()
                    try:
                        ros, ob, cert, lb = V3.arm_plain(inst, seed, t0) if arm == "A" else arm_variant(inst, seed, t0, *VARIANTS[arm])
                    except Exception as e: ros, ob, cert, lb = None, None, False, repr(e)[:120]
                    rec = {"id": i, "seed": seed, "arm": arm, "budget_s": T, "wall_s": round(time.time() - t0, 1), "best_known": L.best.get(i)}
                    if ros is not None:
                        v, o = L.validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                    else: rec["error"] = lb
                    f.write(json.dumps(rec) + "\n"); f.flush()
