"""Fixed, simultaneous prefix release and transfer accounting for the public product law."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

import calibrate as c
import deadline as d

HERE = Path(__file__).resolve().parent
PIN = "5eadad8bc6a9b57e2c8fd57a3f61e263075c133f8ad1baf039eb9b1a9a364fcc"
COMMON = F(3636,4096)
SHIFT = F(84,100)
CHECKPOINTS = (1,2,4,8,16,32,64)


def data():
    blob = (HERE/"calibrate_blocks.json").read_bytes()
    c.check(sha256(blob).hexdigest()==PIN,"feedback file")
    return json.loads(blob)["rows"]


@lru_cache(None)
def population():
    agg = Counter()
    all_rows = 0
    for (delay,a,later,r,f),w in d.domain():
        all_rows += w
        if r==90 and (a or later):
            u = delay+min(v for v in (a,later) if v)
            agg[u,f] += w
    c.check(all_rows==3981312 and sum(agg.values())*4==all_rows,"product")
    return all_rows,agg


@lru_cache(None)
def value(b):
    """All gains are common t=0 support differences from STOP, with the fee guard."""
    n,counts = population()
    issued = covered = 0
    p = F(b,c.GRID)
    gain = slope = F()
    for (u,f),mass in counts.items():
        v,s = d.lower(u,b,f)
        if v>0:
            issued += mass
            covered += mass*(20-f)
            gain += mass*v
            slope += mass*s
    return dict(read=float(F(issued,n)),submit=float(F(covered,20*n)),calls=float(1+F(6*issued,n)),
                at_input=float(gain/n),reference=float((gain+slope*(COMMON-p))/n),
                shift=float((gain+slope*(SHIFT-p))/n))


def trial(rows):
    receiver = c.Receiver()
    arrivals = defaultdict(list)
    for i,blocks in enumerate(rows):
        for j,row in enumerate(blocks):
            arrivals[j+1+(i+j)%3].append((i,j,row))
    out = {k:[] for k in c.NAMES}
    seen = checks = 0
    for clock in range(1,67):
        for i,j,row in reversed(arrivals[clock]):
            c.check(receiver.push(clock,i,j,row),"first packet")
            c.check(not receiver.push(clock,i,j,row),"duplicate")
            seen += 1
        if clock<3:
            continue
        count = clock-2
        for name,span in c.NAMES.items():
            t = receiver.total(clock,name,count)
            brute = tuple(sum(rows[i][j][k] for i in span for j in range(count)) for k in range(4))
            c.check(t==brute,"prefix")
            b,raw,pair = c.score(t)
            out[name].append((b,raw,pair[0],pair[1]))
            checks += 1
    receiver.revoke(0)
    for count in range(1,65):
        t = receiver.total(66,"minus0",count)
        b,raw,pair = c.score(t)
        c.check((b,raw,*pair)==out["minus0"][count-1],"rebuild")
    c.check(len(receiver.data)==15*64 and not any(i==0 for i,_ in receiver.data),"erasure")
    return out,dict(packets=seen,duplicate_replays=seen,checks=checks,withdrawal=64)


def summarize(history):
    # Read and submission rates as well as the fixed reference can be recomputed from every b.
    stats = {}
    for name,steps in history.items():
        values = [value(b) for b,_,_,_ in steps]
        positive = [j+1 for j,v in enumerate(values) if v["read"]>0]
        loss = [j+1 for j in range(1,64) if values[j]["reference"]<values[j-1]["reference"]]
        stats[name] = dict(first=positive[0] if positive else None,declines=loss,sequence=steps,
                       checks={str(j):values[j-1] for j in CHECKPOINTS},plugin=value(steps[-1][1]))
    return stats


def native(hia,cc,history):
    import deadline_hia as h
    with tempfile.TemporaryDirectory() as tmp:
        kernel,meta = h.build(hia,cc,Path(tmp))
        reps = {}
        for name in ("16","minus0"):
            cutoff = history[name][-1][0]
            wire = bytearray()
            expect = bytearray()
            for code,_ in d.domain():
                b = cutoff if code[-2]==90 else 0
                k = d.select(code,(0,0,cutoff))[0]
                for t,obs in [(j,0) for j in range(6)]+[(6,j) for j in range(1,4)]:
                    wire.extend(h.rec(code,b,t,obs))
                    expect.append(0 if k is None else (0 if obs==1 else obs+2) if t==6 else
                                  2 if t==k else 1)
            ans = h.series(kernel,bytes(wire))
            c.check(ans==expect,"native action")
            reps[name] = dict(records=len(ans),b=cutoff,output=sha256(ans).hexdigest())
        return dict(object=meta["object"],replay=reps)


def run(hia,cc):
    seq,counts = trial(data())
    return dict(source=PIN,method="prefix-bernoulli.1",threshold=c.LIMIT,alpha="1/20",
                stop=value(0),fixed=value(3636),cohorts=summarize(seq),counts=counts,
                hia=native(hia,cc,seq),accepted=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
