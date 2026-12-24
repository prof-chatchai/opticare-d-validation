"""Experiment v2 (pre-registered before any run). Nurse rostering instances 1-18, validator-checked penalties.
Main: arms A (plain CP-SAT), B (certified local branching, radius 0.2), LNS (10 s plain then employee-based LNS), 30 s total, seeds 1-5.
Sensitivity 1: B with radius 0.1 and 0.4, 30 s, seeds 1-3.   Sensitivity 2: A, B(0.2), LNS at 60 s, seeds 1-2.
Primary analysis: per-instance median penalty over seeds; two-sided Wilcoxon signed-rank vs A for each arm, Bonferroni over the two
main comparisons (B, LNS) at alpha=0.05. Safety: zero validator violations; no certified result worse than best-known."""
import sys, json, time
sys.path.insert(0, __import__("pathlib").Path(__file__).resolve().parent.as_posix())
import nurse_lib as L
PROTOCOL = {"instances": list(range(1, 19)),
 "main": {"budget_s": 30, "seeds": [1, 2, 3, 4, 5], "arms": ["A", "B02", "LNS"]},
 "sens_radius": {"budget_s": 30, "seeds": [1, 2, 3], "arms": ["B01", "B04"]},
 "sens_budget": {"budget_s": 60, "seeds": [1, 2], "arms": ["A", "B02", "LNS"]},
 "workers": L.WORKERS, "test": "two-sided Wilcoxon signed-rank vs A on per-instance median penalty; Bonferroni x2"}
if len(sys.argv) > 1 and sys.argv[1] == "protocol": print(json.dumps(PROTOCOL)); sys.exit()
FN = {"A": lambda i, s, T: L.arm_A(i, s, T), "B02": lambda i, s, T: L.arm_B(i, s, T, 0.2), "B01": lambda i, s, T: L.arm_B(i, s, T, 0.1),
      "B04": lambda i, s, T: L.arm_B(i, s, T, 0.4), "LNS": lambda i, s, T: L.arm_LNS(i, s, T)}
out = L.root / "results/ar11/hc/nurse_v2.jsonl"; done = set()
if out.exists():
    for l in out.read_text(encoding="utf-8").splitlines():
        r = json.loads(l); done.add((r["block"], r["id"], r["seed"], r["arm"]))
with out.open("a", encoding="utf-8") as f:
    for block in ("main", "sens_radius", "sens_budget"):
        cfg = PROTOCOL[block]
        for i in PROTOCOL["instances"]:
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            for seed in cfg["seeds"]:
                for arm in cfg["arms"]:
                    if (block, i, seed, arm) in done: continue
                    t0 = time.time()
                    try: ros, ob, cert, lb = FN[arm](inst, seed, cfg["budget_s"])
                    except Exception as e: ros, ob, cert, lb = None, None, False, repr(e)[:100]
                    rec = {"block": block, "id": i, "seed": seed, "arm": arm, "budget_s": cfg["budget_s"], "wall_s": round(time.time() - t0, 1), "best_known": L.best.get(i)}
                    if ros is not None:
                        v, o = L.validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                    else: rec["error"] = lb
                    f.write(json.dumps(rec) + "\n"); f.flush()
