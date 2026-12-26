"""Reference integers, full Rust evaluations and HIA with biased signed words, on identical paths."""
from collections import Counter
from fractions import Fraction as F
import json
import os
from pathlib import Path
import random
import subprocess
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin
from sharp_review_check import utility

Q = 1<<32
B = 1<<63
LO = -B
HI = B-1
PIN = "6dd684cfef035bbbb2e00c7448cb4b01461cfbe52a6d14975780c327951c49b2"


def sample():
    yield (Q,-2*Q,2*Q,[(Q//2,3435973837),(Q//4,3435973837)])
    for x in [LO,LO+1,-2*Q,-Q-1,-Q,-Q+1,-9,-7,-5,-3,-1,0,1,3,5,7,9,Q-1,Q,Q+1,2*Q,HI-1,HI]:
        for g in [0,1,2,Q//3,Q//2-1,Q//2,Q//2+1,Q-2,Q-1,Q]:
            for r in [LO,LO+1,-1,0,1,HI-1,HI]:
                yield (x,LO,HI,[(r,g)])
    for a,b in [(LO,LO+1),(-1,0),(0,1),(HI-1,HI),(LO,HI),(-100*Q,100*Q)]:
        for x in (a,b):
            for g in (0,Q//2,Q):
                yield (x,a,b,[(x,g)]*512)
    rng = random.Random(730277)
    for j in range(16384):
        lo,hi = sorted(rng.sample(range(-5000,5001),2)) if j%4==0 else sorted(
            [rng.randint(LO,HI),rng.randint(LO,HI)])
        check(lo<hi,"test interval")
        x = rng.randint(lo,hi)
        yield (x,lo,hi,[(rng.randint(lo,hi),rng.randint(0,Q)) for _ in range(1+j%13)])


def from_trials(folder):
    check(digest(HERE/"sharp_host_trace.json")=="f53e3365be4d988076a13b5c4f0e8f14d20a53dd209f9da39f465678e1eeb7fe"
          and digest(HERE/"sharp_feed.json")=="bf045d2b9bb217b5ec5d64e003773335ee95d9f1be66818afc9d2f3545201a30","host")
    note = json.loads((HERE/"sharp_feed.json").read_bytes())
    check(digest(folder/"arms")==note["proposals"] and digest(folder/"gold")==note["evaluation"],"scores")
    proposals,targets = [json.loads((folder/f).read_bytes()) for f in ("arms","gold")]
    traces = json.loads((HERE/"sharp_host_trace.json").read_bytes())["records"]
    check(len(traces)==48,"experiment")
    result = []
    for i,row in enumerate(traces):
        w,j = divmod(i,6)
        pair = note["pairs"][j]
        first,last = row["host"]["recovered"]
        rewards = []
        for stage,act in [(2,first),(5,last),(6,last)]:
            score = [sum(utility(trial[which],y) for trial,y in
                         zip(proposals[w][stage],targets[w][stage],strict=True)) for which in pair]
            if stage==6:
                check(row["cold"][:3]==[act,len(targets[w][stage]),score[act]],"cold score")
            else:
                check(row["prices"][stage]["totals"]==score,"live totals")
            rewards.append([score[act]-score[pair.index(3)],score[act]-score[0]])
        result.append(list(map(list,zip(*rewards))))
    return result


def extrema(v):
    a,b,c = v
    options = [F(0),F(1)]
    if c:
        z = F(-b,2*c)
        if 0<z<1:
            options.append(z)
    results = [(a+b*t+c*t*t,t) for t in options]
    return {key:list(map(str,fn(results))) for key,fn in [("min",min),("max",max)]}


def encode(path):
    x,l,h,events = path
    integers = [x,l,h]+[v for term in events for v in term]
    return (" ".join(map(str,integers))+"\n").encode()


def test(path,ops,counts):
    value,lo,hi,events = path
    check(LO<=lo<=value<=hi<=HI and lo<hi and 1<=len(events)<=512,"path")
    values = [value]
    clips = 0
    for r,g in reversed(events):
        check(lo<=r<=hi and 0<=g<=Q,"event")
        continuation = round(F(g*value,Q))
        counts["half"] += int((g*value)%Q==Q//2)
        word = ops["recursive_discount"](value+B,g)
        check(word==continuation+B,"exact continuation")
        raw = continuation+r
        value = max(lo,min(hi,raw))
        clipped = int(raw!=value)
        args = (word,r+B,lo+B,hi+B)
        check(ops["recursive_clip"](*args,0)==value+B and
              ops["recursive_clip"](*args,1)==clipped,"exact projection")
        counts["outside_i64"] += int(raw<LO or raw>HI)
        counts["steps"] += 1
        counts["projected"] += clipped
        values.append(value)
        clips += clipped
    return [clips,*reversed(values)]


def verify(driver,kernel,feed):
    rewards = from_trials(feed)
    trials = list(sample())
    start = len(trials)
    curves = {}
    for index,name in enumerate(("joint","own")):
        coeff = [sum(r[index][j] for r in rewards) for j in range(3)]
        check(sum(coeff)==[-480312,178008][index],"known totals")
        curves[name] = dict(coeff=coeff,exact=extrema(coeff),grid=[])
        for g in [0,Q//8,Q//4,Q//2,3*Q//4,7*Q//8,Q]:
            for case in rewards:
                a,b,c = [round(F(v*Q,10000)) for v in case[index]]
                trials.append((c,-512*Q,512*Q,[(a,g),(b,g)]))
    source = b"".join(map(encode,trials))
    response = subprocess.check_output([str(driver.resolve())],input=source,timeout=100)
    records = response.splitlines()
    check(len(records)==len(trials),"rust driver")
    owned = []
    counts = Counter()
    try:
        ops = mapped(kernel,PIN,"recursive",owned)
        for i,(r,x) in enumerate(zip(records,trials,strict=True)):
            reference = test(x,ops,counts)
            check(list(map(int,r.split()))==reference,"Rust values or projection count")
            if i==0:
                check(reference==[0,5755256177,4509715661,4294967296],"gold")
            if i>=start:
                check(reference[0]==0,"no clipping")
    finally:
        while owned:
            os.close(owned.pop())
    for name,m in curves.items():
        for _ in range(7):
            g = trials[start][3][0][1]
            actual = sum(int(r.split()[1]) for r in records[start:start+48])
            estimate = sum(F(v*Q,10000)*F(g,Q)**j for j,v in enumerate(m["coeff"]))
            check(abs(estimate-actual)<=120,"rounding error")
            m["grid"].append([g,actual,str(estimate-actual)])
            start += 48
    check(start==len(trials),"curve count")
    return dict(source={k:digest(HERE/k) for k in ("recursive_check.py","recursive_compare.rs",
                "recursive_kernel.json","sharp_host_trace.json","sharp_review_check.py")},
                input=pin(source),output=pin(response),count=counts,paths=len(trials),
                measured=48*14,hia_calls=counts["steps"]*3,
                q32_worst_error=120,cases=pin(dump(rewards)),against=curves)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
