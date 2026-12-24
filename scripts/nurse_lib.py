"""Shared helpers for nurse rostering experiments (CP-SAT model, runners). Private benchmark data."""
import sys, json, time, zipfile, re, pathlib, random
root = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root / "src"))
from ortools.sat.python import cp_model
from opticare.nurse_validator import parse, validate
WORKERS = 4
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
    sv.parameters.num_workers = WORKERS; sv.parameters.random_seed = seed
    st = sv.Solve(m); ok = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
    return sv, st, ok

def roster(sv, x, E, Sh, H): return {e: {d: s for d in range(H) for s in Sh if sv.Value(x[e, d, s])} for e in E}


def arm_A(inst, seed, total=30):
    m, x, obj, E, Sh, H = build(inst); sv, st, ok = run(m, obj, total, seed)
    return (roster(sv, x, E, Sh, H), sv.ObjectiveValue(), False, sv.BestObjectiveBound()) if ok else (None, None, False, None)

def arm_B(inst, seed, total=30, frac=0.2):
    P = total / 3
    m, x, obj, E, Sh, H = build(inst); sv, st, ok = run(m, obj, P, seed)
    if not ok: return None, None, False, None
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); val = {v: sv.Value(v) for v in x.values()}; ros = roster(sv, x, E, Sh, H)
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return ros, best, True, lb
    r = round(frac * sum(val.values())); m2, x2, obj2, *_ = build(inst); keys = list(x.keys())
    m2.Add(sum((1 - x2[k]) if val[x[k]] else x2[k] for k in keys) <= r)
    sv2, st2, ok2 = run(m2, obj2, P, seed, hint={x2[k]: val[x[k]] for k in keys}, ub=int(best))
    if ok2 and sv2.ObjectiveValue() <= best:
        best, ros = sv2.ObjectiveValue(), roster(sv2, x2, E, Sh, H); val = {x[k]: sv2.Value(x2[k]) for k in keys}
        if best <= lb + 1e-6: return ros, best, True, lb
    m3, x3, obj3, *_ = build(inst)
    sv3, st3, ok3 = run(m3, obj3, P, seed, hint={x3[k]: val[x[k]] for k in keys}, ub=int(best))
    if ok3 and sv3.ObjectiveValue() <= best: best, ros = sv3.ObjectiveValue(), roster(sv3, x3, E, Sh, H)
    return ros, best, False, max(lb, sv3.BestObjectiveBound() if ok3 else lb)

def arm_LNS(inst, seed, total=30, slice_s=2.0, free_frac=0.3):
    """10 s plain CP-SAT, then employee-based large neighbourhood search: free a random 30% of employees, fix the rest."""
    P = total / 3
    m, x, obj, E, Sh, H = build(inst); sv, st, ok = run(m, obj, P, seed)
    if not ok: return None, None, False, None
    best, lb = sv.ObjectiveValue(), sv.BestObjectiveBound(); cur = {k: sv.Value(v) for k, v in x.items()}; ros = roster(sv, x, E, Sh, H)
    if st == cp_model.OPTIMAL or best <= lb + 1e-6: return ros, best, True, lb
    base, bx, bobj, *_ = build(inst); base.Minimize(bobj); rng = random.Random(seed); t_end = time.time() + (total - P); it = 0
    while time.time() < t_end - 0.5:
        it += 1; free = set(rng.sample(E, max(1, round(free_frac * len(E)))))
        mm = base.clone(); xx = {k: mm.get_bool_var_from_proto_index(v.index) for k, v in bx.items()}
        for (e, d, s), v in xx.items():
            if e not in free: mm.Add(v == cur[(e, d, s)])
        for k, v in xx.items(): mm.AddHint(v, cur[k])
        sub = cp_model.CpSolver(); sub.parameters.max_time_in_seconds = min(slice_s, max(0.5, t_end - time.time()))
        sub.parameters.num_workers = WORKERS; sub.parameters.random_seed = seed + it
        s2 = sub.Solve(mm)
        if s2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) and sub.ObjectiveValue() <= best:
            best = sub.ObjectiveValue(); cur = {k: sub.Value(v) for k, v in xx.items()}; ros = {e: {d: s for d in range(H) for s in Sh if cur[(e, d, s)]} for e in E}
    return ros, best, False, lb
