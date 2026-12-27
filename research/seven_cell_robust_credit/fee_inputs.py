"""Derive conservative fixed-point gain bounds directly from the public rational endpoints."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from guard_cost import AREA,FIELDS,GUARDS,HERE,NEW,read,report,require,tree

SCALE = 10**12


def inputs(repo):
    current = report(repo)
    require(current==json.loads((HERE/"guard_cost.json").read_bytes()))
    b,seal = tree(repo,NEW)
    source = AREA+"model_fosd/audit/observed/fresh_fosd_holdout_v1/EMPIRICAL_POOLED_ENCLOSURES.json"
    data = json.loads(read(repo,b[source.encode()][1]))
    rows = []
    for item in data["differences"]:
        a = item["candidate"]
        if item["parent"]!="e6" or a not in GUARDS:
            continue
        endpoints = [F(item["improvement_intervals"][k][0]) for k in FIELDS]
        require(min(endpoints)>0 and item["empirical_joint_pass"])
        lower = [int(v*SCALE) for v in endpoints]
        require(all(F(u,SCALE)<=v<F(u+1,SCALE) for u,v in zip(lower,endpoints,strict=True)))
        rows.append([a,item["law"],item["cohort"],*lower])
    require(len(rows)==12)
    return dict(commit=NEW,manifest=seal,scale=SCALE,fields=FIELDS,rows=sorted(rows))


if __name__=="__main__":
    print(json.dumps(inputs(Path(sys.argv[1])),sort_keys=True,indent=2))
