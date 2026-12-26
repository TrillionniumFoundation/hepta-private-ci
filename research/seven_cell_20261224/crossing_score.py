"""A second table implementation, readback against both partition files and paired counts."""
from collections import defaultdict
from contextlib import ExitStack
import gzip
import os
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from crossing_fit import ARMS,STRIDE,data
from lag_data import TRAIN,SIZE,month
from lag_native import NA,P
from lag_predict import L,S
from room_data import check,digest,encode
from site_data import HERE,read

PIN="4b8ea29cfd0e9bd5629e6df3edea4e631ea6d31d91c1daa5a1f394572843284b"
STREAM=struct.Struct("<QII")


def keys(a,x,i,k):
    high=75000*k
    if x==NA:
        c,b,child=6,27,0
    else:
        c=sum(x>=z*k for z in S)
        b=sum(x>=z*k for z in L)
        lo=((0,)+L)[b]*k
        hi=(L+(600000,))[b]*k
        child=sum((4-j)*lo+j*hi<=4*x for j in (1,2,3))
    if NA in (a,x):
        change=turn=3
    else:
        change=1+(x-a>=5000)-(a-x>=5000)
        # A move towards the *other side* can be on either side of a tie.
        if x>=high:
            turn=0 if x>=a else 1 if a-x<=x-high else 2
        else:
            turn=0 if x<=a else 1 if x-a<high-x else 2
    h=i%24
    return c,b,4*b+turn,4*b+change,4*b+sum(h>=v for v in (6,12,18)),4*b+child


def reconstruct(v,k):
    tables=[[[0,0] for _ in range(size)] for size in (7,28,112,112,112,112)]
    for j,x in enumerate(v[:TRAIN-1]):
        y=v[j+1]
        if y==NA:
            continue
        for t,z in zip(tables,keys(v[j-1] if j else NA,x,j,k),strict=True):
            t[z][0]+=1
            t[z][1]+=int(y>=75000*k)
    return tables


def evaluate(tables,a,x,i,k):
    ids=keys(a,x,i,k)
    c,b,*others=[t[z] for t,z in zip(tables,ids,strict=True)]
    def mean(n,s):
        return ((2*s+1)*P+n+1)//(2*n+2)
    base=mean(*b)
    child=[(s*P+32*base+(n+32)//2)//(n+32) for n,s in others]
    now=P//2 if x==NA else P*int(x>=75000*k)
    movement=now if NA in (a,x) else P*int(x-a>=75000*k-x)
    return tuple([*child,base,mean(*c),now,P//2,movement])


def verified(source,frozen):
    identity=frozen/"crossing_freeze.json"
    meta=read(identity)
    check(identity.read_bytes()==(HERE/identity.name).read_bytes() and digest(encode(meta))==PIN
          and meta["arms"]==list(ARMS) and meta["starts"]==SIZE-TRAIN-1,"published forecasts")
    panel={}
    for station,k,v in data(source):
        label=f"{station}_{k}"
        item=meta["records"][label]
        tables=reconstruct(v,k)
        buf=b"".join(struct.pack("<HH",n,s) for t in tables for n,s in t)
        check(buf==(frozen/(label+".state")).read_bytes() and digest(buf)==item["state"]
              and sum(n for n,s in tables[0])==item["train"],"all counts")
        raw=(frozen/(label+".bin")).read_bytes()
        check(digest(raw)==item["outputs"] and len(raw)==meta["starts"]*STRIDE,"forecast identity")
        for j,ps in enumerate(struct.iter_unpack("<9I",raw),TRAIN):
            check(ps==evaluate(tables,v[j-1],v[j],j,k),"reconstructed probability vector")
        panel[label]=(v,k,raw)
    check(len(panel)==24 and set(panel)==set(meta["records"]),"entire panel before scoring")
    return panel


def row():
    # Starts, valid, high, squared errors, actual reads, hit corrections, hit regressions.
    return [0,0,0]+[[0]*9 for _ in range(4)]


def serve(v,k,raw):
    records=defaultdict(row)
    contingency=[[[0,0] for _ in range(112)] for _ in range(4)]
    instances=SIZE-TRAIN-1
    with TemporaryDirectory() as d,ExitStack() as stack:
        files=[]
        for side in (0,1):
            f=Path(d)/f"partition-{side}"
            with f.open("xb") as h:
                for t,y in enumerate(v[TRAIN+1:]):
                    hit=y!=NA and int(y>=75000*k)==side
                    h.write(STREAM.pack(t,side,int(hit)))
            files.append(stack.enter_context(f.open("rb")).fileno())
        for t,ps in enumerate(struct.iter_unpack("<9I",raw)):
            i=t+TRAIN
            answer=v[i+1]
            known=answer!=NA
            truth=int(answer>=75000*k) if known else None
            r=records[month(i)]
            r[0]+=1
            r[1]+=int(known)
            r[2]+=truth or 0
            if known:
                for table,key in zip(contingency,keys(v[i-1],v[i],i,k)[2:],strict=True):
                    table[key][truth]+=1
            ok0=(ps[0]>=P//2)==truth
            for j,prob in enumerate(ps):
                first=int(prob>=P//2)
                found=None
                for side in (first,1-first):
                    payload=os.pread(files[side],STREAM.size,STREAM.size*t)
                    key,which,hit=STREAM.unpack(payload)
                    check(key==t and which==side and hit in (0,1),"read identity")
                    r[4][j]+=1
                    if hit:
                        found=side
                        break
                check(found==truth,"answer or unknown")
                if known:
                    r[3][j]+=(prob-truth*P)**2
                    ok=first==truth
                    r[5][j]+=int(ok0 and not ok)
                    r[6][j]+=int(ok and not ok0)
    check(sum(r[0] for r in records.values())==instances,"coverage")
    return dict(months=dict(records),children=contingency)


def run(source,frozen,dest):
    panel=verified(source,frozen)
    measurements={label:serve(*args) for label,args in sorted(panel.items())}
    raw=encode(dict(freeze=PIN,arms=ARMS,measurements=measurements))
    with dest.open("xb") as out:
        out.write(gzip.compress(raw,mtime=0))
    print(len(raw),digest(raw),dest.stat().st_size,digest(dest.read_bytes()))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
