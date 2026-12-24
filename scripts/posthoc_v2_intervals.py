"""Post hoc (not pre-specified) interval estimates from the EXISTING logs of experiments 1-3.
No solver is run. Instance-level percentile bootstrap (10,000 resamples, seed 20261222) of the
median per-instance relative difference (arm - A)/A, plus a per-instance appendix table for exp. 1.
Usage: python scripts/posthoc_v2_intervals.py <out_dir>"""
import json, sys, pathlib, statistics as st
import numpy as np

root = pathlib.Path(__file__).resolve().parents[1]
hc = root / "results/ar11/hc"
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(20261222)
B = 10_000


def load(p, keep=lambda r: True):
    return [r for r in map(json.loads, p.open(encoding="utf-8")) if keep(r)]


def per_inst(rows, arm):
    d = {}
    for r in rows:
        if r["arm"] == arm and r.get("objective") is not None:
            d.setdefault(r["id"], []).append(r["objective"])
    return {i: st.median(v) for i, v in d.items()}


def compare(rows, ref, arm):
    a, b = per_inst(rows, ref), per_inst(rows, arm)
    ids = sorted(set(a) & set(b))
    rel = np.array([(b[i] - a[i]) / a[i] for i in ids])
    boots = np.median(rel[rng.integers(0, len(rel), (B, len(rel)))], axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(n=len(ids), worse=int((rel > 0).sum()), better=int((rel < 0).sum()),
                med=float(np.median(rel)), lo=float(lo), hi=float(hi), ids=ids, a=a, b=b)


e1 = load(hc / "nurse_certified_lb.jsonl")
e2 = load(hc / "nurse_v2.jsonl", lambda r: r.get("block") == "main" and r.get("budget_s") == 30)
e3 = load(hc / "nurse_v3.jsonl")
res = {
    "Exp. 1, certified (B)": compare(e1, "A_plain", "B_certLB"),
    "Exp. 2, certified (0.2)": compare(e2, "A", "B02"),
    "Exp. 3, certified (Bp)": compare(e3, "A", "Bp"),
}
# over-budget runs (wall time > 1.05 x budget) per experiment, all arms
ob = {}
for name, rows, T in [("Exp. 1", e1, 30.0), ("Exp. 2 (30 s)", e2, 30.0), ("Exp. 3", e3, 30.0)]:
    w = [r["wall_s"] for r in rows]
    ob[name] = dict(runs=len(w), over=sum(x > 1.05 * T for x in w), max=max(w))

pct = lambda x: f"{100 * x:+.1f}\\%"
lines = [r"\begin{table}[t]",
         r"\caption{Post hoc instance-level bootstrap of the median relative penalty difference of the certified arm against plain CP-SAT (A), 30~s. Percentile 95\% intervals, 10{,}000 resamples of instances. Not part of the declared protocols.}",
         r"\label{tab:boot}", r"\centering", r"\setlength{\tabcolsep}{4pt}",
         r"\begin{tabular}{lccc}", r"\hline", r"Comparison & $n$ & Median diff. & 95\% interval\\", r"\hline"]
for k, v in res.items():
    lines.append(f"{k} & {v['n']} & ${pct(v['med'])}$ & $[{pct(v['lo'])},\\ {pct(v['hi'])}]$\\\\")
lines += [r"\hline", r"\end{tabular}", r"\end{table}"]
(out / "tab_boot.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

v = res["Exp. 1, certified (B)"]
bk = {r["id"]: r["best_known"] for r in e1}
cert = {}
for r in e1:
    if r["arm"] == "B_certLB" and r.get("certified"):
        cert[r["id"]] = cert.get(r["id"], 0) + 1
t = [r"\begin{table}[t]",
     r"\caption{Per-instance results of the first experiment (median validated penalty over 3 seeds, 30~s). Gap is relative to the best-known penalty; Cert.\ counts certified arm-B runs.}",
     r"\label{tab:perinst}", r"\centering", r"\setlength{\tabcolsep}{3pt}",
     r"\begin{tabular}{rrrrrrc}", r"\hline",
     r"Inst. & Best-known & A & B & Gap A & $(B-A)/A$ & Cert.\\", r"\hline"]
for i in v["ids"]:
    a, b = v["a"][i], v["b"][i]
    t.append(f"{i} & {bk[i]} & {a:g} & {b:g} & {100*(a-bk[i])/bk[i]:.1f}\\% & ${pct((b-a)/a)}$ & {cert.get(i,0)}\\\\")
t += [r"\hline", r"\end{tabular}", r"\end{table}"]
(out / "tab_perinst.tex").write_text("\n".join(t) + "\n", encoding="utf-8")

summary = {k: {kk: vv for kk, vv in x.items() if kk not in ("ids", "a", "b")} for k, x in res.items()}
summary["over_budget"] = ob
summary["note"] = "POST HOC, descriptive; seed 20261222; logs unchanged"
(out / "posthoc_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
print(json.dumps(summary, indent=1))
