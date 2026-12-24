"""Baseline run (source SchedulingModel, lexicographic: teams then dispersion) with the
independent validator. Settings are fixed in PROTOCOL below before looking at results."""
import sys, json, time, pathlib, io, contextlib
root = pathlib.Path(__file__).resolve().parents[1]
repo = root / "evidence/AR8/local_data/DS-AV01/repo"
sys.path.insert(0, str(repo)); sys.path.insert(0, str(root / "src"))
from models import SchedulingModel
from utils import read_instance
from opticare.aviation_validator import load, validate, objectives

PROTOCOL = {"folder": "anon_jsons", "ids": list(range(0, 275, 9))[:30], "stage_time_limit_s": 10,
            "solver": "ortools", "objectives": ["nb_teams", "dispersion(max-min)"], "model": "SchedulingModel defaults"}
out = root / "results/ar11/aviation_baseline.jsonl"
if len(sys.argv) > 1 and sys.argv[1] == "protocol":
    print(json.dumps(PROTOCOL)); sys.exit()
with out.open("a", encoding="utf-8") as fo:
    for i in PROTOCOL["ids"]:
        p = repo / "data" / PROTOCOL["folder"] / f"instance_{i}.json"
        rec = {"id": i}
        try:
            inst = load(p); tasks, cal, same = read_instance(str(p))
            m = SchedulingModel(tasks, cal, same)
            m.set_lexico_objectives([m.get_nb_teams_objective(), m.get_dispersion_objective()])
            t0 = time.time()
            with contextlib.redirect_stdout(io.StringIO()):
                ok = m.solve(time_limit=PROTOCOL["stage_time_limit_s"], solver=PROTOCOL["solver"])
            rec.update(wall_s=round(time.time() - t0, 2), solved=bool(ok), n_tasks=len(tasks),
                       stage_status=[str(s.exitstatus) for s in getattr(m, "solver_stati", [])])
            if ok:
                sol = m.get_solution()
                sched = {r.task_id: (r.assigned_team, int(r.start), int(r.end)) for r in sol.itertuples()}
                rec["violations"] = validate(inst, sched)
                rec["teams"], rec["dispersion"] = objectives(inst, sched)
        except Exception as e:
            rec["error"] = repr(e)[:200]
        fo.write(json.dumps(rec) + "\n"); fo.flush()
