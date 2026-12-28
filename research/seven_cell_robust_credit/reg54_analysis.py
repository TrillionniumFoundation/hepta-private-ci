"""Commit both possible proposals from A before selecting one against the original parent on B."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from math import isqrt
from pathlib import Path
import random
import sys

from lineage_arithmetic import sealed_load
from sample_calendar import check,slots,wire
from sample_contract import UNIT as Q
from sample_review import audit

BAD=(1<<64)-1
HASHES=["490bb06249107cf2d7457a929e8cbd6eed7c39ca1e7869cf1514a393a9d33ae6","40e1c1e32d3b1da637e10fa49a34b738c8c9467ee234a0610cd595ab38245e98","072a7844829cf03e3478d4f8998effc5f12811b6f7cc63f5eb50917de00fdd2c"]
ROOT=Path(__file__).resolve().parent


def load(folder):
    text=(folder/"manifest.json").read_bytes()
    check(sha256(text).hexdigest()=="3d4dada53eb5d4ceed732ad72bb3e5b75413c2d4c7a24897fcdbdc1f4e3fb88c")
    check((ROOT/"reg54_native.json").read_bytes()==text)
    handles=[]
    fn={}
    for name,item in json.loads(text)["artifacts"].items():
        check(sha256((ROOT/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:{"twinhead":3,"twinpick":4}[name]}))
    return handles,fn["twinhead"],fn["twinpick"]


def table(p):
    h=max(p,Q-p)
    if h>=3*Q//4:
        u=(h+1)//3
        v=h
        w=u
        z=h
    else:
        rhs=(h*h+(Q-h)**2)//2
        u=(isqrt(Q*Q+4*rhs)-Q+1)//2
        check((2*u-1)*(2*u-1+2*Q)<4*rhs<(2*u+1)*(2*u+1+2*Q))
        v=h
        w=Q-h
        z=Q-u
    values=u,v,w,z
    return values if h==p else tuple(Q-t for t in reversed(values))


def verify(head,pick):
    rng=random.Random(544508)
    cases=set(range(0,Q+1,1<<20))
    cases.update(rng.randrange(Q+1) for _ in range(16384))
    cases.update(t+i for t in (0,Q//4,Q//2,3*Q//4,Q) for i in range(-96,97) if 0<=t+i<=Q)
    counts=[0,0,0]
    log=sha256()
    for p in sorted(cases):
        expected=table(p)
        check(expected==tuple(Q-t for t in reversed(table(Q-p))))
        for a in range(2):
            pair=tuple(head(p,a,i) for i in (0,1))
            lo,hi=pair
            check(0<=lo<=p<=hi<=Q and pair==expected[2*a:2*a+2])
            counts[int(lo<p)+int(hi>p)]+=1
            for b in (0,1):
                v=pick(p,lo,hi,b)
                check(v==min((p,lo,hi),key=lambda x:abs(x-Q*b))==pair[b])
            log.update(wire([p,a,*pair]))
    bad_head=bad_pick=0
    for p,a,b in product([0,Q//2,Q,Q+1,BAD],[0,1,2,BAD],[0,1,2,BAD]):
        if p>Q or a>1 or b>1:
            check(head(p,a,b)==BAD)
            bad_head+=1
    for p,x,z,b in product([0,1,Q//4,Q//2,3*Q//4,Q,Q+1,BAD],repeat=4):
        if not (x<=p<=z<=Q and b<=1):
            check(pick(p,x,z,b)==BAD)
            bad_pick+=1
    return dict(parents=len(cases),calls_per_valid_function=4*len(cases),
                extra_choices=counts,rejected=[bad_head,bad_pick],digest=log.hexdigest())


def records():
    allrows=[]
    for ix,h in enumerate(HASHES):
        payload=(ROOT/f"sample_batch{ix}.json").read_bytes()
        check(sha256(payload).hexdigest()==h)
        pack=json.loads(payload)
        frames=[json.loads(r)[2] for r in pack["scorer"].splitlines()]
        inputs=dict(frames[2][1])
        b={k:y for k,stamp,y in frames[4][1]}
        c={k:y for k,stamp,y in frames[6][1]}
        data={k:[a,b.get(k),c.get(k)] for k,a in inputs.items()}
        result=audit(pack["controller"],pack["actor"].encode(),pack["scorer"].encode(),data)
        check(len(result["rows"])==12 and len(result["invalid"])==12)
        for k,s,t in slots(ix):
            if k in result["rows"]:
                row=result["rows"][k]
                check(row["parent"]==3*Q//4)
                allrows.append([k,s,ix,row])
    check(len(allrows)==36)
    return allrows


def bounds(rows):
    data=[r["y"] for _,_,_,r in rows]
    p=F(3,4)
    def average(v):
        return sum(v,F())/len(v)
    def error(a,lo,hi):
        return sum(((hi if b else lo)-c)**2 for i,b,c in data if a==i)
    one=two=F()
    track=[]
    for a in (0,1):
        left=[c for i,b,c in data if a==i and not b]
        right=[c for i,b,c in data if a==i and b]
        lo=min(p,average(left)) if left else p
        hi=max(p,average(right)) if right else p
        lower=error(a,lo,p)
        upper=error(a,p,hi)
        one+=min(lower,upper)
        two+=error(a,lo,hi)
        track.append([len(left),sum(left),len(right),sum(right),lo,hi,lower,upper])
    return one/len(data),two/len(data),track


def score(rows,head,pick):
    values=[]
    for k,s,i,r in rows:
        a,b,c=r["y"]
        parent=r["parent"]
        pair=[head(parent,a,j) for j in (0,1)]
        v=pick(parent,*pair,b)
        check(pair==[Q//4,3*Q//4])
        values.append(dict(twin=F(v,Q),old=F(r["pred"],Q),parent=F(3,4),
                           jeffreys=F(2*a+2*b+1,6),b=F(b),y=c))
    n=len(rows)
    one,two,track=bounds(rows)
    report={k:sum((item[k]-item["y"])**2 for item in values)/n for k in ("twin","old","parent","jeffreys","b")}
    adopted=sum(v["twin"]!=v["parent"] for v in values)
    check(one>=two)
    return dict(n=n,mean={k:str(v) for k,v in report.items()},one=str(one),two=str(two),
                counts=[list(map(str,t)) for t in track],would_adopt=adopted)


def run(native):
    handles,head,pick=load(native)
    check(handles)
    tests=verify(head,pick)
    rows=records()
    summaries={"all":score(rows,head,pick)}
    for site in sorted({s for k,s,i,r in rows}):
        summaries["omit_"+site]=score([v for v in rows if v[1]!=site],head,pick)
    for i in range(3):
        summaries["batch_"+str(i)]=score([v for v in rows if v[2]==i],head,pick)
    return dict(test=tests,shadow=summaries)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
