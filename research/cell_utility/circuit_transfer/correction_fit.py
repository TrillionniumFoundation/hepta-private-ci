"""Full-vocabulary fitting and sealed selection. No evaluation prompts are encoded here."""
from itertools import product
import json
from pathlib import Path
import sys
import time

import numpy as np

import correction_text as text
import correction_value as task
from clarify import check
import projection as p
import projection_passages as reading
from tiny_story import Network,Tokens

GRIDS = dict(write=list(product((.1,1.),(.0001,.01,.1,1.))),
             bp=list(product((.1,1.),(.0003,.003),(16,128))),
             short=list(product((.1,1.),(.01,.1),(8,32))))
CUT = (0.,1.5,3.,None)


class Engine:
    def __init__(self,root):
        self.model = Network(root)
        self.token = Tokens(root)
        self.labels = np.array([self.token.id[bytes([c])] for c in b"AB?"])
        self.u = self.model.unembed
        self.w = self.model.down[-1].T
        check(self.w.shape==(172,64) and self.u.shape==(512,64),"dimensions")

    def examples(self,rows):
        data = []
        for row in rows:
            ids = self.token.encode(row.text)
            x,h = self.model.forward(ids)
            data.append((x[-1].copy(),h[-1].copy(),self.labels[row.teacher]))
        return p.Batch.raw(*map(np.stack,zip(*data)))

    def inputs(self):
        return (self.examples(text.examples("train",text.SOURCES)),
                p.language(self.model,self.token,reading.PROTECT))

    def materialize(self,d):
        check(d.shape==self.w.shape and np.isfinite(d).all(),"patch")
        return (self.w+d.astype("<f4")).astype("<f4").astype(np.float64)-self.w


def directions(u,labels):
    v = np.linalg.solve(u.T@u,u[labels].T).T
    v *= 8/np.linalg.norm(v,axis=1,keepdims=True)
    check(np.array_equal((v@u.T).argmax(1),labels),"target not a token")
    return v


def stats(a,u,labels):
    v = directions(u,labels)
    y = (a.y[:,None]==labels).astype(np.int64)
    check(np.all(y.sum(axis=1)==1),"training alphabet")
    return len(y),a.x.T@a.x,a.x.T@(y@v-a.h)


def solve(data,z,mu,reg):
    count,g,r = data
    lam = reg*np.trace(g)/(count*len(g))
    system = g/count+(mu/len(z))*(z.T@z)+lam*np.eye(len(g))
    return np.linalg.solve(system,r/count)


def adam(a,u,z,init,mu,lr,steps):
    m,v = np.zeros_like(init),np.zeros_like(init)
    d = init.copy()
    for t in range(1,steps+1):
        _,grad = p.backward(a,u,z,d,mu)
        m = .9*m+.1*grad
        v = .999*v+.001*grad*grad
        d -= lr*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1.e-8)
    return d


def fit(e,a,z,method,idx):
    cfg = GRIDS[method][idx]
    if method=="bp":
        return adam(a,e.u,z.x,np.zeros_like(e.w),*cfg)
    d = solve(stats(a,e.u,e.labels),z.x,*cfg[:2])
    if method=="short":
        return adam(a,e.u,z.x,d,cfg[0],.0003,cfg[2])
    return d


def live(logits,labels,cut):
    top = logits.argmax(axis=1)
    margin = np.partition(logits,-2,axis=1)[:,-2:]
    diff = margin[:,1]-margin[:,0]
    named = (top[:,None]==labels)
    actions = np.where(named.any(axis=1),named.argmax(axis=1),2)
    outputs = np.where(diff>=CUT[cut],actions,2) if CUT[cut] is not None else np.full(len(top),2)
    return top,outputs


def loss(old):
    return max(0,old["changed"]/old["tokens"]/.05-1)+max(0,old["kl"]/.04-1)


def evaluate(e,val,z,method,idx,proposal):
    d = e.materialize(proposal)
    old = p.movement(z,e.u,d)
    bad = loss(old)
    logits = val.logits(d,e.u)
    rows = []
    for j in range(4):
        token,choice = live(logits,e.labels,j)
        raw = int((token==val.y).sum())
        valid = int(np.isin(token,e.labels).sum())
        y = (val.y[:,None]==e.labels).argmax(1)
        net = task.net(task.price(y,choice))
        rank = (-bad,net,raw,valid,-old["kl"],-old["changed"],-idx,-j)
        rows.append((rank,dict(cut=j,net=str(net))))
    maxkey,champ = max(rows,key=lambda pair:pair[0])
    return maxkey,dict(method=method,idx=idx,config=GRIDS[method][idx],selected=champ,
        matrix=p.digest(e.w+d),proposal=p.digest(proposal.astype("<f4")),old=old,
        violation=bad,valid=valid,correct=raw,net=[r["net"] for _,r in rows])


def select(root):
    t0 = time.perf_counter_ns()
    e = Engine(root)
    a,z = e.inputs()
    val = e.examples(text.examples("selection",("air",)))
    t1 = time.perf_counter_ns()
    ledger = {}
    for method,grid in GRIDS.items():
        trials = [evaluate(e,val,z,method,i,fit(e,a,z,method,i)) for i in range(len(grid))]
        _,best = max(trials,key=lambda pair:pair[0])
        ledger[method] = dict(best=best["idx"],candidates=[row for _,row in trials])
    end = time.perf_counter_ns()
    return dict(inputs=[len(a.y),len(z.y),len(val.y)],original=p.digest(e.w),
                encoding_ns=t1-t0,selection_ns=end-t1,table=ledger,test=False)


if __name__=="__main__":
    print(json.dumps(select(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
