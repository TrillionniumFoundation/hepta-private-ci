from fractions import Fraction as F
from math import lcm

import numpy as np

from stream_owner import require
from ..direct_outcome.fit import DESIGNS,DIM,PENALTY,centered,exact,examples,unpack
from ..direct_moments.replay import tick,delta


PRICES = (0,1,10)
PRIMARY = 10


def signed(x,y,z,origin,alternate):
    """Solve the signed normal equations and independently verify the response identity."""
    a = np.column_stack((x,np.ones(len(x),np.int64)))
    mat = a.T@a+np.diag([PENALTY]*DIM+[0])
    b = a.T@(z-y)
    work = [[F(int(c)) for c in row] for row in np.column_stack((mat,b))]
    for i,row in enumerate(work):
        require(row[i]>0,"positive pivot")
        for j in range(i+1,len(work)):
            if work[j][i]:
                ratio = work[j][i]/row[i]
                for pos in range(i,len(row)):
                    work[j][pos] -= ratio*row[pos]
    solution = [F(0)]*len(work)
    for i in reversed(range(len(work))):
        row = work[i]
        solution[i] = (row[-1]-sum(row[j]*solution[j] for j in range(i+1,len(work))))/row[i]
    check = centered(x,z-y)
    target = [F(u,alternate[1])-F(v,origin[1]) for u,v in zip(alternate[0],origin[0],strict=True)]
    require(solution==target and max(abs(float(w)-v) for w,v in zip(target,check,strict=True))<1e-10,
            "contrast")
    denom = lcm(*(w.denominator for w in solution))
    return [[int(w*denom) for w in solution],denom]


def aligned(first,other):
    paid = []
    for a,b in zip(first,other,strict=True):
        require((a["task"],a["trial"])==(b["task"],b["trial"]),"pair alignment")
        paid.append({"bits":a["bits"],"success":b["success"]})
    return paid


def fit(arms,second,earlier):
    metadata,models,times = {},{},{}
    paired = [aligned(a,b) for a,b in zip(arms,second,strict=True)]
    for key in DESIGNS:
        start = tick()
        x,y = examples(key,arms,False)
        alternate_input,z = examples(key,paired,False)
        require(np.array_equal(x,alternate_input),"privileged alternate input")
        projected = tick()
        origin,other = [list(exact(x,r)) for r in (y,z)]
        require(origin==earlier[key]["fitted"],"earlier forecast")
        separate = tick()
        difference = signed(x,y,z,origin,other)
        solved = tick()
        models[key] = dict(y=origin,z=other,difference=difference,constant=[int((z-y).sum()),len(y)])
        metadata[key] = dict(n=len(y),labels=2*len(y),flags=3*len(y),
                             current=int(y.sum()),alternate=int(z.sum()))
        times[key] = dict(prepare=delta(start,projected),two_fits=delta(projected,separate),
                          direct_and_audit=delta(separate,solved))
    return dict(models=models,costs=metadata),times


def output(bits,model):
    nums,denom = model
    return F(sum(c*v for c,v in zip(nums,(*unpack(bits),1),strict=True)),denom)


def forecasts(first,models):
    rows = {}
    for key,params in models.items():
        values = []
        for trial in first:
            x = trial["bits"]
            if x is None:
                values.append(None)
                continue
            y,z,q = [output(x,params[name]) for name in ("y","z","difference")]
            require(z-y==q,"unclipped scores")
            clip = lambda p:min(F(1),max(F(0),p))
            values.append((q,clip(z)-clip(y),clip(y)))
        rows[key] = values
    return rows


def decisions(raw,models,price):
    require(price in PRICES,"switch price")
    c = F(price,100)
    choices = {}
    for key,values in raw.items():
        choices[key] = [v is not None and v[0]>c for v in values]
        choices[key+"_clipped"] = [v is not None and v[1]>c for v in values]
    for key in ("mix","mix16"):
        choices[key+"_risk"] = [v is not None and 2*v[2]<1 for v in raw[key]]
    commit = F(*models["mix"]["constant"])>c
    available = [v is not None for v in raw["mix"]]
    choices["constant"] = [commit and v for v in available]
    choices["always"] = available
    choices["never"] = [False]*len(available)
    return {k:np.asarray(s,int).reshape(-1,4) for k,s in choices.items()}
