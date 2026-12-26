"""Swap household views and models under both training targets on the same observed weeks."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

from household_check import trees
from london_index import from_time
from memory_context import features
from quarter_bare import mapped
from retention_check import columns,raw_table
from weekly_frozen import infer,load
from weekly_swap import LOCK,select
from weekly_verify import HERE,base_bits,choose,cost,fingerprint,prices,read_json,require

PAIRS = ("GH","QJ")


def crossed(root,w,g,tables,record,kernel,terms,c):
    require(record["group"]==g,"group")
    design = {i:[] for i in (0,1)}
    given = []
    active = Counter()
    for h,col in enumerate(range(1+g,371,10)):
        p,cut = terms[col]
        visible = []
        names = record["gepa"],record["chosen"][h]
        different = names[0]!=names[1]
        for j in range(5):
            start = j*28
            x,y = c[col][start:start+28],c[col][start+28:start+56]
            ref = base_bits(x,cut)
            active["active" if 0<sum(ref)<28 else "forced"] += 1
            if sum(ref) in (0,28):
                active["full" if sum(ref) else "empty"] += 1
            v = features(x,visible,p,from_time(w).weekday())
            direct = columns(x,c[col][:start],p)
            for i,key in enumerate(names):
                require(np.array_equal(v[key],direct[key]),"weekly features")
                design[i].append(v[key])
            given.append((x,y,p,ref,different,h,j))
            visible.append(x)
    matrices = [np.vstack(design[k]) for k in (0,1)]
    # One row per household and week, five contiguous blocks for each household.
    predicted = {}
    for pair in PAIRS:
        for a,arm in enumerate(pair):
            path = root/(str(w)+arm)/f"group{g}"
            model,walk = load(path,record[arm],35),trees(path,record[arm])
            for b,matrix in enumerate(matrices):
                rank = infer("extra_direct",model,matrix).tolist()
                if a!=b:
                    # No previous service record for the crossed combination.
                    other = [row for block in np.split(matrix,5) for row in walk(block)]
                    require(rank==other,"independent traversal")
                else:
                    seen = [tables[arm][10*j+g]["rank"][h] for _,_,_,_,_,h,j in given]
                    require(rank==seen,"actual integer scores")
                predicted[pair,a,b] = rank
    totals = {}
    layers = {}
    for pair in PAIRS:
        data = {s:Counter() for s in ("00","01","10","11")}
        strata = {k:Counter() for k in ("same","switch")}
        digest = sha256()
        for t,(x,y,p,base,changed,h,j) in enumerate(given):
            out = {}
            for s,summary in data.items():
                a,b = map(int,s)
                scores = predicted[pair,a,b][t]
                bits,_ = select(kernel,scores,[0]*28,base)
                require(bits==choose(scores,base) and sum(bits)==sum(base),"purchase")
                if a==b:
                    require(bits==tables[pair[a]][10*j+g]["bits"][h],"actual actions")
                digest.update(bytes(bits))
                loss,hits = cost(x,y,p,bits)
                out[s] = (loss,hits,bits)
                summary.update(loss=loss,hits=hits,reads=sum(bits))
            if not changed:
                require(out["00"]==out["01"] and out["10"]==out["11"],"unchanged view")
            if sum(base) in (0,28):
                require(len({bytes(z[2]) for z in out.values()})==1,"forced")
            row = strata["switch" if changed else "same"]
            row.update(weeks=1,active=int(0<sum(base)<28),
                       changed=int(out["11"][2]!=out["00"][2]),
                       best_loss=min(s[0] for s in out.values()))
            for k,field in enumerate(["loss","hits"]):
                u,v,w0,z = [s[k] for s in out.values()]
                row.update({field+"_fit":w0-u,field+"_serve":v-u,field+"_joint":z-u,
                            field+"_interaction":z-v-w0+u,field+"_fit_twice":w0-u+z-v,
                            field+"_serve_twice":v-u+z-w0})
        totals[pair] = dict(scores=data,digest=digest.hexdigest())
        layers[pair] = strata
    return totals,layers,active


def audit(root,parts,weekly):
    args = read_json("hh_transfer_fits.json")
    result = read_json("hh_transfer_check.json")
    require(fingerprint(HERE/"hh_transfer_fits.json")==result["train"],"plan")
    totals = {k:{j:Counter() for j in ("00","01","10","11")} for k in PAIRS}
    effects = {k:{j:Counter() for j in ("same","switch")} for k in PAIRS}
    rows = []
    active = Counter()
    fds = []
    try:
        kernel = mapped(weekly,LOCK,"weekly",fds)["weekly_key"]
        for w in range(3):
            terms = prices(raw_table(parts,w,"A",140))
            c = raw_table(parts,w,"C",168)
            tables = {}
            for s in "GHQJ":
                path = root/f"{w}{s}.serve"/"actions"
                require(fingerprint(path)==result["waves"][w]["bills"][s]["actions"],"trace")
                tables[s] = [json.loads(v) for v in path.read_bytes().splitlines()]
            for g,item in enumerate(args[str(w)]["records"]):
                cases,layers,stats = crossed(root,w,g,tables,item,kernel,terms,c)
                active.update(stats)
                for pair in PAIRS:
                    for action,out in cases[pair]["scores"].items():
                        totals[pair][action].update(out)
                        if action[0]==action[1]:
                            require(out==result["rows"][10*w+g][pair[int(action[0])]],"factual score")
                    for label,values in layers[pair].items():
                        effects[pair][label].update(values)
                rows.append(dict(wave=w,group=g,cases=cases))
    finally:
        while fds:
            os.close(fds.pop())
    for pair in PAIRS:
        same,switch = [effects[pair][label] for label in ("same","switch")]
        require(same["weeks"]+switch["weeks"]==5550 and switch["weeks"]==5*501,"strata")
        for name in ("loss","hits"):
            require(same[name+"_serve_twice"]==same[name+"_interaction"]==0,"identical")
            for v in (same,switch):
                require(v[name+"_fit_twice"]+v[name+"_serve_twice"]==2*v[name+"_joint"],"decomposition")
            require(same[name+"_joint"]+switch[name+"_joint"]==
                    totals[pair]["11"][name]-totals[pair]["00"][name],"attribution")
    return dict(totals=totals,effects=effects,cases=rows,weekly=active,rank_calls=8*155400)


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
