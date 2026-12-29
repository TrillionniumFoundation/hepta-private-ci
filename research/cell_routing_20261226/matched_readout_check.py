"""Recompute group results from all mask errors and all paired clocks."""
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent
SIZES = (16,64,256)
SEEDS = (2801,2802,2803)
METHODS = ("zero","length","no_length","pair","linear","edit","reverse","composed")


def require(ok):
    if not ok:
        raise ValueError("inconsistent matched readout record")


def summary(r):
    require(r["source"]==sha256((ROOT/"matched_readout.py").read_bytes()).hexdigest())
    require(r["plan"]=="5940b72f997559f6e504a053b4cd88d3aba1624c" and
            r["active"] is False and r["settlement"] is False)
    a,b,c = r["meta"]
    require([m["count"] for m in (a,b,c)]==[256,128,128])
    require(all(sum(k["scenarios"].values())==k["count"] for k in (a,b,c)))
    require(set(a["scenarios"])==set(b["scenarios"]) and not set(b["scenarios"])&c["scenarios"].keys())
    require(set(c["scenarios"])=={"calendar","music","transport","weather"})
    rows = r["runs"]
    require([(v["n"],v["seed"]) for v in rows]==[(n,s) for n in SIZES for s in SEEDS])
    timing = {}
    required = []
    differences = {k:[] for k in ["weight","pred","objective","dev","qr_weight","qr_objective"]}
    for row in rows:
        fit = row["fit"]
        w,v = fit["direct"],fit["reverse"]
        require(w["limit"]==v["limit"] and w["updates"]==1 and v["updates"]<=160)
        for opt in [w,v]:
            require(isfinite(opt["objective"]) and opt["objective"]>=0)
            require((opt["error"]<=opt["limit"])==opt["converged"])
            require(abs(opt["gradient"]-opt["error"])<=opt["limit"]/100)
        if not w["converged"] or not v["converged"]:
            required.append([row["n"],row["seed"]])
        require(fit["diff"]["objective"]==abs(w["objective"]-v["objective"]))
        for k,value in fit["diff"].items():
            differences[k].append(value)
        for step,g in (("full",4),("removed",3),("rejoined",4)):
            q = fit["qr"][step]
            require(q["rows"]==row["n"]*g and 0<=q["fit_error"]<1e-8 and
                    q["objective_error"]<1e-9 and q["residual"]>=0 and q["weight_error"]<1e-8)
            differences["qr_weight"].append(q["weight_error"])
            differences["qr_objective"].append(q["objective_error"])
        for times in fit["ns"].values():
            require(len(times)==6 and all(f+s+p==z and min(f,s,p)>0 for f,s,p,z in times))
        for m in row["dev"].values():
            require(m["cases"]==128 and m["mask_ids"]==list(range(1,15)))
            require(set(m["mse"])==set(METHODS))
            require(all(len(a)==14 and all(isfinite(b) and b>=0 for b in a) for a in m["mse"].values()))
            differences["dev"].append(m["max_prediction_delta"])
    group = []
    for n in SIZES:
        selected = [row for row in rows if row["n"]==n]
        usable = [v for v in selected if [n,v["seed"]] not in required]
        trials = [r["fit"]["ns"] for r in usable]
        if trials:
            def elapsed(method,k):
                return [pair[k]/10**6 for t in trials for pair in t[method]]
            def ratio(k):
                return [a/b for a,b in zip(elapsed("reverse",k),elapsed("direct",k),strict=True)]
            timing[n] = dict(pairs=6*len(usable),reverse_updates=[r["fit"]["reverse"]["updates"] for r in usable],
                             direct_ms=[median(elapsed("direct",k)) for k in [0,1,2,3]],
                             reverse_ms=[median(elapsed("reverse",k)) for k in [0,1,2,3]],
                             median_ratio=[median(ratio(k)) for k in [1,3]],
                             paired_faster=[sum(v>1 for v in ratio(k)) for k in [1,3]])
        for name in ("shared","excluded"):
            for count in (1,2,3):
                def values(row,k):
                    d = row["dev"][name]["mse"][k]
                    return [v for i,v in enumerate(d,1) if i.bit_count()==count]
                def trial(row,k):
                    return mean(values(row,k))
                def wins(a,b):
                    return sum(trial(row,a)<trial(row,b) for row in selected)
                for k in ("zero","linear","pair","length","no_length"):
                    require(len({tuple(values(row,k)) for row in selected})==1)
                if count==1:
                    require(all(abs(trial(row,"composed")-trial(row,"edit"))<1e-12 for row in selected))
                group.append(dict(n=n,split=name,visible=count,
                                  error={k:mean(trial(row,k) for row in selected) for k in METHODS},
                                  worst={k:max(max(values(row,k)) for row in selected) for k in METHODS},
                                  edit_over_zero=wins("edit","zero"),edit_over_pair=wins("edit","pair"),
                                  composed_over_pair=wins("composed","pair"),
                                  composed_over_edit=wins("composed","edit") if count>1 else None))
    return dict(groups=group,clocks=timing,nonconverged=required,
                max_errors={k:max(v) for k,v in differences.items()})


if __name__=="__main__":
    report = summary(json.loads((ROOT/"matched_readout.json").read_bytes()))
    print(json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False))
