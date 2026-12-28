"""Audit the entire frozen panel by a second table implementation, then score."""
from collections import defaultdict
from pathlib import Path
import struct
import sys

from lag_data import TRAIN,SIZE,stations,month
from lag_predict import L,S,ARMS
from lag_native import NA,P
from room_data import check,digest,encode
from site_data import HERE,read

PIN="aa67d19765f6a64fd22903768f3d87f645dcebb5b4944565c25cbcccc3d4cb30"


def indices(previous,current,hour):
    if current==NA:
        coarse,b,r=6,27,0
    else:
        coarse=sum(x<=current for x in S)
        b=sum(x<=current for x in L)
        left=(0,)+L
        right=L+(600000,)
        r=sum(4*current>=(4-i)*left[b]+i*right[b] for i in [1,2,3])
    change=3 if NA in (previous,current) else 1+int(current>=previous+5000)-int(current+5000<=previous)
    return coarse,b,4*b+change,4*b+sum(hour>=x for x in (6,12,18)),4*b+r


def train(v):
    tables=[[[0,0] for _ in range(k)] for k in (7,28,112,112,112)]
    for i in range(TRAIN-1):
        if v[i+1]==NA:
            continue
        keys=indices(v[i-1] if i else NA,v[i],i%24)
        for table,key in zip(tables,keys,strict=True):
            table[key][0]+=1
            table[key][1]+=int(v[i+1]>=75000)
    return tables


def predict(tables,previous,current,hour):
    c,p,*children=[table[k] for table,k in zip(tables,indices(previous,current,hour),strict=True)]
    def kt(n,s):
        return (P*(2*s+1)+n+1)//(2*n+2)
    a,b=kt(*c),kt(*p)
    x=P//2 if current==NA else P*int(current>=75000)
    return [(P*s+32*b+(n+32)//2)//(n+32) for n,s in children]+[b,a,x,P//2]


def check_outputs(source,frozen):
    data=read(frozen/"freeze.json")
    check(digest(encode(data))==PIN and data==read(HERE/"lag_freeze.json") and
          digest(source.read_bytes())==data["source"] and list(ARMS)==data["arms"],"sealed run")
    for name,r in data["records"].items():
        for suffix,field in (("state","state"),("bin","outputs")):
            check(digest((frozen/(name+"."+suffix)).read_bytes())==r[field],"frozen order")
    return data


def verify_panel(source,frozen,data):
    results={}
    for name,signature,v in stations(source):
        r=data["records"][name]
        check(r["signature"]==signature,"station")
        tables=train(v[:TRAIN])
        check(sum(n for n,s in tables[0])==r["train"],"training")
        b=b"".join(struct.pack("<HH",n,s) for tbl in tables for n,s in tbl)
        check(b==(frozen/(name+".state")).read_bytes(),"packed table")
        raw=(frozen/(name+".bin")).read_bytes()
        counts=r["native"]["calls"]
        t=data["starts"]
        check(counts==dict(niche_word=r["train"]*5+2*t,lag_code=r["train"]+t,
                           lag_shrink=3*t) and not r["native"]["rejected"],"calls")
        forecasts=[]
        for i in range(TRAIN,SIZE-1):
            ans=predict(tables,v[i-1],v[i],i%24)
            check(ans==list(struct.unpack_from("<7I",raw,(i-TRAIN)*28)),"forecast")
            forecasts.append(ans)
        check(len(forecasts)==t and len(raw)==t*28,"no suffix")
        results[name]=(forecasts,v)
    check(set(results)==set(data["records"]),"all outputs first")
    return results


def start():
    # [all, answered, positives, losses, hits, ties, square, cross, gained, lost]
    return [0,0,0,[0]*7,[0]*7,[0]*7,0,0,[0]*7,[0]*7]


def record(a,ps,target):
    a[0]+=1
    for j,p in enumerate(ps):
        a[5][j]+=int(p==P//2)
    if target==NA:
        return
    a[1]+=1
    y=int(target>=75000)
    a[2]+=y
    good=[(p>=P//2)==y for p in ps]
    for j,p in enumerate(ps):
        a[3][j]+=(p-P*y)**2
        a[4][j]+=int(good[j])
        a[8][j]+=int(good[0] and not good[j])
        a[9][j]+=int(good[j] and not good[0])
    diff=ps[0]-ps[3]
    a[6]+=diff**2
    a[7]+=2*diff*(ps[3]-P*y)


def score(source,frozen):
    data=check_outputs(source,frozen)
    verified=verify_panel(source,frozen,data)
    out={}
    for name,(preds,v) in verified.items():
        by=defaultdict(start)
        for i,answers in enumerate(preds,TRAIN):
            record(by[month(i)],answers,v[i+1])
        out[name]=dict(by)
    check_outputs(source,frozen)
    return dict(freeze=PIN,records=out)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(score(*map(Path,sys.argv[1:]))))
