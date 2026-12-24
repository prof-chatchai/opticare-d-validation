"""Baseline 2: plain CP-SAT model of the nurse rostering benchmark (no learning), validated by
the independent validator and compared with the published best-known penalty.
PROTOCOL fixed before running: instances 1-24, 30 s limit, 4 workers, seed 1. Private data."""
import sys, json, time, zipfile, re, pathlib
root = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root / "src"))
from ortools.sat.python import cp_model
from opticare.nurse_validator import parse, validate
PROTOCOL = {"instances": list(range(1, 25)), "time_limit_s": 30, "workers": 4, "seed": 1}
I = zipfile.ZipFile(root / "evidence/AR8/local_data/DS-HC03/instances1_24.zip")
S = zipfile.ZipFile(root / "evidence/AR8/local_data/DS-NO01/instances1_24solutions.zip")
best = {}
for n in S.namelist():
    m = re.search(r"XML/Instance(\d+)\.Solution\.(\d+)\.roster", n)
    if m: best[int(m.group(1))] = min(best.get(int(m.group(1)), 10**12), int(m.group(2)))

def solve(inst, tl):
    H, E, Sh = inst["H"], list(inst["staff"]), list(inst["shifts"])
    m = cp_model.CpModel(); x = {(e, d, s): m.NewBoolVar(f"x{e}{d}{s}") for e in E for d in range(H) for s in Sh}
    w = {}
    for e in E:
        p = inst["staff"][e]
        for d in range(H):
            w[e, d] = m.NewBoolVar(f"w{e}{d}"); m.Add(sum(x[e, d, s] for s in Sh) == w[e, d])
            if d in inst["off"][e]: m.Add(w[e, d] == 0)
            if d + 1 < H:
                for s in Sh:
                    for f in inst["shifts"][s]["forbid"]: m.AddBoolOr([x[e, d, s].Not(), x[e, d + 1, f].Not()])
        for s, c in p["max_shifts"].items(): m.Add(sum(x[e, d, s] for d in range(H)) <= c)
        tot = sum(inst["shifts"][s]["len"] * x[e, d, s] for d in range(H) for s in Sh)
        m.Add(tot <= p["max_tot"]); m.Add(tot >= p["min_tot"])
        for i in range(H - p["max_cons"]): m.Add(sum(w[e, d] for d in range(i, i + p["max_cons"] + 1)) <= p["max_cons"])
        for k in range(1, p["min_cons"]):
            for i in range(1, H - k): m.AddBoolOr([w[e, i - 1]] + [w[e, i + j].Not() for j in range(k)] + [w[e, i + k]])
        for k in range(1, p["min_off"]):
            for i in range(1, H - k): m.AddBoolOr([w[e, i - 1].Not()] + [w[e, i + j] for j in range(k)] + [w[e, i + k].Not()])
        wk = []
        for q in range(H // 7 + 1):
            ds = [q * 7 + k for k in (5, 6) if q * 7 + k < H]
            if ds:
                b = m.NewBoolVar(f"wk{e}{q}"); [m.AddImplication(w[e, d], b) for d in ds]; wk.append(b)
        m.Add(sum(wk) <= p["max_wk"])
    pen = []
    for e, d, s, wt in inst["on"]: pen.append(wt * (1 - x[e, d, s]))
    for e, d, s, wt in inst["offr"]: pen.append(wt * x[e, d, s])
    for (d, s), (req, wu, wo) in inst["cover"].items():
        c = sum(x[e, d, s] for e in E); u = m.NewIntVar(0, len(E), ""); o = m.NewIntVar(0, len(E), "")
        m.Add(c + u - o == req); pen += [wu * u, wo * o]
    m.Minimize(sum(pen)); sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = tl
    sv.parameters.num_workers = PROTOCOL["workers"]; sv.parameters.random_seed = PROTOCOL["seed"]
    t0 = time.time(); st = sv.Solve(m); wall = time.time() - t0
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE): return sv.StatusName(st), wall, None, None
    ros = {e: {d: s for d in range(H) for s in Sh if sv.Value(x[e, d, s])} for e in E}
    return sv.StatusName(st), wall, ros, sv.BestObjectiveBound()

out = root / "results/ar11/hc/nurse_baseline.jsonl"; out.parent.mkdir(parents=True, exist_ok=True)
if len(sys.argv) > 1 and sys.argv[1] == "protocol": print(json.dumps(PROTOCOL)); sys.exit()
with out.open("a", encoding="utf-8") as f:
    for i in PROTOCOL["instances"]:
        inst = parse(I.read(f"instances1_24/Instance{i}.txt").decode()); st, wall, ros, lb = solve(inst, PROTOCOL["time_limit_s"])
        rec = {"id": i, "status": st, "wall_s": round(wall, 1), "best_known": best.get(i)}
        if ros is not None:
            v, o = validate(inst, ros); rec.update(violations=len(v), objective=o, lower_bound=lb, gap_to_best_known_pct=round(100 * (o - best[i]) / best[i], 1) if best.get(i) else None)
        f.write(json.dumps(rec) + "\n"); f.flush()
