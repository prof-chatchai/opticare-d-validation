"""Hold-out check of the nurse-validator boundary rule (post hoc; no solver run).
The rule is one binary choice: 'exempt' (blocks touching a horizon end are not checked against the
minimum-length rules) vs 'strict'. For every best-known solution both rules are applied. Then, for
1,000 random 50/50 splits of the INSTANCES (solutions of one instance never cross the split), the rule
is chosen on the calibration half (the one that reproduces more solutions exactly with 0 hard
violations) and scored on the held-out half. Usage: python scripts/boundary_holdout.py <out.json>"""
import json, re, sys, random, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nurse_lib as L
from opticare.nurse_validator import parse, parse_roster, validate

sols = []
for n in L.S.namelist():
    m = re.search(r"XML/Instance(\d+)\.Solution\.(\d+)\.roster", n)
    if not m: continue
    i, pen = int(m.group(1)), int(m.group(2))
    inst = parse(L.I.read(f"instances1_24/Instance{i}.txt").decode())
    ros = parse_roster(L.S.read(n).decode(errors="replace"))
    ok = {}
    for rule in ("exempt", "strict"):
        v, o = validate(inst, ros, boundary=rule)
        ok[rule] = (len(v) == 0 and o == pen)
    sols.append({"instance": i, "published": pen, **ok})

insts = sorted({s["instance"] for s in sols})
rng = random.Random(20261223)
chosen, held = {"exempt": 0, "strict": 0}, []
for _ in range(1000):
    cal = set(rng.sample(insts, len(insts) // 2))
    score = {r: sum(s[r] for s in sols if s["instance"] in cal) for r in ("exempt", "strict")}
    r = max(score, key=lambda k: (score[k], k == "strict"))  # ties favour strict (conservative)
    chosen[r] += 1
    test = [s for s in sols if s["instance"] not in cal]
    held.append(sum(s[r] for s in test) / len(test))
res = {"solutions": len(sols), "instances": len(insts),
       "exempt_reproduced": sum(s["exempt"] for s in sols), "strict_reproduced": sum(s["strict"] for s in sols),
       "strict_failing_instances": sorted({s["instance"] for s in sols if not s["strict"]}),
       "splits": 1000, "rule_chosen": chosen, "heldout_agreement_min": min(held),
       "heldout_agreement_mean": sum(held) / len(held), "note": "POST HOC; seed 20261223"}
pathlib.Path(sys.argv[1]).write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))
