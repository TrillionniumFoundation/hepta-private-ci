"""Opportunity bounds before matching labels. Input is prior packets and current H only."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from base64 import b64encode,b64decode
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import numpy as np
import json
import sys
import resource
import zlib

from .score import HERE,QUOTAS,schedule,source,TEACHERS,positions,check

FIELDS=("inactive","no_B","only_B","same","strict","ratio_equal_strict",
        "increase","decrease","max_flips","max_positive","max_negative",
        "pure_open","pure_shut","price_open","price_shut","extra_bytes")


def sweep(pairs):
    # For a common threshold t in (0,1], use rate >= t.
    # A disagreement occurs on (smaller, larger], so each endpoint is
    # evaluated after removing intervals that start at that exact value.
    edges=Counter()
    for (a,b),weight in pairs.items():
        if a==b:
            continue
        up=int(a>b)
        low,high=sorted((a,b))
        edges[low,up]-=weight
        edges[high,up]+=weight
    a=b=widest=gain=loss=0
    for threshold in sorted({p for p,_ in edges},reverse=True):
        a+=edges[threshold,1]
        b+=edges[threshold,0]
        check(a>=0 and b>=0)
        widest=max(widest,a+b)
        gain=max(gain,4*a+b)
        loss=max(loss,a+4*b)
    check(a==b==0)
    return widest,gain,loss


def change(origin,nested):
    wide,positive=origin
    small,subset=nested
    check(0<small<=wide and 0<=subset<=positive<=wide and 0<=small-subset<=wide-positive)
    pure=int(subset==small)-int(positive==wide)
    price=int(subset*5>small)-int(positive*5>wide)
    check(pure>=0)
    return pure,price


def mark(sequence,q):
    stored={}
    accepted=set()
    btab={}
    ctab={}
    counts=Counter()
    pairs=Counter()
    labels=0
    for active,records,now in sequence:
        if not active:
            counts["inactive"]+=len(now)
            yield bytes([4])*len(now)
            continue
        current={}
        for sid,h,y in records:
            labels+=1
            c=current.setdefault(h,[0]*6)
            c[(sid>>14)*2+int(not y)]+=1
            if sid in accepted:
                continue
            accepted.add(sid)
            if sid in stored:
                b,c=stored[sid]
                for table,key in ((btab,b),(ctab,c)):
                    old=table.setdefault(key,[0,0])
                    old[0]+=1
                    old[1]+=y
        changes={}
        for h,n in Counter(h for _,h in now).items():
            signal=tuple(current.get(h,(0,)*6))
            b=(h,sum(signal[0::2]),sum(signal[1::2]))
            c=(h,signal)
            left=btab.get(b)
            right=ctab.get(c)
            pure=price=0
            if left is None:
                check(right is None)
                counts["no_B"]+=n
            elif right is None:
                counts["only_B"]+=n
            elif right[0]==left[0]:
                check(right==left)
                counts["same"]+=n
            else:
                counts["strict"]+=n
                pure,price=change(left,right)
                x,y=F(right[1],right[0]),F(left[1],left[0])
                pairs[x,y]+=n
                if x==y:
                    counts["ratio_equal_strict"]+=n
                else:
                    counts["increase" if x>y else "decrease"]+=n
                for gate,d in (("pure",pure),("price",price)):
                    if d:
                        counts[gate+("_open" if d>0 else "_shut")]+=n
            changes[h]=(b,c,4+pure+3*price)
        yield bytes(changes[h][-1] for _,h in now)
        for sid,h in now:
            stored[sid]=changes[h][:2]
    counts["max_flips"],counts["max_positive"],counts["max_negative"]=sweep(pairs)
    counts["extra_bytes"]=2*len(stored)+9*len(ctab)
    check(counts["strict"]==counts["ratio_equal_strict"]+counts["increase"]+counts["decrease"])
    check(sum(k>0 for k in q)>1 or counts["strict"]==counts["only_B"]==0)
    yield [counts[k] for k in FIELDS],labels


def stream(hist,q):
    for stocks,live in hist:
        old=[] if stocks is None else [x for t,k in enumerate(q) for x in stocks[t][k]]
        yield stocks is not None,old,[(sid,h) for sid,h,*_ in live]


def run(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    data,blocks=source(repo)
    seen=[positions(data[t]) for t in TEACHERS]
    original=(HERE/"actions.json").read_bytes()
    logs=json.loads(original)["conditions"]
    output={}
    for topic,families in sorted(blocks.items()):
        for direction,groups in (("forward",families),("reverse",families[::-1])):
            hist=schedule(seen,groups)
            key=topic+"/"+direction
            usage=np.frombuffer(zlib.decompress(b64decode(logs[key]["meters"])),dtype="<u4").reshape(-1,16)
            results=[]
            digest=sha256()
            for q,receipt in zip(QUOTAS,usage,strict=True):
                learner=mark(stream(hist,q),q)
                digest.update(bytes(q))
                for _ in hist:
                    digest.update(next(learner))
                row,billed=next(learner)
                check(row[-1]==int(receipt[15])-int(receipt[14]) and billed==receipt[1])
                check(sum(row[:5])==logs[key]["events"])
                results.append(row)
            raw=np.asarray(results,dtype="<i4").tobytes()
            output[key]=[digest.hexdigest(),sha256(raw).hexdigest(),b64encode(zlib.compress(raw,9)).decode()]
            print(key,digest.hexdigest(),flush=True)
    body=dict(controls=output,fields=FIELDS,source=sha256(original).hexdigest())
    with (out/"opportunities.json").open("x") as f:
        print(json.dumps(body,sort_keys=True,separators=(",",":")),file=f)
    with (out/"bound_runtime.json").open("x") as f:
        print(json.dumps(dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),sort_keys=True),file=f)


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
