"""Compare the historical prefix gate K to its frozen parents using common speaker laws."""
import hashlib
import json
from pathlib import Path

import numpy as np

import conditional_tail as fit
import exhaustive


HERE=Path(__file__).resolve().parent
RECIPE="7f0707aebfe12b4ef9ae74dd0fff51552a2a2468b0efc5b124c1bf52d24f1a45"
LAST="3097423822f267b5e9f96cf9b06d580be71e40800671671a28a39c76c16a9865"


def literal(data,m,k):
    counts=m@np.asarray(data["counts"])
    denom=np.maximum(1,counts)
    B=counts.sum(1)
    ratio=B/(m@np.asarray(data["requests"]))
    vals=[]
    X=np.asarray(data["change"])
    for j,indices in enumerate(fit.GROUPS):
        static=np.asarray(data["original"][j])
        def score(utility):
            q=(m@utility)/denom
            v=np.sum(counts*q*(1-q),axis=1)/B
            return ratio*v*(1-v)
        left=score(static)
        right=score(static+sum(X[i] for i in indices))
        middle=score(static+sum(k[i]*X[i] for i in indices))
        vals.append(np.column_stack((middle-left,right-left,middle-right)))
    return np.mean(vals,axis=0)


def summary(y,w):
    M=int(w.sum())
    ids=np.argsort(y)
    # Express weight in twentieths of a draw. Last observation may get a fraction.
    units=20*w[ids]
    used=np.minimum(units,np.maximum(0,M-np.cumsum(units)+units))
    if int(used.sum())!=M:
        raise ArithmeticError("tail mass")
    q=exhaustive.quantiles(y,w)
    return dict(lower=q["1/20"],interval=[q["1/40"],q["39/40"]],corrected=q["1/60"],
                tail=float(used@y[ids]/M),nonpositive=int(w[y<=0].sum()),total=M)


def stats(data,x):
    total=3*sum(data["requests"])
    return {key:float(sum(z*row[key] for z,row in zip(x,data["detail"]))/total)
            for key in ("word","audio","paid","net")}


def check_fit(data,recipe):
    # Independently evaluate each binary gate on all calibration resamples.
    m=fit.resample()
    maxima=[]
    bad=0
    seen=set()
    for row in recipe["vertices"]:
        x=np.asarray(row["x"])
        if not set(x.tolist()).issubset({0,1}):
            raise ArithmeticError("binary choice")
        seen.add(tuple(x))
        y=literal(data,m,x)[:,0]
        r=summary(y,np.ones(len(y),np.int64))
        paid=sum(z*t["paid"] for z,t in zip(x,data["detail"]))
        bad=max(bad,abs(paid-row["paid"]),abs(r["lower"]-row["q05"]),abs(r["tail"]-row["tail"]))
        maxima.append((-r["lower"],paid,x.tolist()))
    if (len(seen)!=32 or len(maxima)!=32 or bad>1.e-13 or min(maxima)[2]!=recipe["best_q"]["x"]
        or recipe["tail_x"]!=recipe["best_q"]["x"]):
        raise ArithmeticError("selection")
    return bad


def evaluate(name,pin,k):
    data=fit.table(name,pin)
    m=np.vstack([np.ones(12,int),fit.resample(),1-np.eye(12,dtype=int)])
    full=literal(data,m,k)
    curves=fit.Curves(data,m)
    alt=curves.value(k)[0]
    parent=curves.value(np.ones(5))[0]
    error=float(abs(np.column_stack((alt,parent,alt-parent))-full).max())
    baseline={"calibration":.00011246253250754026,"remaining":.00010746373882380052}
    if error>1.e-13 or abs(full[0,1]-baseline[name])>1.e-13:
        raise ArithmeticError("primary outcome")
    blocks=[(literal(data,counts,k),wt) for counts,wt in exhaustive.blocks(12)]
    law=np.vstack([a for a,b in blocks])
    w=np.concatenate([b for a,b in blocks])
    if len(w)!=1352078 or w.sum()!=12**12:
        raise ArithmeticError("multiplicities")
    scores={}
    for j,contrast in enumerate(("K-S","D-S","K-D")):
        y=full[1:-12,j]
        scores[contrast]=dict(delta=float(full[0,j]),deleted=[float(f(full[-12:,j])) for f in (min,max)],
                              sample=summary(y,np.ones(len(y),np.int64)),law=summary(law[:,j],w))
    details={k1:stats(data,v) for k1,v in (("K-S",k),("D-S",np.ones(5)),("K-D",k-1))}
    return dict(comparisons=scores,details=details,requests=sum(data["requests"]),support=data["detail"],
                check=error,pin=pin)


if __name__=="__main__":
    source=(HERE/"conditional_fit_v1.json").read_bytes()
    if hashlib.sha256(source).hexdigest()!=RECIPE:
        raise ValueError("rule lock")
    recipe=json.loads(source)
    error=check_fit(fit.table("calibration",fit.PIN),recipe)
    x=np.array(recipe["tail_x"])
    ans=dict(recipe=RECIPE,selection_error=error,certificate=fit.verify(recipe),
             calibration=evaluate("calibration",fit.PIN,x),remaining=evaluate("remaining",LAST,x))
    print(json.dumps(ans,allow_nan=False,sort_keys=True,indent=2))
