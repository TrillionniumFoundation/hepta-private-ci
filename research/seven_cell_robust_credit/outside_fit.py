"""Train and select on the public train split only. No access to the test directory."""
from collections import Counter
import csv
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from outside_hia import Modules,check,inputs,dot,trunc,rounded,H,Q,K,HERE

PROTOCOL="174f79777ab781b70f75c9ea486a74fdce8dae04"
SOURCE="6c1067e5a57161249b17289a565178dc7a3fb3ca"
TRAIN={"Hourly":"8c30294d79ac2b2f4c71b2769b74057d86143fbf","Weekly":"8760c8b31bba7da2d2e495ccb06909267a4b900a"}
SPECS={"Hourly":(414,24,48),"Weekly":(359,52,13)}
BASE=("last","smooth","ridge","season")
TRIAL=("routed","full")
FILES=("OUTSIDE_NOTE.md","outside_fit.py","outside_hia.py","outside_readout.hepta","outside_kernel.json",
       "OUTSIDE_PROTOCOL.md","forecast_hia_peer.py","forecast_hia_check.py","pair_peer.py",
       "forecast_hia_lock.json","candidate_peer.py","candidate_lock.json")


def blob(data):
    return sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def dump(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def hash_file(p):
    return sha256(p.read_bytes()).hexdigest()


def table(file,group,oid,tail):
    raw=file.read_bytes()
    check(blob(raw)==oid,"M4 file")
    rows=csv.reader(raw.decode("utf-8-sig").splitlines())
    next(rows)
    result={}
    for i,row in enumerate(rows):
        name=row[0]
        check(name==group[0]+str(i+1),"order and distinct IDs")
        while row and row[-1]=="":
            row.pop()
        check(len(row)>tail and (tail==80 or len(row)==1+tail),"length")
        check(all(x!="" for x in row[1:]),"contiguous")
        result[name]=[F(x) for x in row[-tail:]]
    check(len(result)==SPECS[group][0],"complete")
    return result


def level(value,center,scale):
    return round((value-center)*(4*Q)/scale)


def normalize(series):
    check(len(series)==80,"training tail")
    start=series[:16]
    center=sum(start)/16
    scale=max(abs(v-center) for v in start) or F(1)
    values=[level(v,center,scale) for v in series]
    denom=sum((a-b)**2 for a,b in zip(values,values[1:]))
    if not denom:
        check(len(set(series))==1,"training variation below resolution")
        denom=79*(4*Q)**2
    return values,center,scale,denom


def features(api,raw,old):
    clipped=max(-H,min(H,raw))
    return (clipped,inputs(clipped,old)),api.state(clipped,old)


def train(api,values):
    old=4*Q
    rows=[]
    for raw in values[16:47]:
        pair,old=features(api,raw,old)
        rows.append(pair)
    m=max(-H,min(H,values[47]))
    rows.append((m,inputs(m,old)))
    d,digest=api.proposal(rows)
    a,c=Q*Q//64,Q*Q//64
    b=x=y=xy=xx=0
    for ((m,phi),(next_m,_)) in zip(rows,rows[1:]):
        p,z=phi
        r=next_m-m
        a+=p*p
        b+=p*z
        c+=z*z
        x+=r*p
        y+=r*z
        g=dot(phi,d)
        xy+=r*g
        xx+=g*g
    determinant=a*c-b*b
    check(determinant>0,"ridge")
    ridge=[c*x-b*y,a*y-b*x,determinant]
    u=min(K,max(0,rounded(xy<<32,xx))) if xx else 0
    return dict(trace=old,d=list(d),rate=u,ridge=ridge,protocol=digest),rows


class Stream:
    def __init__(self,api,fit,history,season):
        self.api=api
        self.old=fit["trace"]
        self.fit=fit
        self.history=list(history)
        self.season=season
        self.pending=None

    def predict(self):
        check(self.pending is None,"must resolve outstanding forecast")
        now=self.history[-1]
        m=max(-H,min(H,now))
        phi=inputs(m,self.old)
        x,z,det=self.fit["ridge"]
        smooth=self.api.state(m,self.old)
        self.pending=smooth
        return dict(last=now,smooth=smooth,ridge=now+trunc(dot(phi,(x,z)),det),
                    season=self.history[-self.season] if len(self.history)>=self.season else now,
                    routed=now+self.api.read(phi,self.fit["d"],self.fit["rate"]),
                    full=now+self.api.read(phi,self.fit["d"],K))

    def reveal(self,value):
        # Move from t to t+1. The trace for t+1 now includes t, never t+1.
        check(self.pending is not None,"forecast before reveal")
        self.old=self.pending
        self.pending=None
        self.history.append(value)


def select(api,group,series):
    values,center,scale,denom=normalize(series)
    fit,rows=train(api,values)
    stream=Stream(api,fit,values[:48],SPECS[group][1])
    errors=Counter()
    common=Counter()
    proof=sha256()
    for i,target in enumerate(values[48:]):
        scores=stream.predict()
        proof.update(dump(scores))
        for k,p in scores.items():
            errors[k]+=(target-p)**2
            if i>=4 or group=="Hourly":
                common[k]+=(target-p)**2
        stream.reveal(target)
    best=min(BASE,key=errors.__getitem__)
    use=errors["routed"]<errors[best] and 20*errors["routed"]<=19*errors[best]
    other=min(BASE,key=common.__getitem__)
    alternate=common["routed"]<common[other] and 20*common["routed"]<=19*common[other]
    model=dict(fit=fit,common_base=other,common_adopt=alternate,old=stream.old,base=best,adopt=use,denom=denom,center=str(center),scale=str(scale),
               B=dict(errors),B_predictions=proof.hexdigest(),history=values)
    return model,rows


def run(api,src,dest):
    dest.mkdir()
    groups={}
    for group,train_id in TRAIN.items():
        data=table(src/(group+".csv"),group,train_id,80)
        result={}
        rates=Counter()
        choices=Counter()
        for name,series in data.items():
            model,_=select(api,group,series)
            result[name]=model
            choices[model["base"]]+=1
            u=model["fit"]["rate"]
            rates["zero" if not u else "full" if u==K else "interior"]+=1
        out=dest/(group+".json")
        out.write_bytes(dump(result))
        groups[group]=dict(count=len(result),raw=hash_file(src/(group+".csv")),train=train_id,
                           fit=hash_file(out),adopt=sum(m["adopt"] for m in result.values()),
                           rate=dict(rates),baselines=dict(choices))
    return dict(groups=groups,calls=dict(api.counts),code={p:hash_file(HERE/p) for p in FILES},
                protocol=PROTOCOL,source=SOURCE,installed=False,authority=False)


if __name__=="__main__":
    package,credit,extension,src,dest=(Path(n).resolve() for n in sys.argv[1:])
    api=Modules(package,credit,extension)
    try:
        print(json.dumps(run(api,src,dest),sort_keys=True,indent=2))
    finally:
        api.close()
