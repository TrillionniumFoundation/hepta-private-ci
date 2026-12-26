"""Full-information learning over four allocations of a fixed pair of binary features."""
import json
from pathlib import Path
import sys

import numpy as np

from panel_run import HERE,PHASES,check,digest,matrix,pin,tasks

ARMS = ("shared","early","late","both","buy","reverse","skip")
N = len(ARMS)
RULES = ("pooled","current","previous","crossed")
BUDGET = 4096


def proposals(hist,a,b,c):
    # Return a table of both contingencies at stage two before D is revealed.
    n = len(hist)
    i = np.arange(n)
    plans = np.zeros((n,N,3),dtype=np.int8)
    for k in range(4):
        x = hist if k&1 else hist.sum(axis=1,keepdims=True)
        y = x if k&2 else x.sum(axis=3,keepdims=True)
        take = a if k&1 else 0
        m,low,tied,high = y[i,take,1,:,:].transpose(2,0,1)
        gap = m+tied+np.minimum(high,0)+np.maximum(low,0)
        plans[:,k,0] = gap.sum(axis=1)>0
        _,low,_,high = y[i,take,b,c if k&2 else 0,:].T
        plans[:,k,1] = high>0
        plans[:,k,2] = low>=0
    plans[:,4,:] = 1
    plans[:,5,:2] = 1
    return plans


def spend(cash,plans,b,m,d,e):
    p = plans[:,:,0]*(cash>=2176)
    u = p*b[:,None]
    mid = cash+u*m[:,None]
    q = np.where(u,plans[:,:,2],plans[:,:,1])*(mid>=1088)
    v = np.where(d[:,None]>0,np.maximum(q,u),np.where(d[:,None]<0,np.minimum(q,u),u))
    pay = u*m[:,None]+v*e[:,None]
    check(np.all(mid>=1088*u) and np.all(cash+pay>=0),"cash floor")
    return pay


def contexts(a,previous):
    return (np.zeros_like(a),a,previous,2*previous+a)


class Selector:
    def __init__(self,n,count):
        self.i = np.arange(n)
        self.cash = np.full(n,BUDGET,dtype=np.int64)
        self.scores = np.zeros((n,count,N),dtype=np.int64)
        self.index = np.zeros((n,count),dtype=np.int32)
        self.debit = np.zeros(n,dtype=np.int64)
        self.switches = np.zeros(n,dtype=np.int64)
        self.counts = np.zeros(N,dtype=np.int64)

    def advance(self,label,plans,b,m,d,e):
        # Proposed policy selection is a function only of the accumulated scores and label.
        key = self.i,label
        old = self.index[key]
        self.counts += np.bincount(old,minlength=N)
        pay = spend(self.cash[:,None],plans,b,m,d,e)
        self.cash += pay[self.i,old]
        score = self.scores[key]+pay
        self.scores[key] = score
        # Resolve a tie in favor of the previously active policy for this label.
        best = score.argmax(axis=1)
        gap = score[self.i,best]-score[self.i,old]
        self.index[key] = np.where(gap>0,best,old)
        self.switches += gap>0
        self.debit += gap
        check(np.all((gap>=0)&(gap<=4096)),"leader jump")

    def report(self,fixed):
        oracle = self.scores.max(axis=2).sum(axis=1)
        common = self.scores.sum(axis=1).max(axis=1)
        earned = self.cash-BUDGET
        check(np.all(oracle-earned==self.debit),"ledger identity")
        check(np.all(oracle>=common),"partition")
        comparator = fixed.max(axis=1)
        check(np.all(earned-comparator==(oracle-common)-self.debit+(common-comparator)),
              "endogenous cash")
        return dict(net=int(earned.sum()),unable=int((self.cash<1088).sum()),
            split_gain=int((oracle-common).sum()),jumps=int(self.switches.sum()),
            jump_cost=int(self.debit.sum()),cash_difference=int((common-comparator).sum()),
            own_best=int(comparator.sum()),regret=int((comparator-earned).sum()),
            choices=dict(zip(ARMS,self.counts.tolist(),strict=True)))


def run(g):
    steps,n,_ = g.shape
    hist = np.zeros((n,2,2,2,4),dtype=np.int64)
    i = np.arange(n)
    prev = np.zeros(n,dtype=np.int32)
    controllers = [Selector(n,count) for count in (1,2,2,4)]
    funds = np.full((n,N),BUDGET,dtype=np.int64)
    for row in g.astype(np.int32):
        av,bv,m,d,e = row.T
        a,b,c = [(v>0).astype(np.int32) for v in (av,bv,m)]
        menu = proposals(hist,a,b,c)
        funds += spend(funds,menu,b,m,d,e)
        for control,label in zip(controllers,contexts(a,prev),strict=True):
            control.advance(label,menu,b,m,d,e)
        hist[i,a,b,c,0] += m
        hist[i,a,b,c,2+np.sign(d)] += e
        prev = (e>0).astype(np.int32)
    values = funds-BUDGET
    reports = {k:s.report(values) for k,s in zip(RULES,controllers,strict=True)}
    check(all(sum(r["choices"].values())==steps*n for r in reports.values()),"action count")
    return dict(static={key:int(v.sum()) for key,v in zip(ARMS,values.T,strict=True)},
                unable={key:int((v<1088).sum()) for key,v in zip(ARMS,funds.T,strict=True)},
                selectors=reports)


def study(repo,phase):
    ref = json.loads((HERE/f"panel_{phase}.json").read_bytes())
    groups = {}
    for name in PHASES[phase]:
        g = tasks(matrix(repo,name)[0])
        meta = ref["groups"][name]
        check(pin(g.tobytes())==meta["tasks"],"input")
        result = run(g)
        check(result["static"]["both"]==meta["totals"]["reserve"]["net"],"unsmoothed")
        check(result["unable"]["both"]==meta["totals"]["reserve"]["exhausted"],"remaining")
        groups[name] = result
    return dict(groups=groups,phase=phase,code={k:digest(HERE/k) for k in
                  ("specialization.py","panel_run.py",f"panel_{phase}.json")})


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,indent=2))
