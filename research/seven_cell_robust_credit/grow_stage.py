"""A stage can be regenerated using its own A and B files and previously released results."""
from pathlib import Path
import sys
from time import perf_counter_ns as wall,process_time_ns as cpu

import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from deferred_check import wire
from fremont_reference import recorded
from grow_learn import batch
from grow_numeric import Machine,PIN as GROW
from grow_temporal import VERSION,panel,present,synthesize
from hour_numeric import Kernel,PIN as CACHE
from hour_search import history
from hour_source import panel as stations,tag
from retention_search import IMAGE
from scale_audit import check
from settle_split_check import digest


PATHS = ("H","E","B")
CONTROLS = ("parent","local_E")
FILES = ("grow_stage.py","grow_temporal.py","grow_learn.py","grow_rank.py","grow_numeric.py",
         "grow_search.py","hour_search.py","hour_source.py","hour_numeric.py")
PARAMS = dict(loss="squared_error",learning_rate=0.1,max_iter=32,max_leaf_nodes=7,
              min_samples_leaf=32,l2_regularization=1.0,early_stopping=False,random_state=0)


def incoming(index):
    check(index in range(6))
    if index==0:
        return {k:[] for k in PATHS+CONTROLS},None
    prior = recorded(f"grow_release{index-1}.json")
    source = recorded(f"grow_stage{index-1}.json")
    check(prior["stage"]==digest(wire(source)) and source["index"]==index-1)
    before = source["paths"]
    def program(which,position):
        return before[which]["candidates"][position]["program"]
    follow = prior["selection"]
    new = dict(H=program("H",follow["H"]["H"]),E=program("E",follow["E"]["E"]),
               B=program("B",1),parent=program("H",0),local_E=program("H",follow["H"]["E"]))
    check(all(len(v)<=index for v in new.values()))
    return new,digest(wire(prior))


def inputs(folder,index,base):
    ref = recorded("hour_ab_source.json")
    book = recorded(f"hour_search{index}.json")["sites"]
    train,prior,missing,raw = {},{},{},{}
    for site,year in stations(index):
        key = tag(site,year,"")
        sample,reasons = history(folder,ref,site,year)
        if reasons:
            check(book[key]==dict(missing=reasons))
            missing[key] = reasons
            continue
        flags,req,truth = sample
        check(flags==book[key]["flags"])
        prior[key] = dict(flags=flags,choice={s:v["best"] for s,v in book[key]["search"].items()})
        raw[key] = req,truth
        train[key] = panel(req,truth,base)
    check(train and sorted(book)==sorted([*train,*missing]))
    return train,prior,missing,raw


def features(days,requests):
    known = dict(requests)
    stamps = [s for rows in days for s,state,r,dev in rows]
    check(sorted(known)==stamps)
    values = [[known[s],r/4096,dev/4096,*[(state>>i)&1 for i in range(10)]]
              for rows in days for s,state,r,dev in rows]
    return np.array(values,dtype=np.float64)


def encoded(model,x):
    y = model.predict(x)
    check(np.isfinite(y).all())
    return np.rint(y*1000000).astype(np.int64).tolist()


def boost(train,raw,base):
    ensemble,report = {},{}
    for key,t in train.items():
        req,truth = raw[key]
        x = features(present(req,t["cut"],base),req)
        y = np.array([truth[s] for s,_ in req],dtype=np.float64)
        model = HistGradientBoostingRegressor(**PARAMS).fit(x,y)
        ensemble[key] = model
        report[key] = digest(wire(encoded(model,x)))
    return ensemble,report


def start():
    return wall(),cpu()


def delta(stamp):
    return [wall()-stamp[0],cpu()-stamp[1]]


def build(index,folder,base,api):
    programs,parent_hash = incoming(index)
    stamp = start()
    train,prior,missing,raw = inputs(folder,index,base)
    time = dict(inputs=delta(stamp))
    stamp = start()
    models,trees = boost(train,raw,base)
    time["boost"] = delta(stamp)
    routes,proposals = {},{}
    for line in PATHS:
        stamp = start()
        if index<5:
            routes[line],proposals[line] = synthesize(programs[line],train,api)
        else:
            route = api.compile(programs[line])
            fits = {k:batch(route,t["full"]) for k,t in train.items()}
            routes[line] = [(route,fits,None)]
            proposals[line] = dict(candidates=[dict(program=programs[line],code=digest(wire(route)),
                                                  fits=digest(wire(fits)))])
        time[line] = delta(stamp)
        check(proposals[line]["candidates"][0]["program"]==programs[line])
    controls = {}
    for line in CONTROLS:
        route = api.compile(programs[line])
        fits = {k:batch(route,t["full"]) for k,t in train.items()}
        controls[line] = (route,fits)
    code = {f:digest(Path(__file__).resolve().parent.joinpath(f).read_bytes()) for f in FILES}
    report = dict(index=index,previous=parent_hash,programs=programs,paths=proposals,controls={
                  k:digest(wire(v)) for k,v in controls.items()},prior=prior,missing=missing,
                  calibration={k:[t["cut"],digest(wire(t["full"]))] for k,t in train.items()},
                  library=dict(sklearn=sklearn_version,numpy=np.__version__,parameters=PARAMS,gepa=IMAGE),
                  boost=trees,cache=CACHE,learn=GROW,version=VERSION,code=code,
                  native=[dict(base.calls),dict(api.calls)])
    return report,(train,routes,controls,models),time


def stage(b,input_dir,hour,grow):
    base,api = Kernel(hour),Machine(grow)
    try:
        with threadpool_limits(limits=1):
            lock,_,clocks = build(int(b),input_dir,base,api)
        return lock,clocks
    finally:
        base.close()
        api.close()


if __name__=="__main__":
    idx,source,hour,core,path = sys.argv[1:]
    lock,t = stage(idx,Path(source),Path(hour),Path(core))
    with Path(path).open("xb") as f:
        f.write(wire(t))
    sys.stdout.buffer.write(wire(lock))
