"""Experiment v5: certified arm (Bp, as in experiment 3) at 300 s END-TO-END. Exploratory.
Owner-approved 2026-12-22. Protocol fixed before any run and written to hc5/nurse_v5_protocol.json.
Pairs with v4 (A300, same clock, same workers, same seeds) for instances 1-18, seeds 1-3 (54 runs).
Primary: per-instance median validated penalty, two-sided Wilcoxon Bp300 vs A300; descriptive.
Missing schedules are counted as failures. Waits for v4 to reach 60 rows so the runs never share CPU.
Resumable. Usage: python scripts/nurse_experiment_v5.py"""
import json, time, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
import nurse_experiment_v3 as V3

V3.T = 300.0
PROTOCOL = {"arm": "Bp300", "definition": "arm Bp of experiment 3 with T=300 s (phases T/3)", "budget_s": V3.T,
            "clock": "end-to-end incl. model build", "workers": L.WORKERS, "instances": list(range(1, 19)),
            "seeds": [1, 2, 3], "runs": 54, "comparator": "A300 from experiment v4", "status": "exploratory",
            "test": "two-sided Wilcoxon on per-instance medians vs A300; failures reported as counts"}
v4 = L.root / "results/ar11/hc4/nurse_v4.jsonl"
out = L.root / "results/ar11/hc5/nurse_v5.jsonl"
if __name__ == "__main__":
    out.parent.mkdir(parents=True, exist_ok=True)
    pf = out.parent / "nurse_v5_protocol.json"
    if not pf.exists(): pf.write_text(json.dumps(PROTOCOL, indent=1), encoding="utf-8")
    while sum(1 for _ in v4.open(encoding="utf-8")) < 60: time.sleep(30)
    done = set()
    if out.exists():
        for l in out.open(encoding="utf-8"): r = json.loads(l); done.add((r["id"], r["seed"]))
    with out.open("a", encoding="utf-8") as f:
        for i in PROTOCOL["instances"]:
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            for seed in PROTOCOL["seeds"]:
                if (i, seed) in done: continue
                t0 = time.time()
                try: ros, ob, cert, lb = V3.arm_Bp(inst, seed, t0)
                except Exception as e: ros, ob, cert, lb = None, None, False, repr(e)[:120]
                rec = {"id": i, "seed": seed, "arm": "Bp300", "budget_s": V3.T, "wall_s": round(time.time() - t0, 1), "best_known": L.best.get(i)}
                if ros is not None:
                    v, o = L.validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                else: rec["error"] = lb
                f.write(json.dumps(rec) + "\n"); f.flush()
