"""Rebuild cross-panel gates including explicit retention tests."""
from statistics import mean, median
from fractions import Fraction as F
import json
from pathlib import Path
from shared_select import sc, prefer
from projection_select import HERE, tr


def get(file):
    return json.loads((HERE/(file+".json")).read_bytes())


def panel(method):
    lock = get("shared_"+method+"_lock")
    scores = get("shared_"+method+"_score")
    tr.require(scores.keys()==lock.keys() and len(scores)==8,"settings")
    rows = list(scores.values())
    checks = {}
    for key,r in scores.items():
        c = lock[key][method]
        part = min(c["grid"],key=prefer)
        tr.require(c["selected"]==part["i"] and len(c["grid"])==8 and
                   c["eligible"]==(prefer(part)[0]==0) and all(part["protect"][k]==r["anchor"][k]
                   for k in part["protect"]),"selection record")
        tr.require(r["total"]==r["c"]["rows"] and r["correct"]<=r["valid"]<=r["total"]
                   and r["correct"]<=r["masked_correct"] and r["trained_correct"]<=r["trained_valid"]
                   and r["trained_valid"]<=192,"counts")
        tr.require(abs(r["macro"]-mean(F(*pair) for pair in r["by_component"].values()))<1.e-12,
                   "component aggregation")
        checks[key] = dict(eligible=c["eligible"],transfer=r["transfer"]["changed"]*20<=329,
                           colon=r["colon"]["changed"]*20<=32,valid=r["valid"]*100>=99*r["total"])
    c_rows = sum(r["c"]["rows"]+sum(r[k]["c"]["rows"] for k in ("colon","anchor","transfer"))
                 for r in rows)
    changes = sum(r["c"]["raw_changed"]+sum(r[k]["c"]["first_changed"]
                  for k in ("colon","anchor","transfer")) for r in rows)
    maximum = max(max(r["c"]["maximum"],*(r[k]["c"]["maximum"] for k in ("colon","anchor","transfer")))
                  for r in rows)
    return dict(**{k:sum(r[k] for r in rows) for k in ("total","correct","valid","novel",
                "novel_correct","masked_correct","trained_valid","trained_correct")},
                **{k:mean(r[k] for r in rows) for k in ("macro","tools")},
                changes={k:sum(r[k]["changed"] for r in rows) for k in ("colon","anchor","transfer")},
                letters=sum(r["colon"]["new_letters"] for r in rows),
                kl=mean(r["transfer"]["kl"] for r in rows),
                nll_delta=mean(r["transfer"]["nll_delta"] for r in rows),
                passed={k:sum(v[k] for v in checks.values()) for k in next(iter(checks.values()))},
                c=dict(rows=c_rows,changed=changes,maximum=maximum)),checks,scores


def result():
    report = {}
    for k in sc.MENU:
        report[k],_,_ = panel(k)
    _,gates,s = panel("joint")
    bp = get("shared_all_bp_score")
    ref = get("projection_score")
    clock = get("shared_clock")
    for key, tests in gates.items():
        for name,other in (("bp",bp[key]),("ridge",ref[key]["ridge"])):
            for metric in ("macro","tools"):
                tests[name+"_"+metric] = s[key][metric] >= other[metric]
        tests["speed"] = clock[key]["inclusive"]>=1.2
    report["joint_gates"] = gates
    report["joint_pass"] = sum(all(v.values()) for v in gates.values())
    report["timing"] = dict(**{k:median(t[k] for t in clock.values()) for k in ("cached","inclusive")},
                            median_ms={k:median(t["median_ns"][k] for t in clock.values())/1.e6
                                       for k in ("joint","all_bp","shared")})
    return report


if __name__ == "__main__":
    print(json.dumps(result(),sort_keys=True,indent=2,allow_nan=False))
