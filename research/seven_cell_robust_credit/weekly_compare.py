"""Compare feature and target variants at the same query quota on past cohorts."""
from collections import Counter,defaultdict
from datetime import date,timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np

from meter_source import check,sample
from quarter_bare import mapped
from weekly_data import build,windows
from weekly_dev import score
from weekly_enrich import NAMES,both,fitted,matrix,values
from weekly_swap import LOCK,select


def run(folder,g,fn):
    first = date(2012,1,1)+timedelta(days=105*g)
    groups = [sample(folder,g,q) for q in ("A","B")]
    x,y,models = build(groups,first)
    design = both(groups,models,first)
    check(np.array_equal(x,design[:,:21]),"feature identity")
    start = first+timedelta(days=70)
    later = sample(folder,g,"C")
    queries = matrix(later,models,start)
    totals = defaultdict(Counter)
    tape = sha256()
    cases = []
    for col,incoming in later.items():
        h,p = models[col]["shared"]["cut"],models[col]["p"]
        for old,new in windows(incoming,start):
            baseline = [int(x>h) for x in old]
            previous,hits = score(old,new,p,baseline)
            totals["parent"].update(loss=previous,reads=sum(baseline),hits=hits)
            cases.append((old,new,p,baseline,previous))
    for name in NAMES:
        reg = fitted(name,design,y,32150+g)
        proposals = values(name,reg,queries)
        for (old,new,p,base,previous),row in zip(cases,proposals,strict=True):
            action,_ = select(fn,row.tolist(),[0]*28,base)
            check(sum(base)==sum(action),"fixed charge")
            cost,hits = score(old,new,p,action)
            tape.update(bytes(action))
            totals[name].update(loss=cost,hits=hits,reads=sum(action),
                                swaps=sum(a>b for a,b in zip(action,base,strict=True)),
                                better=int(cost<previous),worse=int(cost>previous))
    return dict(g=g,results=totals,actions=tape.hexdigest())


def assess(folder,native):
    owned = []
    try:
        fn = mapped(native,LOCK,"weekly",owned)["weekly_key"]
        trials = []
        totals = defaultdict(Counter)
        for g in range(10):
            result = run(folder,g,fn)
            for a,b in result["results"].items():
                totals[a].update(b)
            trials.append(result)
        return dict(trials=trials,totals=totals,calls=len(NAMES)*51800)
    finally:
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    print(json.dumps(assess(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
