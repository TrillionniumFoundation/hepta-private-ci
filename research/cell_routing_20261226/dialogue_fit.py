"""Select only on dev. This process receives no test-root path."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns as clock

import numpy as np
import scipy
from threadpoolctl import threadpool_info

from dialogue_data import DOMAINS, HERE, fingerprint, load, require
from dialogue_model import arms,fit,predict,route,select,structure,wide_fit

PINS = ("DIALOGUE_PLAN.md","DIALOGUE_METHOD.md","dialogue_data.py","dialogue_inputs.json",
        "dialogue_sources.json","dialogue_model.py","dialogue_fit.py","compact.py","prefix.py",
        "sources.json","construct.py","optimizers.py")
ARCHIVE = "8fe4035f4d485b603c6adf82d7649ef39b903b7b3430d481efa7b2d350961b98"


def inputs():
    raw = (HERE/"dialogue_inputs.json").read_bytes()
    require(sha256(raw).hexdigest()==ARCHIVE, "data")
    r = json.loads(raw)
    require(r["program"]==sha256((HERE/"dialogue_data.py").read_bytes()).hexdigest(),"builder")
    return r


def digest(p):
    return [sha256(v.tobytes()).hexdigest() for v in p]


def models(tag,x,y,start,dev):
    history = []
    elapsed = []
    chosen = None
    begin = clock()
    for step,params in arms(tag,x,y,start):
        row = select(dev.y,predict(tag,params,dev))
        history.append(dict(row,step=step))
        if chosen is None or row["numerator"]>chosen["numerator"]:
            kept = [v.copy() for v in params]
            chosen = dict(row,step=step)
        elapsed.append(clock()-begin)
    return kept,dict(**chosen,stages=history),dict(cumulative=elapsed,total=clock()-begin)


def prepare(folder):
    spec = inputs()
    tr,dv = [load(folder,s,spec[s]) for s in ("train","dev")]
    require(len(set(tr.group))==spec["train"]["dialogues"],"training rows")
    sources = {}
    for d in DOMAINS:
        with np.load(folder/(d+".npz"),allow_pickle=False) as z:
            data = {k:z[k] for k in z.files}
        require(fingerprint(data)==spec[d]["digests"],"prior")
        sources[d] = data["x"],data["y"]
    return tr,dv,sources


def main(folder,out):
    pools = [{k:r[k] for k in ("version","num_threads","internal_api")} for r in threadpool_info()]
    require(pools and all(r["num_threads"]==1 for r in pools),"thread limit")
    tr,dv,sources = prepare(folder)
    doc = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in PINS},
               python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
               pools=pools,methods={},ns={})
    storage = {}
    timers = doc["ns"]
    x,y = tr.x.astype(float),tr.y[:,None].astype(float)
    def save(name,p,row=None):
        if row is None:
            row = select(dv.y,predict(name,p,dv))
        doc["methods"][name] = dict(row,digest=digest(p))
        for i,value in enumerate(p):
            storage[f"{name}_{i}"] = value
    a,b = zip(*sources.values(),strict=True)
    sources["merged"] = np.vstack(a),np.concatenate(b)
    for d,(xx,yy) in sources.items():
        t = clock()
        p = [fit(xx,yy[:,None].astype(float))]
        save("prior_"+d,p,dict(threshold=50))
        timers["prior_"+d] = clock()-t
    t = clock()
    initial = fit(x,y)
    save("shared",[initial])
    timers["shared"] = clock()-t
    t = clock()
    save("structure",[fit(structure(x),y)])
    timers["structure"] = clock()-t
    t = clock()
    sx,sy = sources["merged"]
    save("joint",[fit(np.vstack([x,sx]),np.vstack([y,sy[:,None]]))])
    timers["joint"] = clock()-t
    t = clock()
    routed,doc["route"] = route(tr)
    for k,p in routed.items():
        save(k,p)
    timers["routing"] = clock()-t
    t = clock()
    p,doc["wide"] = wide_fit(tr.wide,tr.y.astype(float))
    save("wide",p)
    timers["wide"] = clock()-t
    for name in ("construct","bp"):
        p,info,timing = models(name,x,y,initial,dv)
        save(name,p,info)
        timers[name] = timing
    with out.open("xb") as f:
        np.savez(f,**storage)
    print(json.dumps(doc,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
