"""Fit the registered comparison programs using only New York A and B."""
from collections import Counter,defaultdict
from bisect import bisect_right
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import amount,decision,recorded
from grow_learn import threshold
from grow_pool import original
from grow_reserve import online,points,priority
from grow_stage import PARAMS,boost,delta,sklearn_version,start
from hour_numeric import Kernel,PIN
from hour_search import NAMES,optimize
from hour_source import sample
from metro_source import SITES,YEARS,parse
from retention_search import IMAGE,engine
from scale_audit import check
from settle_split_check import digest


MENU = ("M8","reserve","R","T","percentile","local")
POLICIES = dict(M8=(0,0,0),reserve=(3,0,0),R=(3,900000,4),T=(0,900000,1),
                percentile=(0,0,"percentile"),local=(4,0,0))
FILES = ["metro_source.py","metro_fit.py","metro_apply.py","metro_grade.py","grow_reserve.py",
         "grow_pool.py","hour_search.py","hour_numeric.py","grow_stage.py","grow_temporal.py",
         "grow_learn.py","fremont_reference.py"]


def inputs(folder,reference,key,part):
    s,year = key.split("_")
    name = key+part
    path = folder/(name+".csv")
    check(path.is_file() and not path.is_symlink())
    grid,raw,meta = parse(path.read_bytes(),s,int(year),part)
    check(meta==reference[name])
    flat = sorted(row for group in grid for row in group)
    return sample(grid,part),[[t,x] for t,x,_ in flat],[amount(row) for row in flat],raw


def prior(folder,api):
    ref = recorded("metro_ab.json")
    check(len(ref)==100 and {p.name for p in folder.iterdir()}=={n+".csv" for n in ref})
    train,data,flags,library,missing = {},{},{},{},{}
    for y in YEARS:
        for site in SITES:
            key = f"{site}_{y}"
            a = inputs(folder,ref,key,"A")[0]
            b,requests,errors,_ = inputs(folder,ref,key,"B")
            reasons = [k for k,v in (("A",a),("B",b)) if v is None]
            if len({t[:10] for t,x in requests})<10:
                reasons.append("dates")
            if reasons:
                missing[key] = reasons
                continue
            flags[key] = [decision(aa,bb)[0]["selected"] for aa,bb in zip(a,b,strict=True)]
            library[key] = sorted(points(requests,api).values())
            train[key] = dict(cut=threshold(requests))
            data[key] = requests,dict(zip([s for s,x in requests],errors,strict=True))
    check(len(train)+len(missing)==50)
    return (flags,library,train),data,missing


def risk(data,model,api):
    flags,library,train = model
    levels,ranks = {},{}
    for k,items in sorted(data.items()):
        values = library[k]
        for s,v in points(items,api).items():
            ranks[k,s] = v
            levels[k,s] = bisect_right(values,v)*1000000//len(values)
    old = {z for z in ranks if original(z,flags)}
    seq = priority(ranks,levels,old)
    return old,levels,ranks,seq


def batch(years):
    target = sorted({t[:10] for k,t in years})
    parts = {d:j for j in range(10) for d in target[len(target)*j//10:len(target)*(j+1)//10]}
    out = [[] for _ in range(10)]
    for z in sorted(years):
        out[parts[z[1][:10]]].append(z)
    check(min(map(len,out))>0)
    return out


def search(y,data,model,api,lib):
    actual = {k:v for k,v in data.items() if k.endswith("_"+str(y))}
    if not actual:
        return None,{}
    started = start()
    old,levels,ranks,seq = risk({k:v[0] for k,v in actual.items()},model,api)
    sets = batch(ranks)
    costs = {k:v[1] for k,v in actual.items()}
    masks = {k:online(seq,levels,*POLICIES[k]) for k in MENU}
    capacity = Counter(t[:10] for k,t in old)
    check(all(Counter(t[:10] for k,t in p)==capacity for p in masks.values()))
    times = dict(features_and_actions=delta(started))
    def evaluate(label,j):
        mask = masks[MENU[NAMES.index(label)]]
        return sum(20 if (k,t) in mask else costs[k][t] for k,t in sets[j])
    study = {}
    for begin in ("M8","R"):
        r,times[begin] = optimize(lib,y,NAMES[MENU.index(begin)],evaluate)
        r["policy"] = MENU[NAMES.index(r["best"])]
        r["ranked"] = sum(len(sets[j]) for label,ids in r["call_order"] for j in ids)
        r["reads"] = sum(sum(z in old for z in sets[j]) for label,ids in r["call_order"] for j in ids)
        study[begin] = r
    scores = [[evaluate(v,i) for i in range(10)] for v in NAMES]
    return dict(search=study,loss=scores,caps=[sum(z in old for z in rows) for rows in sets],
                mask={k:digest(wire(sorted(v))) for k,v in masks.items()},parts=list(map(len,sets))),times


def fit(folder,api,lib):
    a = start()
    model,data,missing = prior(folder,api)
    timer = dict(inputs=delta(a))
    flags,library,train = model
    start_at = start()
    trees,train_outputs = boost(train,data,api)
    timer["boost"] = delta(start_at)
    history,clocks = {},{}
    for y in YEARS:
        history[str(y)],clocks[str(y)] = search(y,data,model,api,lib)
    timer["search"] = clocks
    summaries = {k:dict(flags=v,cut=train[k]["cut"],count=len(library[k]),
                        quantiles=digest(wire(library[k])),tree=train_outputs[k]) for k,v in flags.items()}
    version = {name:digest((Path(__file__).resolve().parent/name).read_bytes()) for name in FILES}
    info = dict(sites=summaries,missing=missing,years=history,menu=MENU,policy=POLICIES,
                calls=dict(api.calls),code=version,gepa=IMAGE,hour=PIN,sklearn=sklearn_version,params=PARAMS,
                source=digest(wire(recorded("metro_ab.json"))))
    return info,model,trees,timer


def write(path,data):
    with Path(path).open("xb") as f:
        f.write(wire(data))


if __name__=="__main__":
    folder,image,gepa,wall = map(Path,sys.argv[1:])
    api = Kernel(image)
    try:
        with threadpool_limits(limits=1):
            info,model,trees,timing = fit(folder,api,engine(gepa))
        write(wall,timing)
        sys.stdout.buffer.write(wire(info))
    finally:
        api.close()
