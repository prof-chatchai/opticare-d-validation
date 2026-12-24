"""Experiment X1-600: plain CP-SAT (A) vs certified arm (Bp of experiment 3) at 600 s END-TO-END. Exploratory.
Owner-approved 2026-12-23. Protocol fixed before any run and written to hcx1/nurse_x1_600_protocol.json.
Complements v4 (A300) and v5 (Bp300). Instances 1-18, seeds 1-3, 4 workers, arms interleaved per (instance, seed).
Primary: per-instance median validated penalty, two-sided Wilcoxon Bp600 vs A600; descriptive.
Missing schedules counted as failures. Resumable. Usage: python scripts/nurse_experiment_x1_600.py"""
import json, time, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
import nurse_experiment_v3 as V3

T = 600.0
PROTOCOL = {"experiment": "X1 600 s", "arms": ["A600", "Bp600"], "definition": "arms A and Bp of experiment 3 with T=600 s (Bp phases T/3)",
            "budget_s": T, "clock": "end-to-end incl. model build", "workers": L.WORKERS, "instances": list(range(1, 19)),
            "seeds": [1, 2, 3], "runs": 108, "status": "exploratory",
            "test": "two-sided Wilcoxon on per-instance median penalty Bp600 vs A600; descriptive; failures reported as counts",
            "note": "runs sequentially after X3; other machine workload not controlled"}

if __name__ == "__main__":
    V3.T = T
    out = L.root / "results/ar11/hcx1/nurse_x1_600.jsonl"; out.parent.mkdir(parents=True, exist_ok=True)
    pf = out.parent / "nurse_x1_600_protocol.json"
    if not pf.exists(): pf.write_text(json.dumps(PROTOCOL, indent=1), encoding="utf-8")
    done = set()
    if out.exists():
        for l in out.open(encoding="utf-8"): r = json.loads(l); done.add((r["id"], r["seed"], r["arm"]))
    fn = {"A600": V3.arm_plain, "Bp600": V3.arm_Bp}
    with out.open("a", encoding="utf-8") as f:
        for i in PROTOCOL["instances"]:
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            for seed in PROTOCOL["seeds"]:
                for arm in PROTOCOL["arms"]:
                    if (i, seed, arm) in done: continue
                    t0 = time.time()
                    try: ros, ob, cert, lb = fn[arm](inst, seed, t0)
                    except Exception as e: ros, ob, cert, lb = None, None, False, repr(e)[:120]
                    rec = {"id": i, "seed": seed, "arm": arm, "budget_s": T, "wall_s": round(time.time() - t0, 1), "best_known": L.best.get(i)}
                    if ros is not None:
                        v, o = L.validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                    else: rec["error"] = lb
                    f.write(json.dumps(rec) + "\n"); f.flush()
