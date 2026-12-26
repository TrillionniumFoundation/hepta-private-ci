"""Post-hoc constraints for every piecewise constant search strategy, without retuning the gate."""
from fractions import Fraction
import json
from pathlib import Path
import sys

from gepa_judge import Machine,book,check,digest,pair,read,summary,total,trace,valid
from gepa_regions import point
from gepa_search import SEEDS
from sense_prepare import HERE,dump,pin


def extract(r,weight):
    if weight==0:
        return r["zero"]
    matches = [x["result"] for x in r["parts"] if Fraction(*x["lower"])<weight and
               (x["upper"] is None or weight<=Fraction(*x["upper"]))]
    check(len(matches)==1,"partition")
    return matches[0]


def study(kernel,folder):
    source = folder/"regions.json"
    certificate = read("gepa_region_check.json")
    check(digest(source)==certificate["paths"],"checked menu")
    check(certificate["source"]==digest(HERE/"gepa_regions.py"),"source")
    paths = json.loads(source.read_bytes())
    b,_ = book("B",folder/"B.json")
    c,_ = book("C",folder/"C.json")
    previous = read("gepa_B.json")["groups"]
    device = Machine(kernel)
    results = {}
    try:
        for name,runs in paths.items():
            cuts = sorted({Fraction(*p["upper"]) for r in runs for p in r["parts"] if p["upper"]})
            check(len(runs)==len(SEEDS),"all seeds")
            saved = previous[name]
            parent = saved["parent"]
            check(summary(trace(b[name],"initial"))==parent,"B parent")
            original = [trace(c[name],x["installed"]) for x in saved["methods"]["current_best"]]
            variants = []
            for x in [Fraction(0),*cuts,cuts[-1]+1]:
                used,offered,changes,routes = [],[],[],[]
                for j,r in enumerate(runs):
                    record = extract(r,x)
                    key = record["rule"]
                    validate = summary(trace(b[name],key))
                    yes = valid(device,parent,validate)
                    select = key if yes else saved["initial"]
                    used.append(trace(c[name],select))
                    offered.append(trace(c[name],key))
                    changes.append(yes)
                    routes.append(record["route"])
                outcome = pair(used,original)
                variants.append(dict(right=None if x>cuts[-1] else point(x),adopted=sum(changes),
                    used=total(used),offered=total(offered),output_hash=pin(dump(used)),
                    route_hash=pin(dump(routes)),against_best={k:v for k,v in outcome.items() if k!="per_task"}))
            check(variants[0]["against_best"]["delta"]==0 and variants[0]["against_best"]["hits"]==0,
                  "zero weight")
            results[name] = dict(regions=variants,distinct_outputs=len({v["output_hash"] for v in variants}),
                best_gain=max(x["against_best"]["delta"] for x in variants),
                feasible=any(x["against_best"]["passed"] for x in variants))
    finally:
        device.close()
    return dict(groups=results,code={k:digest(HERE/k) for k in
                 ("gepa_region_report.py","gepa_regions.py","gepa_region_check.json",
                  "gepa_judge.py","gepa_B.json","gepa_input_C.json")})


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
