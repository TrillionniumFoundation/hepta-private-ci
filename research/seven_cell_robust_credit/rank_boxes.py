"""Unseen-suffix bounds using only the free projection and reference bank."""
import ctypes
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from seven_roles import check, encode, names, neighbors, pin, put

HERE=Path(__file__).resolve().parent
MAX=2**64-1
BUDGET=(1,255,4095)
LIB="5410d8717db516ee741f334b5492bf365c14ca0f4542c457a6a3be580901f5a7"


class Guard:
    def __init__(self,path):
        check(pin(path.read_bytes())==LIB,"library")
        self.lib=ctypes.CDLL(str(path.resolve()))
        self.fn=self.lib.rank_guard
        self.fn.argtypes=[ctypes.c_uint64]*4
        self.fn.restype=ctypes.c_uint64
        self.calls=self.edges=0
        for a,b,x,y in product((*range(10),MAX),(*range(10),MAX),(0,1,2,63,64,MAX),(0,1,2,63,64,MAX)):
            valid=a<=7 and b<=7 and x<64 and y<64 and x!=y
            want=int((a,-x)>(b,-y)) if valid else MAX
            check(self.fn(a,b,x,y)==want,"native boundary")
            self.edges+=1

    def __call__(self,a,b,x,y):
        self.calls+=1
        result=self.fn(a,b,x,y)
        check(result==int((a,-x)>(b,-y)),"native comparison")
        return result


def upper(ranks,mask):
    # Each candidate is maximally competitive at its own projected suffix.
    minimal=ranks.sum(1)
    outside=ranks[:,~mask].sum(1)
    eligible=outside[(minimal<7)&mask]
    return max(k for k in range(8) if np.count_nonzero(eligible<=7-k)>=k)


def bounds(mat,labels,winner,guard):
    # mat[i,j] is (distance, stable index) of bank row j evaluated at q_i.
    before=mat<np.diag(mat)[:,None]
    low=7-upper(before,labels!=winner)
    rivals=sorted(set(labels.tolist())-{winner})
    bounds={other:upper(before,labels==other) for other in rivals}
    flags=[guard(low,hi,winner,other) for other,hi in bounds.items()]
    return all(flags)


def search(bank,prefix,guard,budget):
    winner=neighbors(bank,prefix)[0]
    n=len(bank)
    x=np.asarray([r for r,y in bank],dtype=np.int64)
    y=np.asarray([v for r,v in bank],dtype=np.int64)
    check(n>=7 and 0<=y.min() and y.max()<64,"classes")
    p=np.abs(x[:,:len(prefix)]-np.asarray(prefix)).sum(1)*n+np.arange(n)
    z=x[:,len(prefix):]
    visits=0
    # Each proof leaf contains either a rigorous bound or a concrete witness.
    def node(lo,hi):
        nonlocal visits
        if visits==budget:
            return "open",None
        visits+=1
        projected=np.clip(z,lo,hi)
        mat=p[None,:]+np.abs(projected[:,None,:]-z[None,:,:]).sum(2)*n
        if bounds(mat,y,winner,guard):
            return "fixed",True
        # An actual counterexample rules out skipping this purchase for any exact method.
        center=(lo+hi)//2
        candidates=np.vstack((mat,p+np.abs(center-z).sum(1)*n))
        best=np.argpartition(candidates,6,axis=1)[:,:7]
        totals=np.zeros((len(best),y.max()+1),dtype=np.int64)
        np.add.at(totals,(np.arange(len(best))[:,None],y[best]),1)
        changed=np.flatnonzero(totals.argmax(1)!=winner)
        if len(changed):
            j=changed[0]
            witness=projected[j] if j<n else center
            check(neighbors(bank,prefix+witness.tolist())[0]!=winner,"witness")
            return "variable",witness.tolist()
        axis=int(np.argmax(hi-lo))
        check(hi[axis]>lo[axis],"exact singleton required")
        corner=hi.copy()
        corner[axis]=center[axis]
        state,left=node(lo,corner)
        if state!="fixed":
            return state,left
        corner=lo.copy()
        corner[axis]=center[axis]+1
        state,right=node(corner,hi)
        if state!="fixed":
            return state,right
        return "fixed",[axis,left,right]
    status,evidence=node(np.zeros(z.shape[1],dtype=int),np.full(z.shape[1],255,dtype=int))
    return dict(status=status,proof=evidence,nodes=visits)


def run(path,lib,out):
    lock=json.loads((HERE/"seven_live_lock.json").read_bytes())
    check(pin(path.read_bytes())==lock["visible"],"free input")
    src=json.loads(path.read_bytes())
    guard=Guard(lib)
    rows={}
    summary={}
    for name in names:
        bank=src[name]["bank"]
        meta=lock["policy"][name]
        rows[name]=[]
        for prefix in src[name]["c"]:
            pred,v,a,r=neighbors(bank,prefix)
            group=4*v+2*a+(r>meta["median"])
            wanted=(meta["chosen"]>>group)&1
            records=[]
            for limit in BUDGET:
                item=search(bank,prefix,guard,limit)
                records.append(item)
                if item["status"]!="open":
                    break
            rows[name].append(dict(wanted=wanted,group=group,lite=pred,checks=records))
        summary[name]={}
        for stage,limit in enumerate(BUDGET):
            results=[row["checks"][:stage+1][-1] for row in rows[name]]
            summary[name][str(limit)]={**{s:sum(record["status"]==s for record in results)
                                      for s in ("fixed","variable","open")},
                "wanted":sum(v["wanted"] for v in rows[name]),
                "saved":sum(record["status"]=="fixed" and v["wanted"]
                               for record,v in zip(results,rows[name],strict=True)),
                "nodes":sum(record["nodes"] for record in results)}
    put(out,rows)
    return dict(proofs=pin(encode(rows)),summary=summary,calls=guard.calls,edges=guard.edges,library=LIB,
                version=pin(Path(__file__).read_bytes()),source=pin((HERE/"rank_guard.hepta").read_bytes()),
                input=lock["visible"],policy=pin(encode(lock)))


if __name__=="__main__":
    print(encode(run(*map(Path,sys.argv[1:]))).decode(),end="")
