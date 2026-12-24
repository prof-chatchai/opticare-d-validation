"""Analyse experiment v4 (A300, exploratory) against the 30 s plain arm of experiment 3 (same clock).
Reads logs only. Usage: python scripts/analyze_v4.py <out_dir>"""
import json, sys, pathlib, statistics as st

root = pathlib.Path(__file__).resolve().parents[1]
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
v4 = [json.loads(l) for l in (root / "results/ar11/hc4/nurse_v4.jsonl").open(encoding="utf-8")]
v3 = [json.loads(l) for l in (root / "results/ar11/hc/nurse_v3.jsonl").open(encoding="utf-8")]


def med(rows, arm=None):
    d = {}
    for r in rows:
        if (arm is None or r["arm"] == arm) and r.get("objective") is not None:
            d.setdefault(r["id"], []).append(r["objective"])
    return {i: st.median(v) for i, v in d.items()}


m300, m30 = med(v4), med(v3, "A")
bk = {r["id"]: r["best_known"] for r in v4}
viol = sum(r.get("violations", 0) or 0 for r in v4)
missing = sorted({r["id"] for r in v4 if r.get("objective") is None})
over = max(r["wall_s"] for r in v4)
rows = []
for i in sorted(bk):
    a30 = m30.get(i); a300 = m300.get(i)
    g = lambda x: "--" if x is None else f"{100 * (x - bk[i]) / bk[i]:.1f}\\%"
    rows.append(f"{i} & {bk[i]} & {g(a30)} & {g(a300)}\\\\")
imp = [(m30[i] - m300[i]) / m30[i] for i in m300 if i in m30]
summary = dict(runs=len(v4), violations=viol, missing_instances=missing, max_wall=over,
               n_compared=len(imp), median_improvement_300_vs_30=st.median(imp) if imp else None,
               solved_19_24=[i for i in range(19, 25) if i in m300])
t = [r"\begin{table}[t]",
     r"\caption{Exploratory long-budget plain CP-SAT (300~s end-to-end, 3 seeds for instances 1--18, 1 seed for 19--24) against 30~s (third experiment, arm A): median gap to the best-known penalty. -- = no schedule.}",
     r"\label{tab:v4}", r"\centering", r"\setlength{\tabcolsep}{4pt}",
     r"\begin{tabular}{rrrr}", r"\hline", r"Inst. & Best-known & Gap 30~s & Gap 300~s\\", r"\hline",
     *rows, r"\hline", r"\end{tabular}", r"\end{table}"]
(out / "tab_v4.tex").write_text("\n".join(t) + "\n", encoding="utf-8")
(out / "v4_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
print(json.dumps(summary, indent=1))
