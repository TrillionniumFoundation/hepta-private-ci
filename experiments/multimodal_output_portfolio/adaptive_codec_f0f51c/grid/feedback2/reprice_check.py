"""Check reported recursive-value contrasts locally with Python + NumPy only.

Run from any directory. The portable tables contain actor-cell totals only.
They cannot verify earlier collection, blinding, file decoding or model training.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


ROOT=Path(__file__).resolve().parent
RESULT={5:"estimates_v1.json",6:"repeat_outcomes_v1.json",7:"last_outcomes_v1.json"}
SEEDS=("17HS","71HS","131HS")
BOOT={5:814721,6:815081,7:815321}
FAMILIES={5:{"S","D","E"},6:{"G-D","G-J2","D-S"},7:{"D-S"}}


def value(count,amount):
    # One column per (person, initial group, environment cell) has already
    # integrated branch and failure randomness. Empty cells receive zero mass.
    x=amount/np.maximum(count,1)
    by_group=count.reshape(-1,4,4).sum(2)
    inside=(amount*(1-x)).reshape(-1,4,4).sum(2)/np.maximum(by_group,1)
    return np.sum(by_group*inside*(1-inside),axis=1)/np.sum(by_group,axis=1)


def verify(panel):
    if panel["version"]!=1:
        raise ValueError("unsupported table")
    number=panel["number"]
    source=(ROOT/RESULT[number]).read_bytes()
    if hashlib.sha256(source).hexdigest()!=panel["results"]:
        raise ValueError("reported result changed")
    result=json.loads(source)
    if (panel["bootstrap"]!=BOOT[number] or result["boot"]!=BOOT[number]
        or result["draws"]!=32768 or set(result["contrasts"])!=FAMILIES[number]
        or set(panel["plans"])!=set(SEEDS)):
        raise ValueError("comparison family")
    rows=np.array(panel["rows"],float)
    n=np.array(panel["counts"])
    if (rows.ndim!=2 or rows.shape[1]!=16 or not np.isfinite(rows).all()
        or n.shape!=(12,16) or n.dtype.kind not in "iu" or np.any(n<0)
        or np.any(n.sum(1)<=0) or n.sum()!=result["requests"]):
        raise ValueError("table structure")
    draws=np.random.default_rng(BOOT[number]).integers(12,size=(32768,12))
    weights=np.vstack([np.ones(12,int),np.stack([(draws==a).sum(1) for a in range(12)],1),
                       np.ones((12,12),int)-np.eye(12,dtype=int)])
    count=weights@n
    worst=[]
    def check(a,b):
        err=np.abs(np.array(a)-np.array(b))
        if not np.all(np.isfinite(err)) or np.max(err)>2e-13:
            raise ArithmeticError("numerical mismatch")
        worst.append(float(np.max(err)))
    cache={}
    answers=[]
    used=set()
    for seed in SEEDS:
        found={}
        for key,idx in panel["plans"][seed].items():
            if len(idx)!=12 or any(type(j) is not int or not 0<=j<len(rows) for j in idx):
                raise ValueError("row selection")
            used.update(idx)
            signature=tuple(idx)
            if signature not in cache:
                a=rows[idx]
                if (a<-.02*n).any() or (a>.25*n).any():
                    raise ValueError("unattainable average")
                cache[signature]=value(count,weights@a)
            found[key]=cache[signature]
        for key,reference in result["values"][seed].items():
            check(found[key][0],reference["J"])
        if number==7:
            for mode in ("D","S"):
                arr=[found[mode+str(k)] for k in range(12)]
                check([v[0] for v in arr],result["rotations"][seed][mode])
                found["out_"+mode]=arr[0]
                found["in_"+mode]=np.mean(arr[1:],axis=0)
        answers.append(found)
    if used!=set(range(len(rows))):
        raise ValueError("orphan table row")
    total=0
    for key,entry in (result["contrasts"]|result.get("diagnostics",{})).items():
        a,b=("J2",key) if number==5 else key.split("-")
        delta=np.stack([v[a]-v[b] for v in answers])
        y=delta.mean(0)
        check(delta[:,0],entry["seeds"])
        check(y[0],entry["delta"])
        check([y[-12:].min(),y[-12:].max()],entry["deleted"])
        q=np.quantile(y[1:32769],[.025,.975,.05/3,.05],method="linear")
        check(q[:2],entry["interval"])
        if key in FAMILIES[number]:
            cutoff=q[3] if number==7 else q[2]
            check(cutoff,entry["lower"])
            if number==7:
                check(q[2],entry["stricter"])
            if bool(cutoff>0)!=entry["passed"]:
                raise ArithmeticError("decision")
        total+=1
    return dict(panel=number,questions=int(n.sum()),rows=len(rows),unique_policies=len(cache),
                contrasts=total,values=len(cache)*len(weights),worst=max(worst))


def run(n):
    file=ROOT/f"panel{n}_v1.json"
    data=json.loads(file.read_bytes())
    if data["number"]!=n:
        raise ValueError("panel order")
    result=verify(data)
    invalid=0
    for field in ("index","seed","pin","mass"):
        bad=json.loads(file.read_bytes())
        if field=="index":
            next(iter(bad["plans"]["17HS"].values()))[0]=-1
        if field=="seed":
            bad["bootstrap"]+=1
        if field=="pin":
            bad["results"]="0"*64
        if field=="mass":
            bad["rows"][0][0]=1.e6
        try:
            verify(bad)
        except (ArithmeticError,ValueError):
            invalid+=1
    if invalid!=4:
        raise ArithmeticError("negative controls")
    return result|dict(rejected=invalid)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cohorts",type=int,choices=(5,6,7),nargs="+")
    for cohort in p.parse_args().cohorts:
        print(json.dumps(run(cohort),sort_keys=True),flush=True)
