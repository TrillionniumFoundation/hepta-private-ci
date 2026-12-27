"""Exact post-hoc upper bounds for all period paths and a stronger stationwise oracle."""
from itertools import product
import json

import numpy as np

from season_run import file
from season_market import check,ALL,POLICY
from season_summary import selection,compare,final


def audit(rows):
    names = [*ALL,*POLICY]
    n = sum(len(x["table"]) for x in rows)
    required = (n+1)//2
    out = {}
    domains = {
        "selectors":[sorted(set(r["choice"]["choices"].values())) for r in rows],
        "accepted":[r["choice"]["log"]["accepted"] for r in rows],
        "six":[list(range(6))]*len(rows),
        "full":[list(range(9))]*len(rows),
    }
    panel = []
    for row in rows:
        z = np.array(list(row["table"].values()),np.int64)
        check((z[:,:,2]==z[:,0:1,2]).all())
        c = z[:,[selection(row)[k] for k in names]]
        gains = c[:,None,:,1]-z[:,:,None,1]
        hits = z[:,:,None,0]-c[:,None,:,0]
        panel.append(np.stack([gains,hits,(gains>0).astype(np.int64)],axis=3))
    for scope,menu in domains.items():
        paths = np.array(list(product(*menu)),dtype=np.int32)
        totals = sum(item.sum(0)[ids] for ids,item in zip(paths.T,panel,strict=True))
        check(totals.shape==(len(paths),len(names),3))
        matches = (totals[:,:,0]>0)&(totals[:,:,1]>=0)&(totals[:,:,2]>=required)
        possible = matches.all(1)
        score = np.flatnonzero(possible)
        best = None
        if len(score):
            k = max(score,key=lambda i:tuple(totals[i].min(0)))
            best = paths[k].tolist()
        # A separate hindsight-best model may even be chosen at each station.
        # Each comparator and metric can use a different maximizer.
        loose = sum(p[:,m].max(1).sum(0) for p,m in zip(panel,menu,strict=True))
        ok = (loose[:,0]>0)&(loose[:,1]>=0)&(loose[:,2]>=required)
        if scope=="full":
            # The nine constant paths must match the independent outcome book.
            for k,model in enumerate(ALL):
                idx = np.flatnonzero((paths==k).all(1))
                check(len(idx)==1)
                for j,name in enumerate(names):
                    ref = compare(rows,model,name)
                    check(totals[idx[0],j].tolist()==[ref[x] for x in ("savings","hits","strict")])
        out[scope] = dict(paths=len(paths),pass_all=len(score),pass_counts=matches.sum(0).tolist(),
                          best=best,max_wins=totals[:,:,2].max(0).tolist(),
                          best_minimum=int(totals[:,:,2].min(1).max()),
                          station_bound=loose.tolist(),blocked_even_per_station=[k for k,o in zip(names,ok) if not o])
    return dict(names=names,stations=n,threshold=required,scope=out,constant_checks=len(names)*len(ALL),
                posthoc=True,additional_observations=0)


if __name__=="__main__":
    check(final()["counts_match"])
    print(json.dumps(audit([file(f"season_score_{i}") for i in range(5)]),indent=2,sort_keys=True))
