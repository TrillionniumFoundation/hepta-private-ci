"""Exact two-observation minimax pricing on the published outward score bounds."""
from fractions import Fraction as R
import json
from pathlib import Path
from verify_spoken import read,sources,require,sha

Q=1<<24
TYPES=("constant","recursive")
ACCURACY=[R(1,2),R(3,4),R(9,10),R(1)]


def minimum(mat,q,units=Q):
    # t = total probability units assigned to the fixed criterion over both signals.
    # Exchange toward the correct signal on each side until one order hits its box.
    def objective(t):
        i=min(units,t)
        j=max(0,t-units)
        p=(q*i+(1-q)*j)/units
        r=((1-q)*i+q*j)/units
        a=p*mat[0][0]+(1-p)*mat[0][1]
        b=r*mat[1][0]+(1-r)*mat[1][1]
        return max(a,b),a-b,i,j
    require(mat[0][0]<mat[0][1] and mat[1][0]>mat[1][1] and R(1,2)<=q<=1)
    lo,hi=0,units*2
    while hi-lo>1:
        m=(lo+hi)//2
        if objective(m)[1]<=0:
            hi=m
        else:
            lo=m
    v,_,a,b=min(objective(lo),objective(hi))
    return v,a,b


def quote(row):
    t=row["supports"]
    sep=sum(R(t[k]["integer"][k][0])for k in TYPES)/2-R(t["joint"]["upper"])
    require(sep>0)
    gap=[[R(t[k]["upper"])-R(t[action]["integer"][k][0])for action in TYPES]for k in TYPES]
    require(all(v>=0 for line in gap for v in line))
    ans=[]
    for q in ACCURACY:
        u,i,j=minimum(gap,q)
        lower=2*(1-q)*sep
        require(0<=lower<=u)
        ans.append(dict(signal=str(q),fixed_units=[i,j],lower=float(lower),upper=float(u),
                        guaranteed_quote=float(max(R(0),sep-u)),surplus=float(sep-u)))
    return ans


def compute():
    names=["ELICIT.md","elicit.py","fluid-word.json","two-word.json"]
    result={}
    for name in ("fluid","two"):
        a=read(name+"-word.json")
        sources(a)
        result[name]=[quote(x) for x in a["rows"]]
    return dict(sources={k:sha(k)for k in names},orders=result)


if __name__=="__main__":
    with Path("elicit-orders.json").open("x")as f:
        json.dump(compute(),f,sort_keys=True,allow_nan=False,indent=2)
        print(file=f)
