"""Eight instances. Only calendar slot and previous reading enter the router."""
from bisect import bisect_left
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys

from cache_actor import frozen
from cache_gate import fit
from cache_tasks import ARCHIVE,PRICE,encoded,ref,require,sample,tasks
from panel_margin import LOCK as PANEL
from quarter_bare import mapped

LOCK = "c44331f3ec981bc80fa4d76b1473b12537d913094ba8447e3ce5de2d40a23b45"
MODES = {"clock":8,"hour":4,"weekend":2,"value":1}
BAD = 2**64-1


def prefix(mode,i):
    require(type(i) is int and 0<=i<8,"calendar")
    return {"clock":i,"hour":i%4,"weekend":i//4,"value":0}[mode]


def thresholds(mode,features):
    count = MODES[mode]
    each = 8//count
    bins = [[] for j in range(count)]
    for i,x in features:
        bins[prefix(mode,i)].append(x)
    cuts = []
    for values in bins:
        v = sorted(values)
        # Last item on the left. Equal readings never split at a tie.
        row = [v[q*len(v)//each-1] for q in range(1,each)]
        require(len(set(row))==each-1,"degenerate quantile grid")
        cuts.append(row)
    return cuts


def assign(mode,cuts,i,x,bit):
    require(type(x) is int and 0<=x<=1000000,"sensor range")
    head = prefix(mode,i)
    row = cuts[head]
    pos = head
    low,high = 0,len(row)
    while low<high:
        j = (low+high)//2
        child = bit(x,row[j],pos)
        require(child in (2*pos,2*pos+1) and 0<=child<8,"native route")
        if child%2:
            low = j+1
        else:
            high = j
        pos = child
    require(pos==head*(len(row)+1)+bisect_left(row,x),"routing oracle")
    return pos


def split(mode,cuts,groups,bit):
    layers = [[] for i in range(8)]
    for i,group in enumerate(groups):
        for t in group:
            layers[assign(mode,cuts,i,t.x,bit)].append(t)
    return [sorted(v,key=lambda t:t.stamp) for v in layers]


def verify(bit):
    n = 0
    for x,t,p in product((0,1,2,999999,1000000,1000001,BAD),repeat=3):
        expected = 2*p+int(x>t) if max(x,t)<=1000000 and p<=3 else BAD
        require(bit(x,t,p)==expected,"HIA domain")
        n += 1
    for p in range(4):
        for x in range(1001):
            for t in (0,x,max(x-1,0),x+1,1000000):
                require(bit(x,t,p)==2*p+int(x>t),"HIA boundary")
                n += 1
    return n


def train(archive,sensor,panel):
    a,_ = tasks(archive,"A")
    b,_ = tasks(archive,"B")
    features = [(i,t.x) for i,v in enumerate(a) for t in v]
    prior = frozen()
    original = {h for row in prior for h in row["a"]+row["b"]}
    output = {}
    fds = []
    try:
        fn = mapped(sensor,LOCK,"sensor",fds)["sensor_bit"]
        decide = mapped(panel,PANEL,"panel",fds)["panel_accept"]
        tests = verify(fn)
        calls = Counter()
        def bit(*args):
            calls[mode] += 1
            return fn(*args)
        for mode in MODES:
            cuts = thresholds(mode,features)
            lhs,rhs = [split(mode,cuts,v,bit) for v in (a,b)]
            cells = [fit(sample(x,3),sample(y,5),decide) for x,y in zip(lhs,rhs,strict=True)]
            if mode=="clock":
                require(cells==prior,"previous deployment")
            rows = [t for c in cells for t in c["a"]+c["b"]]
            require(len(rows)==len(set(rows))==64,"distinct probes")
            output[mode] = dict(cuts=cuts,cells=cells,assignment=sha256(encoded(rows)).hexdigest(),
                                eligible=[list(map(len,g)) for g in (lhs,rhs)],hia_routes=calls[mode],
                                overlap=len(set(rows)&original))
    finally:
        while fds:
            os.close(fds.pop())
    return dict(source=ARCHIVE,price=PRICE,modes=output,features=len(features),kernel=LOCK,
                panel=PANEL,checks=tests,hia_panels=8*len(MODES))


if __name__=="__main__":
    print(json.dumps(train(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
