"""Figures from real run logs only (no synthetic data). Output: latex_ar11/build/figures/*.pdf and *.png"""
import json, statistics as st, collections, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
root = pathlib.Path(__file__).resolve().parents[1]; out = root / "latex_ar11/build/figures"; out.mkdir(parents=True, exist_ok=True)
rd = lambda p: [json.loads(l) for l in (root / p).read_text(encoding="utf-8").splitlines() if l.strip()]
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
C = {"A": "#1b6ca8", "B": "#d1495b", "g": "#6b6b6b"}
# Fig 1: per-instance relative penalty difference of B vs A (seed-level range)
r = rd("results/ar11/hc/nurse_certified_lb.jsonl"); by = collections.defaultdict(lambda: collections.defaultdict(list))
for x in r: by[x["id"]][x["arm"]].append(x["objective"])
ids = sorted(by); med = {i: {a: st.median(by[i][a]) for a in by[i]} for i in ids}
rel = [100 * (med[i]["B_certLB"] - med[i]["A_plain"]) / med[i]["A_plain"] for i in ids]
fig, ax = plt.subplots(figsize=(3.5, 2.5))
ax.bar(range(len(ids)), rel, color=[C["B"] if v > 0 else C["A"] for v in rel], width=0.7)
ax.axhline(0, color="k", lw=0.6); ax.set_xticks(range(len(ids))); ax.set_xticklabels(ids, fontsize=6)
ax.set_xlabel("Nurse rostering instance"); ax.set_ylabel("Penalty of B relative to A (%)")
ax.text(0.02, 0.95, "above 0: certified scheme (B) worse", transform=ax.transAxes, va="top", fontsize=6.5, color=C["B"])
fig.tight_layout(); fig.savefig(out / "fig_ab_relative.pdf"); fig.savefig(out / "fig_ab_relative.png", dpi=200); plt.close(fig)
# Fig 2: gap of plain CP baseline (single run, 30 s) to best-known, log scale
b = [x for x in rd("results/ar11/hc/nurse_baseline.jsonl") if "objective" in x and x["best_known"]]
fig, ax = plt.subplots(figsize=(3.5, 2.5))
xs = [x["id"] for x in b]; gs = [x["gap_to_best_known_pct"] for x in b]
ax.bar([s for s, g in zip(xs, gs) if g > 0], [g for g in gs if g > 0], color=C["A"], width=0.7)
for s, g in zip(xs, gs):
    if g == 0: ax.annotate("0", (s, 0.03), ha="center", fontsize=6.5, color=C["g"])
ax.set_xticks(xs)
ax.set_yscale("log"); ax.set_ylim(0.02, 6000); ax.set_xlabel("Nurse rostering instance"); ax.set_ylabel("Gap to best-known penalty (%, log)")
ax.tick_params(axis="x", labelsize=6); fig.tight_layout(); fig.savefig(out / "fig_baseline_gap.pdf"); fig.savefig(out / "fig_baseline_gap.png", dpi=200); plt.close(fig)
# Fig 3: aviation baseline, teams used vs number of tasks
a = [x for x in rd("results/ar11/aviation_baseline.jsonl") if x.get("solved")]
fig, ax = plt.subplots(figsize=(3.5, 2.5))
ax.scatter([x["n_tasks"] for x in a], [x["teams"] for x in a], s=14, color=C["A"])
ax.set_xlabel("Number of tasks"); ax.set_ylabel("Teams used (10 s per stage)"); fig.tight_layout()
fig.savefig(out / "fig_aviation_teams.pdf"); fig.savefig(out / "fig_aviation_teams.png", dpi=200); plt.close(fig)
print("ok", len(ids), len(b), len(a))
