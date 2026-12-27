"""Create and seal all C positions from the roster and validated prior only."""
from collections import defaultdict,Counter
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import recorded
from grow_reserve import online
from grow_stage import delta,encoded,features,present,start
from hour_numeric import Kernel
from metro_fit import MENU,POLICIES,fit,risk,write
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def allocate(points,groups,limits):
    out = set()
    for k,rows in groups.items():
        ordered = sorted(rows,key=lambda key:(-points[key],key))
        out.update(ordered[:limits[k]])
    return out


def predictions(batch,info,model,trees,api):
    timer = {}
    then = start()
    old,levels,ranks,seq = risk(batch,model,api)
    capacities = Counter(s[:10] for k,s in old)
    city,local = defaultdict(list),defaultdict(list)
    for k,s in ranks:
        city[s[:10]].append((k,s))
        local[k,s[:10]].append((k,s))
    fourth = {k:len(rows)//4 for k,rows in local.items()}
    timer["shared"] = delta(then)
    actions = dict(old=old)
    for k in MENU:
        then = start()
        actions[k] = online(seq,levels,*POLICIES[k])
        timer[k] = delta(then)
    search = info["years"]
    for initial in ("M8","R"):
        then = start()
        actions["E_"+initial] = {z for z in ranks if z in actions[
            search[z[0][-4:]]["search"][initial]["policy"]]}
        timer["E_"+initial] = delta(then)
    then = start()
    x,a,w = {},{},{}
    for k,rows in sorted(batch.items()):
        x.update({(k,s):v for s,v in rows})
        known = present(rows,model[2][k]["cut"],api)
        a.update({(k,s):r for day in known for s,state,r,dev in day})
        w[k] = known
    check(x.keys()==a.keys()==ranks.keys())
    timer["cache"] = delta(then)
    then = start()
    actions["X"] = allocate(x,city,capacities)
    timer["X"] = delta(then)
    then = start()
    forecast = {}
    for k,rows in sorted(batch.items()):
        y = encoded(trees[k],features(w[k],rows))
        forecast.update({(k,s):v for (s,_),v in zip(rows,y,strict=True)})
    actions["boost"] = allocate(forecast,city,capacities)
    timer["boost"] = delta(then)
    for k,scores in (("X",x),("A16",a),("M8",ranks),("boost",forecast)):
        then = start()
        actions["q_"+k] = allocate(scores,local,fourth)
        timer["q_"+k] = delta(then)
    for k,mask in actions.items():
        if k.startswith("q_"):
            check(Counter((site,s[:10]) for site,s in mask)==Counter(fourth))
        else:
            check(Counter(s[:10] for site,s in mask)==capacities)
    plans = {key:{name:[i for i,(s,_) in enumerate(rows) if (key,s) in mask]
                  for name,mask in actions.items()} for key,rows in sorted(batch.items())}
    teacher = digest(wire(sorted(forecast.items())))
    return dict(positions=plans,days=len(city),teacher=teacher,allocated=len(old),
                native=dict(api.calls),stage=digest(wire(info))),timer


def run(source,visible,native,gepa,out,times):
    public = json.loads(visible.read_bytes())
    req = public["requests"]
    check(set(public)=={"requests"} and req and all(type(t)==str and type(x)==int
          for rows in req.values() for t,x in rows))
    api = Kernel(native)
    try:
        with threadpool_limits(limits=1):
            info,model,trees,prep = fit(source,api,engine(gepa))
            check(wire(info)==wire(recorded("metro_fitted.json")) and set(req)<=set(info["sites"]))
            answer,allocation = predictions(req,info,model,trees,api)
        answer["roster"] = digest(wire(public))
        write(out,answer)
        write(times,dict(rebuild=prep,action=allocation))
        print(digest(wire(answer)))
    finally:
        api.close()


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
