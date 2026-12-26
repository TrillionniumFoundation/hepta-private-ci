"""Freeze the A/B selection and equal-information baselines, before C access."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from cache_tasks import ARCHIVE,PRICE,encoded,ref,require,sample,target,tasks
from panel_margin import LOCK
from quarter_bare import mapped


def threshold(rows):
    def cost(h):
        return sum(PRICE if t.x>h else abs(t.y-t.x) for t in rows)
    return min({-1}|{t.x for t in rows},key=lambda h:(cost(h),-h))


def fit(a,b,decide):
    x = sum(map(target,a))
    y = sum(map(target,b))
    model = int(x>=2)
    w,l = (y,5-y) if model else (0,0)
    choice = decide(5,w,l,5-w-l,1)
    require(choice==int(x>=2 and y>=4),"paired selection")
    both = a+b
    controls = dict(always=1,never=0,train=model,validation=int(y>=3),
                    majority=int(x+y>4),
                    loss=int(sum(abs(t.y-t.x) for t in both)>len(both)*PRICE))
    return dict(train_hits=x,validation_hits=y,wins=w,losses=l,
                ties=5-w-l,candidate=model,selected=choice,controls=controls,
                threshold=threshold(both),a=[ref(t) for t in a],b=[ref(t) for t in b])


def run(path,native):
    a,ma = tasks(path,"A")
    b,mb = tasks(path,"B")
    owned = []
    try:
        decide = mapped(native,LOCK,"panel",owned)["panel_accept"]
        cells = [fit(sample(p,3),sample(q,5),decide) for p,q in zip(a,b,strict=True)]
        identities = [t for c in cells for t in c["a"]+c["b"]]
        require(len(set(identities))==len(identities)==64,"distinct tasks")
        return dict(source=ARCHIVE,price=PRICE,hours=[ma,mb],eligible=[list(map(len,z)) for z in (a,b)],
                    kernel=LOCK,hia_calls=len(cells),assignment=sha256(encoded(identities)).hexdigest(),
                    cells=cells)
    finally:
        while owned:
            os.close(owned.pop())


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
