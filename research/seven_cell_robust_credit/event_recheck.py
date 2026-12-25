"""Independent forecast arithmetic. No training, scoring or native imports."""
import csv
from fractions import Fraction as R
from hashlib import sha256
import itertools
import json
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent
Q=16777216
LIMIT=8*Q
FAMILIES=("direct","every","periodic","event")


def require(b):
    if not b:
        raise ValueError("countercheck")


def load(name):
    return json.loads((BASE/(name+".json")).read_bytes())


def rounded(x):
    return int(x+(R(-1,2) if x<0 else R(1,2)))


def source(root,key,meta):
    path=root/meta["package"]/(key+".csv")
    require(sha256(path.read_bytes()).hexdigest()==meta["raw"])
    with path.open() as f:
        values=[R(row[meta["field"]]) for row in itertools.islice(csv.DictReader(f),640)]
    a=len(values)*2//5
    lo,hi=min(values[:a]),max(values[:a])
    truth=[(2*v-hi-lo)/(2*hi-2*lo) for v in values]
    return truth,[max(-LIMIT,min(LIMIT,rounded(z*Q))) for z in truth]


def shrink(old,new,tau):
    value=tau*old+new
    return value//(tau+1) if value>=0 else -((-value)//(tau+1))


def assess(x,target,info,row):
    key,opt,tau=row["option"]
    period=info["period"]
    preds=[]
    paid=[]
    states=[]
    m=z=x[0]
    for t,v in enumerate(x):
        cost=0
        lag=[x[max(t-i,0)] for i in range(4)]
        if key in ("last","slope","phase"):
            def predict(h):
                if key=="last":
                    return v
                if key=="slope":
                    return v+h*(v-lag[1])
                at=t+h
                while at>t:
                    at-=period
                return v if at<0 else x[at]
            pred=[predict(h) for h in [1,4]]
        else:
            if key=="ridge":
                u=lag
            else:
                write=key in ("every","ema") or (key=="event" and not (v-opt<=m<=v+opt)) or (
                    key=="periodic" and t%opt==0)
                if write:
                    m=v
                if t:
                    cost=1 if key=="ema" else 4+2*int(write)+int(key=="event")
                    z=shrink(z,m,tau)
                else:
                    cost=0 if key=="ema" else 5
                u=[v-z] if key=="ema" else [v-z,v-m]
            pred=[v+rounded(R(sum(p*q for p,q in zip(coefs,[Q]+u,strict=True)),Q))
                  for coefs in row["weights"]]
        preds.append(pred)
        paid.append(cost)
        states.append(m)
    a,b,n=(info[k] for k in ("a","b","n"))
    def test(start,end):
        times=range(start,end-4)
        loss=sum((R(preds[t][j],Q)-target[t+h])**2 for j,h in enumerate((1,4)) for t in times)
        return loss/(4*len(times)),sum(paid[t] for t in times)
    require(float(test(a,b)[0])==row["loss"])
    return test(b,n),preds,states


def minimum(before,xt,radius):
    # dp state: last actual retained value. A voluntary write can be useful.
    # Equal values with different histories have the same future tracking set.
    dp={before:0}
    for v in xt:
        overwrite=min(dp.values())+1
        dp={m:c for m,c in dp.items() if abs(m-v)<=radius}
        dp[v]=min(dp.get(v,overwrite),overwrite)
    return min(dp.values())


def totals(root):
    fit=load("event_lock")
    run=load("event_score")
    cases={}
    for name,meta in load("event_inputs").items():
        record=fit["sources"][name]
        observed=run["sources"][name]
        info=observed["info"]
        truth,x=source(root,name,meta)
        b,n=info["b"],info["n"]
        price=R(record["normalizer"])/200
        result={}
        for family in FAMILIES:
            config=record["choices"][family]
            (loss,calls),pred,states=assess(x,truth,info,config)
            now=observed["scores"][family]
            require(float(loss)==now["loss"] and calls==now["calls"])
            raw=json.dumps(pred[b:n-4],separators=(",",":")).encode()
            require(sha256(raw).hexdigest()==now["prediction"])
            result[family]=loss/(200*price)+R(calls,200*(n-b-4))
            require(float(result[family])==now["scaled"][1])
        current=result[record["winner"]]-result["direct"]
        r=config["option"][1]
        best=minimum(states[b-1],x[b:n-4],r)
        require(best<=now["writes"])
        cases[name]=dict(selected_minus_direct=float(current),writes=now["writes"],tracking_min=best,
                         one_clipped_input=[i for i,z in enumerate(truth) if abs(rounded(z*Q))>LIMIT])
    delta=sorted(p["selected_minus_direct"] for p in cases.values())
    return dict(sources=cases,mean=sum(delta)/len(delta),wins=sum(v<0 for v in delta),
                ties=delta.count(0),losses=sum(v>0 for v in delta),
                drop_best=sum(delta[1:])/11,drop_best_two=sum(delta[2:])/10,
                voluntary_minimum=sum(p["tracking_min"] for p in cases.values()),
                cases_checked=len(cases)*len(FAMILIES))


if __name__=="__main__":
    print(json.dumps(totals(Path(sys.argv[1])),sort_keys=True,indent=2))
