"""Experiment v4: long-budget plain CP-SAT baseline (protocol fixed before any run; exploratory).
Purpose: measure how far the 30 s plain baseline used in experiments 1-3 is from a longer budget,
because published practice on these instances uses 300-600 s. No new method is tested.
Arm: A300 = plain CP-SAT, 300 s END-TO-END clock (model build inside), 4 workers, linearization default.
Instances 1-18 with seeds 1-3; instances 19-24 with seed 1 (plain CP-SAT returned no schedule at 30 s there).
Every returned roster goes through the independent validator; missing schedules are counted, not dropped.
MILP baseline: NOT included (no verified formulation exists); reported as an open item.
Output: results/ar11/hc4/nurse_v4.jsonl (new folder; earlier results are not touched). Resumable."""
import json, time, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
from ortools.sat.python import cp_model
T = 300.0
PLAN = [(i, s) for i in range(1, 19) for s in (1, 2, 3)] + [(i, 1) for i in range(19, 25)]
PROTOCOL = {"arm": "A300", "budget_s": T, "clock": "end-to-end incl. model build", "workers": L.WORKERS,
            "plan": "instances 1-18 x seeds 1-3; instances 19-24 x seed 1", "runs": len(PLAN),
            "status": "exploratory", "milp": "not included (no verified formulation)",
            "endpoint": "validated penalty and gap to best-known; counts of missing schedules"}
out = L.root / "results/ar11/hc4/nurse_v4.jsonl"
if __name__ == "__main__":
    out.parent.mkdir(parents=True, exist_ok=True)
    pf = out.parent / "nurse_v4_protocol.json"
    if not pf.exists(): pf.write_text(json.dumps(PROTOCOL, indent=1), encoding="utf-8")
    if len(sys.argv) > 1 and sys.argv[1] == "protocol": print(json.dumps(PROTOCOL)); sys.exit()
    limit = float(sys.argv[1]) if len(sys.argv) > 1 else T  # smoke test only: python nurse_experiment_v4.py 10 (writes elsewhere)
    dest = out if limit == T else out.parent / "smoke.jsonl"
    done = set()
    if dest.exists():
        for l in dest.open(encoding="utf-8"): r = json.loads(l); done.add((r["id"], r["seed"]))
    plan = PLAN if limit == T else PLAN[:1]
    with dest.open("a", encoding="utf-8") as f:
        for i, seed in plan:
            if (i, seed) in done: continue
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            t0 = time.time(); m, x, obj, E, Sh, H = L.build(inst); m.Minimize(obj)
            sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = max(0.5, t0 + limit - time.time())
            sv.parameters.num_workers = L.WORKERS; sv.parameters.random_seed = seed
            st = sv.Solve(m); wall = round(time.time() - t0, 1)
            rec = {"id": i, "seed": seed, "arm": "A300", "budget_s": limit, "wall_s": wall, "best_known": L.best.get(i), "status": sv.StatusName(st)}
            if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                ros = {e: {d: s for d in range(H) for s in Sh if sv.Value(x[(e, d, s)])} for e in E}
                v, o = L.validate(inst, ros); rec.update(objective=o, claimed=sv.ObjectiveValue(), violations=len(v), lower_bound=sv.BestObjectiveBound())
            else: rec["error"] = "no schedule"
            f.write(json.dumps(rec) + "\n"); f.flush()
