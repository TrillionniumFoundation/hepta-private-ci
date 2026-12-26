"""Four bounded slots. Only the caller's offline auditor retains the full path."""
from time import perf_counter_ns

import numpy as np

from ..delayed_mix.ledger import binary
from ..model import check
from ..task_mix.mix import K,forecast
from .kernel import FALLBACK,M,Q,packet


WIDTH,LIMIT = 4,256
MAX_KEY = (1<<64)-2
SLOT = np.dtype([("live","?"),("key","<u8"),("n","<u2"),("upper","<u8"),
                 ("experts","<f8",(LIMIT,K)),("costs","<i8",(LIMIT,2))])


def upward(total,n):
    check(type(total) is int and 0<n<=LIMIT and abs(total)<=n*M,"sum")
    return -((-total)//n)


def project(proposal,q,b,kernel):
    args = packet(proposal,q,b)
    p,l,h,_ = args
    s = kernel(*args)
    check(type(s) is int and 0<=s<=FALLBACK,"grid")
    if s==FALLBACK:
        return float(q),0,0,True,False
    a,c = s*s-l*l,(Q-s)**2-(Q-h)**2
    check(0<=max(a,c)<=b and min(a,c)>=-M,"guard")
    return s/Q,a,c,False,s!=p


class Window:
    def __init__(self,kernel,cap=M//50):
        check(type(cap) is int and 0<=cap<=M,"cap")
        self.kernel = kernel
        self.slots = np.zeros(WIDTH,dtype=SLOT)
        self.total = np.zeros(K)
        self.next = 0
        self.balance = cap
        self.closed = False

    def outstanding(self):
        return int(self.slots["live"].sum())

    def issue(self,key,x):
        check(not self.closed and type(key) is int and key==self.next<=MAX_KEY,"sequence")
        check(type(x) is np.ndarray and x.ndim==2 and x.shape[1]==K and
              0<len(x)<=LIMIT and np.all((x>=0.)&(x<=1.)),"size or expert")
        start = perf_counter_ns()
        b = self.balance//2
        f = np.exp(-2.*(self.total-self.total.min()))
        p,_ = forecast(x,f/f.sum(),"substitution")
        split = perf_counter_ns()
        q = x[:,-1]
        out = np.empty(len(x))
        costs = np.empty((len(x),2),dtype=np.int64)
        fallback = clipped = 0
        for i,(proposal,ref) in enumerate(zip(p,q,strict=True)):
            s,a,c,unchanged,cut = project(proposal,ref,b,self.kernel)
            out[i] = s
            costs[i] = a,c
            fallback += int(unchanged)
            clipped += int(cut)
        u = upward(int(costs.max(axis=1).sum()),len(x))
        check(0<=u<=b,"reservation")
        # Replace the active slot after validating every event. No refund on expiry.
        index = key%WIDTH
        old = self.slots[index]
        retired = int(old["live"])
        expired = int(old["upper"]) if retired else 0
        check(not retired or int(old["key"])+WIDTH==key,"slot order")
        self.slots[index] = np.zeros((),dtype=SLOT)
        row = self.slots[index]
        row["live"],row["key"],row["upper"],row["n"] = True,key,u,len(x)
        row["experts"][:len(x)] = x
        row["costs"][:len(x)] = costs
        self.balance -= u
        self.next += 1
        end = perf_counter_ns()
        return out,dict(upper=u,expired=expired,retired=retired,fallback=fallback,
                        clipped=clipped,changed=int(np.count_nonzero(q!=out)),
                        route=split-start,project=end-split)

    def acknowledge(self,key,y):
        check(not self.closed and type(key) is int and 0<=key<self.next,"receipt key")
        index = key%WIDTH
        row = self.slots[index]
        check(row["live"] and int(row["key"])==key,"stale receipt")
        n = int(row["n"])
        binary(y,n)
        start = perf_counter_ns()
        labels = y.astype(np.int64)
        update = ((row["experts"][:n]-labels[:,None])**2).mean(axis=0)
        split = perf_counter_ns()
        d = upward(int(row["costs"][np.arange(n),labels].sum()),n)
        u = int(row["upper"])
        check(-M<=d<=u,"settlement")
        pay = self.balance+u-d
        self.balance = min(M,pay)
        self.total += update
        self.slots[index] = np.zeros((),dtype=SLOT)
        end = perf_counter_ns()
        return dict(debit=d,forfeit=pay-self.balance,feedback=split-start,settle=end-split)

    def close(self):
        check(not self.closed,"closed")
        expired = int(self.slots["upper"].sum())
        retired = self.outstanding()
        self.slots[:] = np.zeros((),dtype=SLOT)
        self.closed = True
        return retired,expired
