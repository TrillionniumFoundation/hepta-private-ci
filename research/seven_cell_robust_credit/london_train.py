"""Fit once on A and B, persist all parameters, and check the cold reader on A+B."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import sklearn

from meter_source import HERE,check
from london_index import from_time,sample
from london_risk import LOCK,plan
from quarter_bare import mapped
from weekly_data import build
from weekly_enrich import both,features_for,fitted,values
from weekly_frozen import encode,infer,load

NAMES = ("extra_direct","extra_relative")
SOURCES = ("london_index.py","london_index.json","london_risk.py","london_train.py",
           "london_kernel.json","LONDON_CLOCK.md","LONDON_PLAN.md","weekly_kernel.json",
           "weekly_data.py","weekly_enrich.py","weekly_swap.py","weekly_frozen.py",
           "meter_source.py","meter_rules.py")


def digest(b):
    return sha256(b).hexdigest()


def source_lock():
    return {name:digest((HERE/name).read_bytes()) for name in SOURCES}


def path(root,g,name):
    check(g in range(10) and name in NAMES,"model key")
    return root/f"{g}-{name}.nodes"


def fit_group(folder,root,wave,g):
    groups = [sample(folder,wave,g,t) for t in ("A","B")]
    origin = from_time(wave).date()
    basic,y,models = build(groups,origin)
    design = both(groups,models,origin)
    check(np.array_equal(basic,design[:,:21]) and design.shape==(7252,35),"training features")
    table = [[col,m["p"],m["shared"]["cut"]] for col,m in models.items()]
    check([c for c,_,_ in table]==list(range(g+1,371,10)),"customers")
    summary = {}
    for name in NAMES:
        reg = fitted(name,design,y,32150+g)
        data = encode(reg)
        output = path(root,g,name)
        with output.open("xb") as stream:
            stream.write(data)
        columns = features_for(name,design).shape[1]
        trees = load(output,digest(data),columns)
        raw = infer(name,trees,design)
        check(np.array_equal(raw,values(name,reg,design)),"round trip")
        summary[name] = dict(sha256=digest(data),width=columns,bytes=len(data),
                             score_hash=digest(raw.astype("<u4").tobytes()))
    return dict(group=g,seed=32150+g,prices_and_cuts=table,files=summary)


def chain(wave):
    stamps = []
    history = []
    for k in range(wave):
        prior = (HERE/f"london_fit{k}.json").read_bytes()
        data = (HERE/f"london_results{k}.json").read_bytes()
        item = json.loads(data)
        check(item["training"]==digest(prior) and item["wave"]==k,"history")
        check(json.loads(prior)["sequence"]==stamps,"prefix")
        history.append(item)
        stamps.append([digest(prior),digest(data)])
    return history,stamps


def train(folder,root,native,wave):
    check(0<=wave<4,"wave")
    history,stamps = chain(wave)
    handles = []
    calls = 0
    try:
        score = mapped(native,LOCK,"london",handles)["london_cost"]
        def cost(*args):
            nonlocal calls
            calls += 1
            return score(*args)
        chosen = plan(history,cost)
    finally:
        while handles:
            os.close(handles.pop())
    frozen = source_lock()
    root.mkdir()
    groups = [fit_group(folder,root,wave,g) for g in range(10)]
    check(frozen==source_lock() and chain(wave)[1]==stamps,"changed sources")
    return dict(phase="A+B",primary="M0",sequence=stamps,selection=chosen,calls=calls,
                frozen=frozen,records=72520,checks=145040,numpy=np.__version__,
                sklearn=sklearn.__version__,training=groups)


if __name__=="__main__":
    os.umask(0o077)
    obj = train(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
    print(json.dumps(obj,sort_keys=True,separators=(",",":")))
