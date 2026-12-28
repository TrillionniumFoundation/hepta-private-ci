"""Recreate the forecast commitments with an integer scorer independent of the HIA loader."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import base64
import json
import sys
import zlib

from lineage_source import check,wire,digest
from reg64_clock import calendar,IDS

HERE=Path(__file__).resolve().parent
Q=2**32
M=2**28
COST=3*(1<<46)
PIN="32b9b840c2857d7fd34f8b5f718a746087a9023d18ac3b11f99d9d218f16d39e"


def read(path):
    return json.loads((HERE/path).read_bytes())


def rnd(x,y):
    a,b=divmod(x,y)
    return a+int(2*b>=y)


def pred(bits,table,group,cap):
    n=0
    while True:
        # Derive summary statistics anew from contiguous chronological slices.
        h=bits[192-3*n:192]
        i=sum(a==b==c for a,b,c in zip(h[::3],h[1::3],h[2::3]))
        j=sum(a==c!=b for a,b,c in zip(h[::3],h[1::3],h[2::3]))
        k=n-i-j
        if cap is not None:
            stop=n==cap
        else:
            pos=10*(group*2145+n*(n+1)//2+i)+6
            l,r=table[pos:pos+2]
            stop=j<l or j>r
        if stop:
            break
        n+=1
        check(n<=64)
    d=25**i*9**j*30**k
    s=28**i*12**j*24**k
    prior=rnd(M*(d*(16-group)+s*group),16*(d+s))
    first,second,last=bits[192:]
    count=first+second+last
    x=prior*(3+2*int(first==second))*(3+2*int(second==last))
    y=(M-prior)*(3**count+3**(3-count))
    nxt=rnd(M*x,x+y)
    ratio=3**count+3**(3-count)
    expect=nxt*(3+2*last)*ratio+(M-nxt)*2*(3**(count+1)+3**(3-count))
    score=rnd(Q*expect,M*8*ratio)
    return [score,n,i,j,prior,nxt]


def recreate(bits,table):
    check(len(bits)==195)
    best=pred(bits,table,1,None)
    out={"gate":best[:2],"no_mismatch":pred(bits,table,0,None)[:2],
         "reset":pred(bits,table,1,0)[:2],"fixed64":pred(bits,table,1,64)[:2],
         "always":[Q,0],"never":[0,0],"last":[bits[-1]*Q,0],"half":[Q//2,0]}
    for word,n in (("all",64),("twelve",3),("same",best[1]),("three",0)):
        seq=bits[-3*n-3:]
        changes=Counter(zip(seq[:-1],seq[1:]))
        for tag,a,b in (("rate",seq.count(1),seq.count(0)),
                        ("markov",changes[seq[-1],1],changes[seq[-1],0])):
            out[tag+"_"+word]=[rnd(Q*(a*2+1),2*(a+b+1)),n]
    return {"methods":out,"state":best[2:]}


def rebuild(rows,values,table):
    available={}
    for r,y in zip(rows,values,strict=True):
        available[r["id"]]=int(y=="success")
    records={}
    for w in sorted(IDS):
        group=[a for a in rows if a["workflow_id"]==w]
        stream=[]
        for target in group:
            h=sorted((a for a in group if a["updated_at"]<target["created_at"]
                      and a["head_sha"]!=target["head_sha"]),
                     key=lambda x:(x["created_at"],x["id"]),reverse=True)
            if len(h)<195:
                continue
            usable=[available[a["id"]] for a in reversed(h[:195])]
            stream.append([target["id"],recreate(usable,table)])
        check(len(stream)==304)
        records[w]=stream
    return records


def commitments(records):
    w={str(k):{"trace":digest(v),"n":len(v),"rows":[digest(a)[:32] for a in v]}
       for k,v in records.items()}
    return {"workflows":w,"all":digest(records)}

def score(part,y):
    if not part:
        return None
    units={}
    raw={}
    paid={}
    for name in sorted(part[0][1]["methods"]):
        sq=groups=0
        for rid,row in part:
            q,n=row["methods"][name]
            sq+=(q-int(y[rid]=="success")*Q)**2
            groups+=n
        units[name]=[str(sq),groups]
        raw[name]=sq
        paid[name]=sq+groups*COST
    check(all(units[k][1]==units["gate"][1] for k in ("rate_same","markov_same")))
    check(len(units)==16)
    count=len(part)
    rate=lambda v:rnd(10**12*v,count*Q**2)
    minus=[k for k in paid if k!="gate" and paid["gate"]>=paid[k]]
    order=sorted(paid,key=lambda k:(paid[k],k))
    return dict(n=count,conclusions=Counter(y[rid] for rid,row in part),sums=units,
                brier={k:rate(v) for k,v in raw.items()},paid={k:rate(v) for k,v in paid.items()},
                wins_all=not minus,not_beaten=minus,best=[k for k in order if paid[k]==paid[order[0]]])


def main():
    pin=read("reg64_receipt.json")
    check(pin["plan"]=="71c6ed43210cf82fa8791d20d5a9264346efc43c")
    rows=calendar()
    outcomes=read("reg64_outcomes.json")
    check(digest(outcomes)==pin["conclusion_vector_sha256"])
    saved=read("reg64_lock.json")
    check(digest(saved)==pin["forecast_sha256"])
    packed=read("reg63_table.json")
    table=zlib.decompress(base64.b64decode(packed["data"],validate=True))
    check(sha256(table).hexdigest()==PIN and len(table)==107250)
    records=rebuild(rows,outcomes,table)
    check(commitments(records)==saved)
    y={r["id"]:s for r,s in zip(rows,outcomes,strict=True)}
    gate=True
    detail={}
    for w,z in records.items():
        folds=[score(z[:i]+z[i+76:],y) for i in range(0,len(z),76)]
        full=score(z,y)
        gate&=all(a["wins_all"] for a in folds+[full])
        sens=score([item for item in z if y[item[0]]!="cancelled"],y)
        hist=Counter(row["methods"]["gate"][1] for rid,row in z)
        limits=[row["methods"]["gate"][0] for rid,row in z]
        detail[w]=dict(all=full,without=folds,exclude_cancel=sens,hist=hist,
                       extrema=[min(limits),max(limits)],qsum=sum(limits))
    check(len(detail)==2)
    return dict(verified=digest(records),passed=gate,out=detail,scale=10**12)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
