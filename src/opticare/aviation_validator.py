"""Independent feasibility/objective validator for the KU Leuven aviation
allocation-and-scheduling instances (DS-AV01). Pure standard library: it shares
no code with the CPMpy model and re-derives every hard constraint from the JSON.

Schedule format: {task_id: (team_id, start, end)}; team_id None means unallocated.
Calendar semantics (derived from the source reader): data['calendar'][team] lists
AVAILABLE windows; time inside the horizon but outside them is unavailable.
Horizon = [min release, max due] over all tasks.
"""
import json
from collections import defaultdict

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def validate(inst, sched, allow_unalloc=False):
    """Return a sorted list of violation strings; empty list means feasible."""
    v = []
    teams = set(inst["teams"]); tasks = list(inst["tasks"])
    if set(sched) - set(tasks): v.append("unknown tasks in schedule")
    release = {t: inst["start_window"][t][0] for t in tasks}
    due = {t: inst["end_window"][t][1] for t in tasks}
    h0, h1 = min(release.values()), max(due.values())
    by_team = defaultdict(list)
    for t in tasks:
        if t not in sched or sched[t][0] is None:
            if not allow_unalloc: v.append(f"{t}: unallocated")
            continue
        team, s, e = sched[t]
        if team not in teams: v.append(f"{t}: unknown team {team}"); continue
        if team not in set(inst["compatible_teams"].get(t, teams)): v.append(f"{t}: incompatible team {team}")
        if e - s != inst["tasks_data"][t]["duration"]: v.append(f"{t}: end-start != duration")
        if s < release[t] or e > due[t]: v.append(f"{t}: outside [{release[t]},{due[t]}]")
        wins = [(max(a, h0), min(b, h1)) for a, b in inst["calendar"][team]]
        if not any(a <= s and e <= b for a, b in wins): v.append(f"{t}: team {team} unavailable during [{s},{e}]")
        by_team[team].append((s, e, t))
    for team, iv in by_team.items():
        iv.sort()
        for (s1, e1, t1), (s2, e2, t2) in zip(iv, iv[1:]):
            if s2 < e1: v.append(f"overlap on {team}: {t1} and {t2}")
    for t, succs in inst["successors"].items():
        for u in succs:
            if t in sched and u in sched and sched[t][0] is not None and sched[u][0] is not None and sched[t][2] > sched[u][1]:
                v.append(f"precedence {t}->{u} violated")
    for g in inst["same_allocation"]:
        assigned = {sched[t][0] for t in g if t in sched and sched[t][0] is not None}
        if len(assigned) > 1: v.append(f"same_allocation group split across {sorted(assigned)}")
    return sorted(set(v))

def objectives(inst, sched):
    """(teams used, max-min worked time among used teams) for a feasible schedule."""
    work = defaultdict(int)
    for t, (team, s, e) in sched.items():
        if team is not None: work[team] += e - s
    return len(work), (max(work.values()) - min(work.values()) if work else 0)
