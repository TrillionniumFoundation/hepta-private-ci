"""Fit once on A and B, persist all parameters, and check the cold reader on A+B."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import sklearn

from meter_source import HERE,check
from weekly_calendar import FIRST,sample
from weekly_data import build
from weekly_enrich import NAMES,both,features_for,fitted,values
from weekly_frozen import encode,infer,load

SOURCES = ("weekly_calendar.py","weekly_calendar.json","weekly_data.py","weekly_enrich.py",
           "weekly_swap.py","weekly_frozen.py","weekly_train.py","WEEKLY_PLAN.md",
           "meter_source.py","meter_rules.py","weekly_kernel.json")


def digest(b):
    return sha256(b).hexdigest()


def source_lock():
    return {name:digest((HERE/name).read_bytes()) for name in SOURCES}


def path(root,g,name):
    check(g in range(10) and name in NAMES,"model key")
    return root/f"{g}-{name}.nodes"


def fit_group(folder,root,g):
    groups = [sample(folder,g,t) for t in ("A","B")]
    origin = FIRST.date()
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


def train(folder,root):
    source = source_lock()
    root.mkdir()
    groups = [fit_group(folder,root,g) for g in range(10)]
    check(source==source_lock(),"source changed")
    return dict(phase="A+B",primary="extra_relative",frozen=source,records=72520,
                checks=72520*len(NAMES),numpy=np.__version__,sklearn=sklearn.__version__,
                training=groups)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
