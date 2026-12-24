"""Independent validator for the Curtois/Qu nurse rostering benchmark (instances 1-24,
schedulingbenchmarks.org text format). Pure standard library. Hard constraints are
re-derived from the instance text; the objective is the weighted sum of violated
shift-on/off requests and under/over cover. Horizon starts on a Monday.

Boundary rule (min consecutive work / min consecutive days off at the horizon ends) is
an explicit option: `boundary="exempt"` ignores blocks touching either horizon end.
It was selected by calibrating against the published best-known solutions (see
results/ar11/hc/calibration.json), not taken from a formal specification.
"""
import re
from collections import defaultdict

def parse(text):
    sec, rows = None, defaultdict(list)
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        if ln.startswith("SECTION_"): sec = ln; continue
        rows[sec].append(ln.split(","))
    H = int(rows["SECTION_HORIZON"][0][0])
    shifts = {r[0]: {"len": int(r[1]), "forbid": set(filter(None, r[2].split("|"))) if len(r) > 2 else set()} for r in rows["SECTION_SHIFTS"]}
    staff = {}
    for r in rows["SECTION_STAFF"]:
        mx = {kv.split("=")[0]: int(kv.split("=")[1]) for kv in r[1].split("|")}
        staff[r[0]] = dict(max_shifts=mx, max_tot=int(r[2]), min_tot=int(r[3]), max_cons=int(r[4]), min_cons=int(r[5]), min_off=int(r[6]), max_wk=int(r[7]))
    off = defaultdict(set)
    for r in rows["SECTION_DAYS_OFF"]:
        for d in r[1:]: off[r[0]].add(int(d))
    on = [(r[0], int(r[1]), r[2], int(r[3])) for r in rows["SECTION_SHIFT_ON_REQUESTS"]]
    offr = [(r[0], int(r[1]), r[2], int(r[3])) for r in rows["SECTION_SHIFT_OFF_REQUESTS"]]
    cover = {(int(r[0]), r[1]): (int(r[2]), int(r[3]), int(r[4])) for r in rows["SECTION_COVER"]}
    return dict(H=H, shifts=shifts, staff=staff, off=off, on=on, offr=offr, cover=cover)

def parse_roster(xml_text):
    """Roster XML -> {employee: {day: shift}} (regex based, no XML library needed)."""
    out = {}
    for m in re.finditer(r'<Employee ID="([^"]+)">(.*?)</Employee>', xml_text, re.S):
        out.setdefault(m.group(1), {}).update({int(d): s for d, s in re.findall(r"<Day>\s*(\d+)\s*</Day>\s*<Shift>\s*([^<\s]+)\s*</Shift>", m.group(2))})
    return out

def _blocks(days_flag):
    b, i, n = [], 0, len(days_flag)
    while i < n:
        j = i
        while j < n and days_flag[j] == days_flag[i]: j += 1
        b.append((days_flag[i], i, j - i)); i = j
    return b

def validate(inst, roster, boundary="exempt"):
    """Return (violations, objective). A schedule is feasible iff violations == []."""
    H, v = inst["H"], []
    if set(roster) - set(inst["staff"]): v.append("unknown employee")
    for e, p in inst["staff"].items():
        r = roster.get(e, {})
        for d, s in r.items():
            if not 0 <= d < H: v.append(f"{e}: day {d} outside horizon")
            if s not in inst["shifts"]: v.append(f"{e}: unknown shift {s}")
            if d in inst["off"][e]: v.append(f"{e}: works on fixed day off {d}")
        for d, s in r.items():
            if (d + 1) in r and r[d + 1] in inst["shifts"].get(s, {"forbid": ()})["forbid"]: v.append(f"{e}: forbidden succession {s}->{r[d+1]} on day {d}")
        cnt = defaultdict(int)
        for s in r.values(): cnt[s] += 1
        for s, c in cnt.items():
            if c > p["max_shifts"].get(s, 10**9): v.append(f"{e}: too many {s} shifts")
        tot = sum(inst["shifts"][s]["len"] for s in r.values() if s in inst["shifts"])
        if tot > p["max_tot"]: v.append(f"{e}: total minutes above max")
        if tot < p["min_tot"]: v.append(f"{e}: total minutes below min")
        flag = [d in r for d in range(H)]
        for work, start, ln in _blocks(flag):
            touches = start == 0 or start + ln == H
            if work and ln > p["max_cons"]: v.append(f"{e}: >{p['max_cons']} consecutive shifts")
            if work and ln < p["min_cons"] and not (boundary == "exempt" and touches): v.append(f"{e}: work block shorter than min at day {start}")
            if (not work) and ln < p["min_off"] and not (boundary == "exempt" and touches): v.append(f"{e}: days-off block shorter than min at day {start}")
        wk = sum(1 for w in range(H // 7 + 1) if any(w * 7 + k in r for k in (5, 6) if w * 7 + k < H))
        if wk > p["max_wk"]: v.append(f"{e}: too many weekends")
    obj = 0
    for e, d, s, w in inst["on"]:
        if roster.get(e, {}).get(d) != s: obj += w
    for e, d, s, w in inst["offr"]:
        if roster.get(e, {}).get(d) == s: obj += w
    for (d, s), (req, wu, wo) in inst["cover"].items():
        c = sum(1 for e in inst["staff"] if roster.get(e, {}).get(d) == s)
        obj += wu * (req - c) if c < req else wo * (c - req)
    return sorted(set(v)), obj

def roster_conflicts(xml_text):
    """Remediation (S2): list employee-days assigned two different shifts in a roster XML.
    parse_roster merges duplicate assignments silently, which would hide a double-booked day.
    Identical repeated assignments (duplicate <Employee> blocks) are not conflicts."""
    seen, bad = {}, []
    for m in re.finditer(r'<Employee ID="([^"]+)">(.*?)</Employee>', xml_text, re.S):
        for d, s in re.findall(r"<Day>\s*(\d+)\s*</Day>\s*<Shift>\s*([^<\s]+)\s*</Shift>", m.group(2)):
            k = (m.group(1), int(d))
            if k in seen and seen[k] != s: bad.append(f"{k[0]}: day {k[1]} assigned both {seen[k]} and {s}")
            seen.setdefault(k, s)
    return sorted(set(bad))
