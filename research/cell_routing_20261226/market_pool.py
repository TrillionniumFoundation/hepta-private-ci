"""Monotone participation across pooled historical tasks. No settlement authority."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from massive_panel import body,require

ROOT=Path(__file__).resolve().parent
BASE="t_seen"
PEOPLE=(1,2,4,8)
STATES=tuple(range(1,16))
IDS=tuple((s,p) for s in STATES for p in PEOPLE if p&s)
NAMES=("dev","t_new","t_seen","v_new","v_seen","fourth_new","fourth_seen")
SOURCE="f8e054f4b438a8a229c3200084dc0d9ba290fa42"
INPUT="536cdefdc21ec419b06ac7d60504c3ee742efa5125421e500b9bd07325d8658e"
PINS={"arrival_fourth.json":"ee94c2dbe9730d95a71490f5ff53099b326be608f6886344d85dc35a9c8c5d33",
      "exit_floor.json":"7d0c7876491c5c6b70e639becb17e5419d2c5a6a878daa0fa068d8cd61e05023",
      "local_price.json":"57778dd60914fdc53ccaeba564b3c1a4b7393da70ffaac38a30427e91f5d253b"}


def import_public(folder):
    raw={}
    for k,pin in PINS.items():
        payload=(folder/k).read_bytes()
        require(sha256(payload).hexdigest()==pin,"public identity")
        raw[k]=json.loads(payload)
    priors=raw["local_price.json"]["prices"]
    tables={"dev":priors["development"]}
    for name,row in {**priors["tests"],"fourth":raw["arrival_fourth.json"]["fixed"]}.items():
        for lang,v in row.items():
            tables[name+"_"+lang]=v
    floors=raw["exit_floor.json"]["panels"]
    require(set(tables)==set(floors)==set(NAMES),"panels")
    return dict(source=SOURCE,pins=PINS,worth={k:t["worth"] for k,t in tables.items()},
                floor={k:t["conditional_floor"] for k,t in floors.items()})


def budget(v):
    return (v[13]-v[12])+(v[11]-v[3])-v[9]


def read():
    raw=(ROOT/"market_pool_inputs.json").read_bytes()
    require(sha256(raw).hexdigest()==INPUT,"pinned games")
    data=json.loads(raw)
    require(data["source"]==SOURCE and data["pins"]==PINS,"identity")
    v=data["worth"]
    f={k:F(t) for k,t in data["floor"].items()}
    require(set(v)==set(f)==set(NAMES),"panel set")
    for k,w in v.items():
        require(len(w)==16 and all(type(i) is int and i>=0 for i in w)
                and w[0]==0 and all(w[i]==0 for i in PEOPLE) and f[k]>=0,"game")
        require(all(w[s]<=w[s|j] for s in STATES for j in PEOPLE),"disposal")
        require(budget(w)==-2 if k==BASE else budget(w)>0,"cone")
    return v,f


def validate(w,floor,loss,x):
    require(len(x)==32 and set(x)==set(IDS) and min(x.values())>=0 and floor>=0 and loss>=0,
            "coordinates")
    differences=[]
    for s in STATES:
        members=[p for p in PEOPLE if s&p]
        require(sum(x[s,p] for p in members)==w[s],"efficiency")
        for sub in STATES:
            if not sub&~s:
                require(sum(x[s,p] for p in members if sub&p)>=w[sub],"exit")
        for p in members:
            require(len(members)<3 or x[s,p]>=floor,"floor")
            differences.extend(x[s,p]-x[s|j,p] for j in PEOPLE if not j&s)
    require(len(differences)==48 and max([F(0),*differences])==loss and
            loss==max(F(0),-budget(w)/F(2)),"tight loss")


def blend(v,f,weights):
    require(set(weights)<=set(NAMES) and
            all(type(q) in (int,F) and q>=0 for q in weights.values()),"nonnegative mixture")
    return ([sum((F(v[k][s])*q for k,q in weights.items()),F()) for s in range(16)],
            sum((f[k]*q for k,q in weights.items()),F()))


def rays(v):
    for k in NAMES:
        yield k,{k:F(1)}
        if k!=BASE:
            yield k+"+"+BASE,{k:F(1),BASE:F(budget(v[k]),2)}


def verify(certificate):
    v,f=read()
    require(set(certificate)=={k for k,_ in rays(v)},"all rays")
    result={}
    for name,weights in rays(v):
        w,h=blend(v,f,weights)
        x=dict(zip(IDS,map(F,certificate[name]),strict=True))
        validate(w,h,F(name==BASE),x)
        result[name]=x
    return result


def distribute(v,f,basis,weights):
    w,h=blend(v,f,weights)
    demand=F(weights.get(BASE,0))
    cover=sum((F(weights.get(k,0))*budget(v[k])/2 for k in NAMES if k!=BASE),F())
    fraction=min(F(1),demand/cover) if cover else F(0)
    loss=demand-fraction*cover
    coefficients={BASE:loss}
    for k in NAMES:
        if k!=BASE:
            coefficients[k]=F(weights.get(k,0))*(1-fraction)
            coefficients[k+"+"+BASE]=F(weights.get(k,0))*fraction
    x={i:sum(q*basis[k][i] for k,q in coefficients.items()) for i in IDS}
    validate(w,h,loss,x)
    return dict(loss=str(loss),budget=str(budget(w)),floor=str(h),worth=str(w[15]),
                allocation=list(map(str,x.values())))


if __name__=="__main__":
    if len(sys.argv)==2:
        result=import_public(Path(sys.argv[1]))
    else:
        values,floors=read()
        basis=verify(json.loads((ROOT/"market_pool_basis.json").read_bytes()))
        result={k:distribute(values,floors,basis,{name:F(q) for name,q in row.items()})
                for k,row in json.load(sys.stdin).items()}
    sys.stdout.buffer.write(body(result)+b"\n")
