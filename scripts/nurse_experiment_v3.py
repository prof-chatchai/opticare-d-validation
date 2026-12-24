"""Experiment v3 (protocol written before any run; exploratory, not confirmatory).
Strict END-TO-END wall clock: the clock starts before model construction and every arm
stops at T=30 s (validation and file output are outside the clock). 4 workers.
Arms: A (plain CP-SAT), Alin2 (CP-SAT linearization_level=2), Bp (certified restricted search,
repaired: if phase 1 has no incumbent, plain search continues with the remaining budget),
LNSp (employee LNS, same repair). Instances 1-18, seeds 1-3.
Primary: per-instance median validated penalty, two-sided Wilcoxon vs A, Bonferroni x3; missing
schedules reported as counts and analysed as failures (no silent exclusion)."""
import json, time, random, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
from ortools.sat.python import cp_model
T = 30.0
PROTOCOL = {"instances": list(range(1, 19)), "seeds": [1, 2, 3], "arms": ["A", "Alin2", "Bp", "LNSp"], "budget_s": T, "clock": "end-to-end incl. model build", "workers": L.WORKERS,
            "test": "two-sided Wilcoxon vs A on per-instance median; Bonferroni x3; failures reported as counts"}
if len(sys.argv) > 1 and sys.argv[1] == "protocol": print(json.dumps(PROTOCOL)); sys.exit()

def solve(m, deadline, seed, hint=None, lin=None):
    tl = deadline - time.time()
    if tl < 0.5: return None, None, False
    if hint:
        for v, val in hint.items(): m.AddHint(v, val)
    sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = tl; sv.parameters.num_workers = L.WORKERS; sv.parameters.random_seed = seed
    if lin is not None: sv.parameters.linearization_level = lin
    st = sv.Solve(m); return sv, st, st in (cp_model.OPTIMAL, cp_model.FEASIBLE)

def base_model(inst):
    m, x, obj, E, Sh, H = L.build(inst); m.Minimize(obj); return m, x, E, Sh, H

def ros_from(vals, E, Sh, H): return {e: {d: s for d in range(H) for s in Sh if vals[(e, d, s)]} for e in E}

def arm_plain(inst, seed, t0, lin=None):
    m, x, E, Sh, H = base_model(inst); sv, st, ok = solve(m, t0 + T, seed, lin=lin)
    return (ros_from({k: sv.Value(v) for k, v in x.items()}, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)

def phase1(inst, seed, t0):
    m, x, E, Sh, H = base_model(inst); sv, st, ok = solve(m, min(t0 + T / 3 + 0.0, t0 + T), seed)
    return m, x, E, Sh, H, sv, st, ok

def arm_Bp(inst, seed, t0, frac=0.2):
    m, x, E, Sh, H, sv, st, ok = phase1(inst, seed, t0)
    if not ok:  # repair: continue plain search with the remaining end-to-end budget
        sv, st, ok = solve(m, t0 + T, seed)
        return (ros_from({k: sv.Value(v) for k, v in x.items()}, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); cur = {k: sv.Value(v) for k, v in x.items()}
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return ros_from(cur, E, Sh, H), best, True, lb
    r = round(frac * sum(cur.values())); mm = m.clone(); xx = {k: mm.get_bool_var_from_proto_index(v.index) for k, v in x.items()}
    mm.Add(sum((1 - xx[k]) if cur[k] else xx[k] for k in xx) <= r)
    s2, st2, ok2 = solve(mm, min(time.time() + T / 3, t0 + T), seed, hint={xx[k]: cur[k] for k in xx})
    if ok2 and s2.ObjectiveValue() <= best:
        best = s2.ObjectiveValue(); cur = {k: s2.Value(v) for k, v in xx.items()}
        if best <= lb + 1e-6: return ros_from(cur, E, Sh, H), best, True, lb
    m3 = m.clone(); x3 = {k: m3.get_bool_var_from_proto_index(v.index) for k, v in x.items()}
    s3, st3, ok3 = solve(m3, t0 + T, seed, hint={x3[k]: cur[k] for k in x3})
    if ok3 and s3.ObjectiveValue() <= best: best = s3.ObjectiveValue(); cur = {k: s3.Value(v) for k, v in x3.items()}
    return ros_from(cur, E, Sh, H), best, False, lb

def arm_LNSp(inst, seed, t0, slice_s=2.0, free_frac=0.3):
    m, x, E, Sh, H, sv, st, ok = phase1(inst, seed, t0)
    if not ok:
        sv, st, ok = solve(m, t0 + T, seed)
        return (ros_from({k: sv.Value(v) for k, v in x.items()}, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); cur = {k: sv.Value(v) for k, v in x.items()}
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return ros_from(cur, E, Sh, H), best, True, lb
    rng = random.Random(seed); it = 0; end = t0 + T
    while time.time() < end - 0.5:
        it += 1; free = set(rng.sample(E, max(1, round(free_frac * len(E)))))
        mm = m.clone(); xx = {k: mm.get_bool_var_from_proto_index(v.index) for k, v in x.items()}
        for (e, d, s), v in xx.items():
            if e not in free: mm.Add(v == cur[(e, d, s)])
        sub = cp_model.CpSolver(); sub.parameters.max_time_in_seconds = min(slice_s, max(0.5, end - time.time())); sub.parameters.num_workers = L.WORKERS; sub.parameters.random_seed = seed + it
        for k, v in xx.items(): mm.AddHint(v, cur[k])
        s2 = sub.Solve(mm)
        if s2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) and sub.ObjectiveValue() <= best: best = sub.ObjectiveValue(); cur = {k: sub.Value(v) for k, v in xx.items()}
    return ros_from(cur, E, Sh, H), best, False, lb

FN = {"A": lambda i, s, t0: arm_plain(i, s, t0), "Alin2": lambda i, s, t0: arm_plain(i, s, t0, lin=2), "Bp": arm_Bp, "LNSp": arm_LNSp}
if __name__ == "__main__":
    out = L.root / "results/ar11/hc/nurse_v3.jsonl"; done = set()
    if out.exists():
        for l in out.open(encoding="utf-8"): r = json.loads(l); done.add((r["id"], r["seed"], r["arm"]))
    with out.open("a", encoding="utf-8") as f:
        for i in PROTOCOL["instances"]:
            inst = L.parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
            for seed in PROTOCOL["seeds"]:
                for arm in PROTOCOL["arms"]:
                    if (i, seed, arm) in done: continue
                    t0 = time.time()
                    try: ros, ob, cert, lb = FN[arm](inst, seed, t0)
                    except Exception as e: ros, ob, cert, lb = None, None, False, repr(e)[:120]
                    wall = round(time.time() - t0, 1); rec = {"id": i, "seed": seed, "arm": arm, "budget_s": T, "wall_s": wall, "best_known": L.best.get(i)}
                    if ros is not None:
                        v, o = L.validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                    else: rec["error"] = lb
                    f.write(json.dumps(rec) + "\n"); f.flush()
