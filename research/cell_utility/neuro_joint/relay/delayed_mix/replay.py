"""The router reads only delivered labels. The retrospective evaluator sees all labels."""
from fractions import Fraction
from math import exp
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..task_mix.mix import K,forecast
from .ledger import CAP,Ledger,actual,binary,loss


MODES = ("immediate","reordered","partial","withheld")
METHODS = ("reference","plain","prior","guard","zero")


def due(i,mode):
    check(mode in MODES and type(i) is int and i>=0,"schedule")
    if mode=="withheld" or (mode=="partial" and i%4==0):
        return None
    return i if mode=="immediate" or i%2 else i+3


def proposals(x,total):
    factor = np.exp(-2.*(total-total.min()))
    w = factor/factor.sum()
    a = exp(-2.*loss(CAP))
    r = np.array([(1.-a)*.5,(1.-a)*.5,a])*factor
    return (forecast(x,w,"substitution")[0],
            forecast(x,r/r.sum(),"substitution")[0])


class Session:
    def __init__(self):
        self.guard = Ledger()
        self.zero = Ledger(0)
        self.total = np.zeros(K)
        self.expert = {}
        self.clock = dict(route=0,account=0,feedback=0)
        self.peak = 0

    def issue(self,key,x):
        check(type(key) is int and key>=0 and key not in self.expert and key not in self.guard.done,
              "reused task")
        check(x.ndim==2 and x.shape[1]==K and len(x)>0 and np.all((0.<=x)&(x<=1.)),"expert")
        start = perf_counter_ns()
        x = np.array(x,dtype=np.float64,copy=True)
        q = x[:,-1].copy()
        plain,prior = proposals(x,self.total)
        split = perf_counter_ns()
        self.guard.reserve(key)
        self.zero.reserve(key)
        guard = self.guard.deliver(key,plain,q)
        zero = self.zero.deliver(key,plain,q)
        check(np.array_equal(zero,q),"zero allowance")
        self.expert[key] = x
        self.peak = max(self.peak,len(self.expert))
        self.clock["account"] += perf_counter_ns()-split
        self.clock["route"] += split-start
        return dict(reference=q,plain=plain,prior=prior,guard=guard,zero=zero)

    def acknowledge(self,key,y):
        check(type(key) is int and key in self.expert,"missing task")
        x = self.expert[key]
        binary(y,len(x))
        start = perf_counter_ns()
        update = ((x-y[:,None])**2).mean(axis=0)
        split = perf_counter_ns()
        self.guard.receive(key,y)
        self.zero.receive(key,y)
        self.total += update
        del self.expert[key]
        self.clock["account"] += perf_counter_ns()-split
        self.clock["feedback"] += split-start


def predict(expert,indices,mode,fetch):
    session = Session()
    queue,receipts,pred = {},[],[]
    def settle(i):
        for key in queue.pop(i,[]):
            session.acknowledge(key,fetch(key))
            receipts.append(key)
    for i,take in enumerate(indices):
        pred.append(session.issue(i,expert[take]))
        end = due(i,mode)
        if end is not None:
            queue.setdefault(end,[]).append(i)
        settle(i)
    for t in sorted(queue):
        settle(t)
    check(not queue and len(receipts)==len(set(receipts)) and set(receipts)==session.guard.done
          and session.guard.done==session.zero.done,"schedule")
    pending = {i for i in range(len(indices)) if due(i,mode) is None}
    check(pending==set(session.guard.waiting)==set(session.zero.waiting)==set(session.expert),
          "missing receipts")
    audit = dict(tasks=len(indices),delayed=sum(due(i,mode)!=i for i in receipts),
                 missing=len(pending),received=len(receipts),peak_open=session.peak,
                 inversions=sum(j>k for a,j in enumerate(receipts) for k in receipts[a+1:]),
                 checks=session.guard.checks+session.zero.checks)
    return pred,audit,session


def evaluate(expert,y,ids,order,mode):
    tasks = np.unique(ids)
    check(order in ("forward","reverse") and len(tasks)>0,"order")
    indices = [np.flatnonzero(ids==t) for t in (tasks if order=="forward" else tasks[::-1])]
    pred,audit,session = predict(expert,indices,mode,lambda k:y[indices[k]])
    start = perf_counter_ns()
    # From here on retrospective labels may be used to audit missing and late feedback.
    scores,excess = {},{}
    for method in METHODS:
        trajectory = [actual(row[method],row["reference"],y[ix])
                      for row,ix in zip(pred,indices,strict=True)]
        excess[method] = trajectory
        total = Fraction()
        peak = None
        for v in trajectory:
            total += v
            peak = total if peak is None else max(peak,total)
        vals = np.stack([np.array([np.mean((row[method]-y[ix])**2),
                                   np.mean((row[method]>.5)==y[ix])])
                         for row,ix in zip(pred,indices,strict=True)])
        scores[method] = dict(brier=float(vals[:,0].mean()),hit=float(vals[:,1].mean()),
                              max_prefix=loss(peak),over=bool(peak>CAP),final=loss(total))
    check(scores["zero"]==scores["reference"] and not scores["guard"]["over"],"budget")
    check(mode!="immediate" or not scores["prior"]["over"],"immediate bound")
    book = session.guard
    check(book.settled==sum(excess["guard"][i] for i in book.done),"settled")
    locked = sum((u for _,_,u in book.waiting.values()),Fraction())
    clip = int(sum(np.count_nonzero(row["plain"]!=row["guard"]) for row in pred))
    changed = int(sum(np.count_nonzero(row["reference"]!=row["guard"]) for row in pred))
    record = dict(scores=scores,tasks=audit,rows=len(y),clipped=clip,changed=changed,
                  balance=loss(book.balance),settled=loss(book.settled),open=loss(locked))
    session.clock["audit"] = perf_counter_ns()-start
    return record,session.clock


def counterexample():
    # Without receipts the prior cannot charge repeated losses to posterior updates.
    ids = np.arange(12)
    x = np.tile(np.array([1.,1.,0.]),(len(ids),1))
    result,_ = evaluate(x,np.zeros(len(ids)),ids,"forward","withheld")
    check(result["scores"]["prior"]["over"],"missing-label counterexample")
    return result
