"""Independent geometry, rank and score checks for the GRID mixing diagnostic."""
import hashlib
import json
from pathlib import Path

import numpy as np

import exhaustive
import reprice_check as rc


HERE=Path(__file__).resolve().parent


def geometry(leaves):
    # Rebuild a partition from its vertices without relying on traversal order or orientation.
    def key(t):
        return tuple(sorted(map(tuple,t)))
    pending={key(t["vertices"]):t["depth"] for t in leaves}
    if len(pending)!=len(leaves):
        raise ValueError("overlap")
    def cover(A,depth):
        tri=key(A)
        if tri in pending:
            if pending.pop(tri)!=depth:
                raise ValueError("depth")
            return
        if depth>=8:
            raise ValueError("uncovered point")
        mid=(A.sum(0)[None,:]-A)//2
        cover(mid,depth+1)
        for j in range(3):
            leaf=mid.copy()
            leaf[j]=A[j]
            cover(leaf,depth+1)
    cover(np.identity(3,dtype=int)*256,0)
    if pending:
        raise ValueError("unused triangles")


def gradients(data,m):
    # Differentiate the full 16 cells by starting from both value levels.
    n=m@np.asarray(data["counts"])
    totals=n.sum(1)
    by=n.reshape(-1,4,4).sum(2)
    a=np.array(data["rows"])
    answers=[]
    for seed in rc.SEEDS:
        p=data["plans"][seed]
        s=m@a[p["S"]]
        d=m@a[p["D"]]
        q=s/np.maximum(n,1)
        inside=(n*(q-q**2)).reshape(-1,4,4).sum(2)/np.maximum(by,1)
        costate=np.repeat(1-2*inside,4,axis=1)*(1-2*q)
        answers.append((costate*(d-s)).sum(1)/totals)
    return np.stack(answers,axis=1)


def validate(data,case,method,num):
    triangles=case["triangles"]
    geometry(triangles)
    if method=="law":
        parts=exhaustive.blocks(12,8192)
        total=12**12
    else:
        idx=np.random.default_rng(rc.BOOT[num]).integers(12,size=(32768,12))
        parts=[(np.eye(12,dtype=int)[idx].sum(1),np.ones(len(idx),np.int64))]
        total=32768
    denominator=60 if num==6 else 20
    if (case["draws"]!=total or case["denominator"]!=denominator or
        case["required"]!=(total-1)//denominator+2 or case["leaves"]!=len(triangles)):
        raise ValueError("rank")
    vertices,ids=np.unique(np.array([t["vertices"] for t in triangles]).reshape(-1,3),
                           axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    support=np.zeros(len(triangles),dtype=np.int64)
    weight=0
    for m,w in parts:
        weight+=int(w.sum())
        g=gradients(data,m)
        keep=g.min(1)<-7.e-9
        good=(g[keep]@(vertices.T/256))<-7.e-9
        for j,row in enumerate(ids):
            support[j]+=w[keep][good[:,row].all(1)].sum()
    claimed=np.array([t["negative"] for t in triangles])
    if (weight!=total or np.any(support<claimed) or np.any(claimed<case["required"])
        or case["min_negative"]!=int(claimed.min())):
        raise ValueError("support")
    return dict(min_support=int(support.min()),excess=int((support-claimed).min()),
                unique_vertices=len(vertices),triangles=len(triangles))


def run():
    raw=(HERE/"mixing_bound_v1.json").read_bytes()
    report=json.loads(raw)
    if (report["order"]!=list(rc.SEEDS) or report["scale"]!=2**31 or report["margin"]!=16
        or report["vertex_scale"]!=256 or [p["panel"] for p in report["panels"]]!=[6,7]):
        raise ValueError("policy coordinates")
    details=[]
    for entry in report["panels"]:
        num=entry["panel"]
        source=(HERE/f"panel{num}_v1.json").read_bytes()
        if hashlib.sha256(source).hexdigest()!=entry["pin"] or entry["pin"]!=exhaustive.PINS[num]:
            raise ValueError("evidence")
        data=json.loads(source)
        details.append({k:validate(data,entry[k],k,num) for k in ("sample","law")})
    leaves=report["panels"][1]["law"]["triangles"]
    rejected=0
    for wrong in (leaves[:-1],leaves+[leaves[0]],leaves[:-1]+[dict(leaves[-1],depth=8)]):
        try:
            geometry(wrong)
        except ValueError:
            rejected+=1
    if rejected!=3:
        raise ValueError("geometry check")
    return dict(report=hashlib.sha256(raw).hexdigest(),threshold=-7.e-9,results=details,rejected=rejected)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
