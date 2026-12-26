"""Inspect calibration errors, independent costs and mixed-arm contrasts."""
import json
from pathlib import Path
from statistics import median

from .metric import METHODS,PRIMARY


HERE = Path(__file__).resolve().parent


def summarize(frozen,results,timing):
    keys = list(frozen["panels"])
    rotations = [item for k in keys for item in frozen["panels"][k]["roots"]]
    ts = timing["fit"]
    clocks = [(p["integer"],r) for p in ts["panels"].values() for r in p["roots"]]
    j = frozen["fields"].index("gap")
    e = frozen["fields"].index("minimum")
    names = ts["fields"]
    out = {}
    for name in METHODS:
        a = results["groups"][name]
        times = {t:median(v[name][i] for _,v in clocks)/1e6 for i,t in enumerate(names)}
        times.update(preparation=median(v for v,_ in clocks)/1e6,
                     initialization=median(v["setup"] for _,v in clocks)/1e6,
                     standalone=median(v+u["setup"]+u[name][names.index("search")] for v,u in clocks)/1e6)
        out[name] = dict(gap=median(r["variants"][name][j] for r in rotations),
                         minimum=min(r["variants"][name][e] for r in rotations),
                         accepted=sum(r["variants"][name][0] for r in rotations),
                         ms=times,all=a["all_arms"],mix=a["mixtures"])
    mixed = {}
    for key,v in results["panels"].items():
        if not key.endswith("_pair"):
            continue
        diffs = [r[PRIMARY]["brier"]-r["full_half"]["brier"] for r in v["roots"]]
        drift = [abs(r[PRIMARY]["brier"]-v["center"]["brier"]) for r in v["roots"]]
        mixed[key] = dict(wins=sum(d<0 for d in diffs),worst=max(diffs),index=diffs.index(max(diffs)),
                          within=sum(d<=.001 for d in drift),largest=max(drift),owner=drift.index(max(drift)))
    for name in METHODS:
        fields = frozen["audit_fields"]
        d = [dict(zip(fields,frozen["diagnostics"][f"{key}_{i}_{name}"],strict=True))
             for key in keys for i in range(8)]
        out[name]["median"] = {k:median(row[k] for row in d) for k in fields}
        out[name]["count"] = {k:sum(row[k] for row in d) for k in fields[:2]}
    return dict(methods=out,mixed=mixed,fit_s=ts["total"]/1e9,score_s=timing["score"]/1e9)


if __name__=="__main__":
    data = [json.loads((HERE/name).read_text()) for name in ("frozen.json","results.json","timing.json")]
    print(json.dumps(summarize(*data),indent=1))
