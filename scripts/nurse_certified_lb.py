"""Experiment (b): plain CP-SAT vs certified local branching + exact fallback, equal total budget.
PROTOCOL is fixed here before any run. Arm A: plain CP-SAT for 30 s. Arm B: 10 s plain CP-SAT -> incumbent;
if proved optimal or equal to the proven lower bound, stop (certified); else 10 s local branching around the
incumbent (L1 radius r = round(0.2 * #assigned shifts) on assignment variables); if the restricted optimum equals
the phase-1 lower bound, stop (certified); else 10 s unrestricted fallback seeded by the best incumbent.
All final schedules are checked by the independent validator. Private benchmark data; no raw data stored in results."""
import sys, json, time, zipfile, re, pathlib
root = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root / "src"))
from ortools.sat.python import cp_model
from opticare.nurse_validator import parse, validate
PROTOCOL = {"instances": list(range(1, 19)), "seeds": [1, 2, 3], "total_budget_s": 30, "phase_s": 10, "workers": 4,
            "radius_rule": "round(0.2 * n_assigned)", "primary_endpoint": "final penalty, paired by instance (median over seeds)",
            "test": "two-sided Wilcoxon signed-rank on per-instance median relative difference (B-A)/A, alpha=0.05",
            "safety": "validator violations == 0 and no certified result worse than best-known penalty"}
if len(sys.argv) > 1 and sys.argv[1] == "protocol": print(json.dumps(PROTOCOL)); sys.exit()
I = zipfile.ZipFile(root / "evidence/AR8/local_data/DS-HC03/instances1_24.zip")
S = zipfile.ZipFile(root / "evidence/AR8/local_data/DS-NO01/instances1_24solutions.zip")
best = {}
for n in S.namelist():
    m = re.search(r"XML/Instance(\d+)\.Solution\.(\d+)\.roster", n)
    if m: best[int(m.group(1))] = min(best.get(int(m.group(1)), 10**12), int(m.group(2)))

def build(inst):
    H, E, Sh = inst["H"], list(inst["staff"]), list(inst["shifts"])
    m = cp_model.CpModel(); x = {(e, d, s): m.NewBoolVar("") for e in E for d in range(H) for s in Sh}; w = {}
    for e in E:
        p = inst["staff"][e]
        for d in range(H):
            w[e, d] = m.NewBoolVar(""); m.Add(sum(x[e, d, s] for s in Sh) == w[e, d])
            if d in inst["off"][e]: m.Add(w[e, d] == 0)
            if d + 1 < H:
                for s in Sh:
                    for f in inst["shifts"][s]["forbid"]: m.AddBoolOr([x[e, d, s].Not(), x[e, d + 1, f].Not()])
        for s, c in p["max_shifts"].items(): m.Add(sum(x[e, d, s] for d in range(H)) <= c)
        tot = sum(inst["shifts"][s]["len"] * x[e, d, s] for d in range(H) for s in Sh); m.Add(tot <= p["max_tot"]); m.Add(tot >= p["min_tot"])
        for i in range(H - p["max_cons"]): m.Add(sum(w[e, d] for d in range(i, i + p["max_cons"] + 1)) <= p["max_cons"])
        for k in range(1, p["min_cons"]):
            for i in range(1, H - k): m.AddBoolOr([w[e, i - 1]] + [w[e, i + j].Not() for j in range(k)] + [w[e, i + k]])
        for k in range(1, p["min_off"]):
            for i in range(1, H - k): m.AddBoolOr([w[e, i - 1].Not()] + [w[e, i + j] for j in range(k)] + [w[e, i + k].Not()])
        wk = []
        for q in range(H // 7 + 1):
            ds = [q * 7 + k for k in (5, 6) if q * 7 + k < H]
            if ds:
                b = m.NewBoolVar(""); [m.AddImplication(w[e, d], b) for d in ds]; wk.append(b)
        m.Add(sum(wk) <= p["max_wk"])
    pen = []
    for e, d, s, wt in inst["on"]: pen.append(wt * (1 - x[e, d, s]))
    for e, d, s, wt in inst["offr"]: pen.append(wt * x[e, d, s])
    for (d, s), (req, wu, wo) in inst["cover"].items():
        c = sum(x[e, d, s] for e in E); u = m.NewIntVar(0, len(E), ""); o = m.NewIntVar(0, len(E), "")
        m.Add(c + u - o == req); pen += [wu * u, wo * o]
    return m, x, sum(pen), E, Sh, H

def run(m, obj, tl, seed, hint=None, ub=None):
    if hint is not None:
        for v, val in hint.items(): m.AddHint(v, val)
    if ub is not None: m.Add(obj <= ub)
    m.Minimize(obj); sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = tl
    sv.parameters.num_workers = PROTOCOL["workers"]; sv.parameters.random_seed = seed
    st = sv.Solve(m); ok = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    return sv, st, ok

def roster(sv, x, E, Sh, H): return {e: {d: s for d in range(H) for s in Sh if sv.Value(x[e, d, s])} for e in E}

def arm_A(inst, seed):
    m, x, obj, E, Sh, H = build(inst); sv, st, ok = run(m, obj, PROTOCOL["total_budget_s"], seed)
    return (roster(sv, x, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)

def arm_B(inst, seed):
    P = PROTOCOL["phase_s"]
    m, x, obj, E, Sh, H = build(inst); sv, st, ok = run(m, obj, P, seed)
    if not ok: return None, None, False, None
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); val = {v: sv.Value(v) for v in x.values()}; ros = roster(sv, x, E, Sh, H)
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return ros, best, True, lb
    nas = sum(val.values()); r = round(0.2 * nas)
    m2, x2, obj2, *_ = build(inst); keys = list(x.keys())
    m2.Add(sum((1 - x2[k]) if val[x[k]] else x2[k] for k in keys) <= r)
    sv2, st2, ok2 = run(m2, obj2, P, seed, hint={x2[k]: val[x[k]] for k in keys}, ub=int(best))
    if ok2 and sv2.ObjectiveValue() <= best:
        best, ros = sv2.ObjectiveValue(), roster(sv2, x2, E, Sh, H); val = {x[k]: sv2.Value(x2[k]) for k in keys}
        if best <= lb + 1e-6: return ros, best, True, lb
    m3, x3, obj3, *_ = build(inst)
    sv3, st3, ok3 = run(m3, obj3, P, seed, hint={x3[k]: val[x[k]] for k in keys}, ub=int(best))
    if ok3 and sv3.ObjectiveValue() <= best: best, ros = sv3.ObjectiveValue(), roster(sv3, x3, E, Sh, H)
    return ros, best, False, max(lb, sv3.BestObjectiveBound() if ok3 else lb)

out = root / "results/ar11/hc/nurse_certified_lb.jsonl"
with out.open("a", encoding="utf-8") as f:
    for i in PROTOCOL["instances"]:
        inst = parse(I.read(f"instances1_24/Instance{i}.txt").decode())
        for seed in PROTOCOL["seeds"]:
            for arm, fn in (("A_plain", arm_A), ("B_certLB", arm_B)):
                t0 = time.time(); ros, ob, cert, lb = fn(inst, seed); wall = round(time.time() - t0, 1)
                rec = {"id": i, "seed": seed, "arm": arm, "wall_s": wall, "best_known": best.get(i)}
                if ros is not None:
                    v, o = validate(inst, ros); rec.update(objective=o, claimed=ob, violations=len(v), certified=cert, lower_bound=lb)
                f.write(json.dumps(rec) + "\n"); f.flush()
