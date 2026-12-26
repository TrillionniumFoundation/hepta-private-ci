"""Fixed scale policies. No future truth fields in the request stream."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import HERE,require
from quarter_bare import mapped
from scale_grid import KERNEL

FIT = "9b991ef584ac719bce9e2c24a8d6701cfe8847410de3d7e095f97c63c15ed307"
NAMES = ["scale","local","shared_guard","shared","shared_threshold",
         "threshold","selected","loss","majority","train","validation","always","never"]


def params(city):
    raw = (HERE/"scale_fit.json").read_bytes()
    require(sha256(raw).hexdigest()==FIT,"parameter identity")
    doc = json.loads(raw)
    require(doc["kernel"]==KERNEL,"kernel identity")
    return doc[city]


def pair(fn,model,x,p):
    d,t,m = model["state"]
    value = fn(x,p,d,t,m)
    require(value in (0,1),"scale domain")
    return value,int((x+p)*d>p*t),int(x>model["cut"])


def execute(native,city):
    values = params(city)
    p = values["price"]
    owned = []
    try:
        fn = mapped(native,KERNEL,"scale",owned)["scale_act"]
        for raw in sys.stdin:
            index,bucket,cache = map(int,raw.split())
            local = values["slots"][bucket]
            g,l,c = pair(fn,local,cache,p)
            sg,sl,sc = pair(fn,values["shared"],cache,p)
            out = dict(local["controls"],scale=g,local=l,shared_guard=sg,
                       shared=sl,shared_threshold=sc,threshold=c)
            print(index,*(out[k] for k in NAMES),flush=True)
    finally:
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    execute(Path(sys.argv[1]),sys.argv[2])
