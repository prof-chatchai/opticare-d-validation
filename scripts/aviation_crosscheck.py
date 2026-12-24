"""Cross-check: validate schedules produced by the source CPMpy model with the
independent validator, and confirm it rejects corrupted versions. Private data only."""
import sys, json, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
repo = root / "evidence/AR8/local_data/DS-AV01/repo"
sys.path.insert(0, str(repo)); sys.path.insert(0, str(root / "src"))
import io, contextlib
from models import SchedulingModel
from utils import read_instance
from opticare.aviation_validator import load, validate, objectives

name = sys.argv[1]; tl = int(sys.argv[2]) if len(sys.argv) > 2 else 60
path = repo / "data" / name
inst = load(path)
tasks, cal, same = read_instance(str(path))
m = SchedulingModel(tasks, cal, same)
with contextlib.redirect_stdout(io.StringIO()):
    ok = m.solve(time_limit=tl, solver="ortools")
out = {"instance": name, "solved": bool(ok), "status": str(m.status())}
if ok:
    sol = m.get_solution()
    sched = {r.task_id: (r.assigned_team, int(r.start), int(r.end)) for r in sol.itertuples()}
    out["violations"] = validate(inst, sched)
    out["objectives_teams_dispersion"] = objectives(inst, sched)
    bad = dict(sched); t0 = next(iter(bad)); tm = bad[t0]
    bad[t0] = (tm[0], tm[1] + 10**6, tm[2] + 10**6)
    out["corrupted_rejected"] = len(validate(inst, bad)) > 0
    one = {t: (inst["teams"][0], s, e) for t, (_, s, e) in sched.items()}
    out["all_one_team_rejected"] = len(validate(inst, one)) > 0
print(json.dumps(out))
