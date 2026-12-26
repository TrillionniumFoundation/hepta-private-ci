"""Learn both ends of every constant-action threshold interval using the original probes."""
from hashlib import sha256
from itertools import chain
import json
from pathlib import Path
import sys

from cache_tasks import HERE,encoded,require,sample
from scale_fit import PRICES,cut,data

MAX = 999999
ORDER = ("original","right","middle","lower_quarter","upper_quarter","common",
         "other","same_hour","other_hours","price","scale","rest_scale","tail","constant","refresh")


def span(rows,p):
    left = cut(rows,p)
    right = min((x-1 for _,x,y in rows if x>left),default=MAX)
    require(-1<=left<=right<=MAX,"interval")
    require(all((x>left)==(x>right) for _,x,y in rows),"same decisions")
    if left>=0:
        require(any(x==left for _,x,_ in rows),"left witness")
    if right<MAX:
        require(any(x==right+1 for _,x,_ in rows),"right witness")
    return left,right


def projected(groups,i,p):
    def get(ix):
        return list(chain.from_iterable(groups[k] for k in ix))
    def normalized(r):
        d = sum(abs(x-y) for _,x,y in r)
        return p*sum(x+p for _,x,y in r)//d-p if d else MAX
    local = groups[i]
    all_rows = get(range(8))
    rest = get(k for k in range(8) if k!=i)
    peers = groups[(i+4)%8]
    related = get(j for j in range(8) if j//4==i//4 and j!=i)
    lo,hi = span(local,p)
    # Minimize distance from an external prediction subject to exactly the same probe actions.
    target = dict(original=lo,right=hi,middle=(lo+hi)//2,lower_quarter=(3*lo+hi)//4,
                  upper_quarter=(lo+3*hi)//4,common=cut(all_rows,p),other=cut(rest,p),
                  same_hour=cut(peers,p),other_hours=cut(related,p),price=p,
                  scale=normalized(all_rows),rest_scale=normalized(rest),
                  tail=hi if hi==MAX else lo)
    thresholds = {k:max(lo,min(hi,v)) for k,v in target.items()}
    thresholds.update(constant=-1 if sum(abs(x-y) for _,x,y in local)>8*p else MAX,refresh=-1)
    require(tuple(thresholds)==ORDER,"names")
    return dict(span=[lo,hi],thresholds=thresholds,references=target)


def train(path,city):
    p = PRICES[city]
    a,b = [data(path,city,s)[0] for s in "AB"]
    groups = [sample(x,3)+sample(y,5) for x,y in zip(a,b,strict=True)]
    tag = sha256(encoded(list(chain.from_iterable(groups)))).hexdigest()
    orig = json.loads((HERE/"scale_fit.json").read_bytes())[city]
    require(orig["training"]==tag,"matched labels")
    slots = [projected(groups,i,p) for i in range(8)]
    check = []
    for name in ORDER:
        actions = [int(x>slot["thresholds"][name]) for slot,g in zip(slots,groups,strict=True)
                   for stamp,x,y in g]
        if name=="original":
            check = actions
        if name not in ("constant","refresh"):
            require(check==actions,"action difference on probes")
    require([r["span"][0] for r in slots]==[s["cut"] for s in orig["slots"]],"original cut")
    return dict(training=tag,probes=sha256(bytes(check)).hexdigest(),price=p,slots=slots)


if __name__=="__main__":
    print(json.dumps({c:train(Path(k),c) for c,k in zip(PRICES,sys.argv[1:],strict=True)},
                     sort_keys=True,indent=2))
