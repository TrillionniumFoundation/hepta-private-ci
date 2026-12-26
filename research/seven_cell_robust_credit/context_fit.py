"""Does a shared decision cell need different heads for different tool counts?"""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import sys

import numpy as np

from gepa_native import Machine
from gepa_search import call,utility
from quarter_bare import mapped
from repair_bounds import compute
from sense_prepare import HERE,check,digest,dump,pin

PLAN = "7dccf71691e3b16ccb138297c0462004310a557b2a2d4558a1d18d93fb6a1fa4"
LOCK = "4ca22bb9ea5cc35bd98d4dfac35371e4d523552e9385686e8e71b731bff28f58"
BASE = [8]*12
BAD = (1<<64)-1


class Context:
    def __init__(self,folder):
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"context",self.fds)
            self.which = ops["context_route"]
            self.bit = ops["context_bit"]
            self.work = Counter()
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())

    def predict(self,heads,mask,votes):
        n = sum(v>=0 for v in votes)
        check(1<=n<=12 and len(votes)==12 and min(votes[:n])>=0 and
              all(v==-1 for v in votes[n:]),"ordered visibility")
        index = self.which(n,mask)
        key = min(n,4)
        check(index==(key if mask&(1<<(key-1)) else 0),"route")
        table = heads[index]
        bits = [self.bit(t,x) for t,x in zip(table[:n],votes[:n],strict=True)]
        check(all(x in (0,1) for x in bits),"decisions")
        out = sum(v<<j for j,v in enumerate(bits))
        check(out==call(votes,table),"action")
        self.work.update(routes=1,bits=n)
        return out

    def exercise(self):
        for k,n in product(range(16),range(1,13)):
            check(self.which(n,k)==(min(n,4) if (k>>(min(n,4)-1))&1 else 0),"mask")
        for t,v in product(range(18),range(17)):
            check(self.bit(t,v)==int(v>=t),"comparison")
        invalid = [self.which(0,0),self.which(13,0),self.which(9,16),self.bit(18,0),
                   self.bit(0,17),self.which(BAD,BAD),self.bit(BAD,BAD)]
        check(all(i==BAD for i in invalid),"invalid requests")
        return dict(routes=192,bits=306,rejected=len(invalid))


def read(base,key):
    file = base/(key+".json")
    receipt = json.loads((HERE/f"repair_input_{key}.json").read_bytes())
    check(digest(file)==receipt["packet"] and receipt["phase"]==key,"fixed stream")
    return json.loads(file.read_bytes())["groups"]["bfcl"]


def winner(values,origin):
    pairs = values.reshape(-1,2)
    best = int(pairs[:,0].max())
    hits = int(pairs[pairs[:,0]==best,1].max())
    indexes = np.flatnonzero((pairs[:,0]==best)&(pairs[:,1]==hits))
    coords = np.column_stack(np.unravel_index(indexes,(18,)*4))
    ds = abs(coords-origin[:4]).sum(axis=1)
    chosen = coords[ds.argmin()].tolist()+[8]*8
    check(values[tuple(chosen[:4])].tolist()==[best,hits],"winner")
    return dict(rule=chosen,total=best,hits=hits,eligible=len(ds),distance=int(ds.min()))


def fit(rows):
    data = []
    for votes,y,_ in rows:
        check(y<16 and votes[4:]==[-1]*8,"training scope")
        data.append((votes[:4],y))
    grid,points = compute(data)
    shared = winner(grid.sum(axis=0),BASE)
    local = [winner(v,shared["rule"]) for v in grid]
    for z in range(5):
        item = shared if z==0 else local[z-1]
        subset = [(v,y) for v,y,_ in rows if not z or z==sum(x>=0 for x in v)]
        pred = [(call(v,item["rule"]),y) for v,y in subset]
        check([sum(utility(p,y) for p,y in pred),sum(p==y for p,y in pred)]==
              [item["total"],item["hits"]],"selected table replay")
    return dict(shared=shared,local=local,contributions=points,grid=18**4)


def value(pred,y):
    return [utility(pred,y),int(pred==y)]


def gate(m,old,new):
    check(len(old)==len(new),"paired")
    n = len(old)
    sums = [sum(x for x,_ in rows) for rows in (old,new)]
    hits = [sum(h for _,h in rows) for rows in (old,new)]
    accept = bool(n and m.accept(*sums,n,hits[1],hits[0]))
    check(accept==bool(n and sums[1]-sums[0]>=100*n and hits[1]>=hits[0]),"approval")
    return dict(n=n,totals=sums,hits=hits,accept=accept)


def decide(rows,training,m,api):
    shared = training["shared"]["rule"]
    local = [r["rule"] for r in training["local"]]
    heads = [shared]+local
    before = [value(api.predict([BASE]*5,0,v),y) for v,y,_ in rows]
    proposed = [value(api.predict(heads,0,v),y) for v,y,_ in rows]
    parent = gate(m,before,proposed)
    if not parent["accept"]:
        heads[0] = BASE
    used = proposed if parent["accept"] else before
    all_local = [value(api.predict(heads,15,v),y) for v,y,_ in rows]
    pooled = gate(m,used,all_local)
    decisions = []
    for k in range(1,5):
        ids = [i for i,(v,_,_) in enumerate(rows) if min(4,sum(x>=0 for x in v))==k]
        decisions.append(gate(m,[used[i] for i in ids],[all_local[i] for i in ids]))
    mask = sum(1<<i for i,r in enumerate(decisions) if r["accept"])
    installed = [value(api.predict(heads,mask,v),y) for v,y,_ in rows]
    combined = gate(m,used,installed)
    check(combined["totals"][1]-combined["totals"][0]>=sum(
        x["n"]*100 for x in decisions if x["accept"]) and
          combined["hits"][1]>=combined["hits"][0],"aggregate")
    return dict(heads=heads,parent=parent,local=decisions,pooled=pooled,mask=mask,combined=combined)


def foundation():
    check(digest(HERE/"CONTEXT_PLAN.md")==PLAN,"plan")
    return {k:digest(HERE/k) for k in ("context_fit.py","repair_bounds.py","repair_input_A.json",
        "repair_input_B.json","repair_B.json","context_cells.hepta","context_kernel.json","gepa_native.py",
        "gepa_search.py","gepa_kernel.json")}


def run(base,image,gepa):
    code = foundation()
    api = Context(image)
    m = Machine(gepa)
    try:
        checks = api.exercise()
        model = fit(read(base,"A"))
        choices = decide(read(base,"B"),model,m,api)
        return dict(plan=PLAN,code=code,checks=checks,training=model,decisions=choices,calls=api.work)
    finally:
        api.close()
        m.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
