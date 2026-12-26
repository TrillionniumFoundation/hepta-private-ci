"""Counterfactual feature routing and re-fit checks on the disclosed London cohort."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

import numpy as np

from coverage_check import raw_table
from household_check import trees
from memory_context import features
from quarter_bare import mapped
from retention_check import columns
from weekly_frozen import infer,load
from weekly_swap import LOCK,select
from weekly_verify import HERE,base_bits,choose,cost,fingerprint,prices,read_json,require

CELLS = ("GG","GH","HG","HH")


def cross(parts,root,wave,group,prices,c,record,key):
    g = record["group"]
    require(group==g,"group")
    base = [record["gepa"]]*37
    alt = record["chosen"]
    actors = {}
    for arm in "GH":
        image = root/f"{wave}{arm}"/f"group{g}"
        actors[arm] = load(image,record[arm],35),trees(image,record[arm])
    cache = {}
    totals = {k:Counter() for k in CELLS}
    strata = {k:Counter() for k in ("changed","unchanged")}
    oracle = Counter()
    for w in range(5):
        design = {"G":[],"H":[]}
        given = []
        for h,col in enumerate(range(g+1,371,10)):
            p,cut = prices[col]
            begin = 28*w
            x,y = c[col][begin:begin+28],c[col][begin+28:begin+56]
            old = cache.setdefault(col,[])
            views = features(x,old,p,3)
            independent = columns(x,c[col][:begin],p)
            for name,v in [("G",base[h]),("H",alt[h])]:
                require(np.array_equal(views[v],independent[v]),"view")
                design[name].append(views[v])
            old.append(x)
            given.append((x,y,p,base_bits(x,cut)))
        score = {}
        for name in CELLS:
            forest,direct = actors[name[0]]
            data = np.vstack(design[name[1]])
            v = infer("extra_direct",forest,data).tolist()
            require(v==direct(data),"routing score")
            score[name] = v
        for h,(x,y,p,b) in enumerate(given):
            outcome = {}
            for name in CELLS:
                bits,_ = select(key,score[name][h],[0]*28,b)
                require(bits==choose(score[name][h],b) and sum(bits)==sum(b),"action")
                loss,hits = cost(x,y,p,bits)
                totals[name].update(loss=loss,hits=hits,reads=sum(bits))
                outcome[name] = loss,hits,bits
            changed = base[h]!=alt[h]
            if not changed:
                require(outcome["GG"]==outcome["GH"] and outcome["HH"]==outcome["HG"],"no input change")
            category = strata["changed" if changed else "unchanged"]
            choices = len({bytes(v[2]) for v in outcome.values()})
            values = [outcome[k][0] for k in CELLS]
            if sum(b) in (0,28):
                require(choices==1,"fixed quota")
            category.update(weeks=1,full=int(sum(b)==28),empty=int(sum(b)==0),distinct=int(choices>1),
                            fitted=values[2]-values[0],served=values[1]-values[0],
                            both=values[3]-values[0],interaction=values[0]-values[1]-values[2]+values[3])
            oracle.update(per_week=min(values),any_difference=int(choices>1))
    return totals,strata,oracle


def review(root,parts,native):
    fits = read_json("household_fits.json")
    report = read_json("household_check.json")
    require(fingerprint(HERE/"household_fits.json")==report["freeze"],"pinned")
    sums = {k:Counter() for k in CELLS}
    classes = {k:Counter() for k in ("changed","unchanged")}
    cases = []
    limits = Counter()
    handles = []
    try:
        kernel = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        for w in range(3):
            terms = prices(raw_table(parts,w,"A",140))
            c = raw_table(parts,w,"C",168)
            known = report["waves"][w]
            old = read_json(f"coverage_results{w}.json")["groups"]
            for g,record in enumerate(fits[str(w)]["records"]):
                totals,layers,bounds = cross(parts,root,w,g,terms,c,record,kernel)
                require(totals["GG"]==known["G"][g] and totals["HH"]==known["H"][g],"factual result")
                for k in sums:
                    sums[k].update(totals[k])
                for k in layers:
                    classes[k].update(layers[k])
                lower = min(v["loss"] for v in totals.values())
                limits.update(group=lower,**bounds)
                for k in ("G","S","flat","slow"):
                    limits[k] += lower<old[g][k]["loss"]
                cases.append(dict(wave=w,group=g,totals=totals,week_oracle=bounds["per_week"]))
    finally:
        while handles:
            os.close(handles.pop())
    x,y,z,t = [sums[k]["loss"] for k in CELLS]
    require(sum(k["both"] for k in classes.values())==t-x and
            sum(k["interaction"] for k in classes.values())==t-y-z+x,"sum")
    require(limits["per_week"]<=limits["group"]<=min(x,y,z,t),"oracle")
    return dict(cases=cases,totals=sums,strata=classes,limits=limits,rank_calls=4*155400,
                effects=dict(train=z-x,serve=y-x,joint=t-x,interaction=t-y-z+x,
                             train_twice=z-x+t-y,serve_twice=y-x+t-z))


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
