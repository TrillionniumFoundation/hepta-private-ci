from collections import Counter
import math
import numpy as np

from hia_online.check import require
from ..online import metrics,soft

ARMS = ("coin","coarse","fine","raw","equal","context","raw_net","coarse_net")
STRENGTH = 4


def project_keys(raw,graphs):
    # Previous role, at least five preceding assistant turns, previous tool call.
    require(raw.shape==(len(graphs),64) and np.isin(raw,[0,1]).all(),"invalid prefix")
    require(graphs.shape==(len(raw),12) and np.isin(graphs,[0,.5,1]).all(),"invalid graph")
    ctx = raw[:,[0,11,2]]@np.array([4,2,1])
    return [(int(c),(int(c),bytes(g)),bytes(x))
            for c,g,x in zip(ctx,(2*graphs).astype(np.uint8),raw.astype(np.uint8),strict=True)]


class Client:
    def __init__(self,i,n):
        self.i,self.n = i,n
        self.coarse = np.zeros((8,2),dtype=np.int64)
        self.counts = (Counter(),Counter())
        self.sums = (Counter(),Counter())
        self.loss = np.zeros((3,8,n))
        self.totals = np.zeros((3,8))

    def send(self):
        return (self.coarse[:,1]+2)/(self.coarse[:,0]+STRENGTH)

    def forecast(self,keys,stale):
        require(keys and stale.shape==(self.n,8) and (stale>=0).all() and
                (stale<=1).all(),"peer shape")
        priors = stale.copy()
        priors[self.i] = self.send()
        ctx = np.array([u[0] for u in keys])
        base = priors.T[ctx]
        candidates = []
        for k in range(2):
            count = np.array([self.counts[k][u[k+1]] for u in keys])
            total = np.array([self.sums[k][u[k+1]] for u in keys])
            candidates.append((total[:,None]+STRENGTH*base)/(count[:,None]+STRENGTH))
            if k==0:
                shrink = STRENGTH/(count+STRENGTH)
        x,z = candidates
        allp = np.stack([x,z,base])
        weights = soft(self.loss.reshape(-1,self.n)).reshape(self.loss.shape)
        adjusted = (allp*weights[:,ctx]).sum(axis=2)
        table = np.column_stack((np.full(len(keys),.5),base[:,self.i],x[:,self.i],
                                 z[:,self.i],x.mean(axis=1),*adjusted))
        diff = np.abs(adjusted[0]-x[:,self.i])
        spread = np.ptp(base,axis=1)*shrink
        require(np.all(diff<=spread+1e-13) and np.all(spread<=shrink+1e-13),"peer leverage")
        return table,allp,ctx,np.column_stack([shrink,spread,diff,shrink==1])

    def settle(self,keys,pred,y):
        values,proposals,ctx,leverage = pred
        require(y.shape==(len(keys),) and np.isin(y,[0,1]).all(),"settlement")
        for (c,g,r),bit in zip(keys,y,strict=True):
            self.coarse[c] += [1,int(bit)]
            for i,key in enumerate((g,r)):
                self.sums[i][key] += int(bit)
                self.counts[i][key] += 1
        for c in np.unique(ctx):
            mask = ctx==c
            self.loss[:,c] += ((proposals[:,mask]-y[None,mask,None])**2).sum(axis=1)/len(y)
            self.totals[:,c] += ((values[mask,5:]-y[mask,None])**2).sum(axis=0)/len(y)
        return np.array([metrics(a,y) for a in values.T]),leverage.mean(axis=0)

    def audit(self):
        regret = self.totals-self.loss.min(axis=2)
        require(np.all(regret<=2*math.log(self.n)+1e-10),"peer regret")
        return regret


def play(tasks,period=8,trace=False):
    n = len(tasks[0])
    require(n>=2 and type(period) is int and period>0,"clock")
    population = [Client(i,n) for i in range(n)]
    stale = np.stack([p.send() for p in population])
    metrics_log,diagnostics,history = [],[],[]
    rounds = 0
    for t,batch in enumerate(tasks):
        require(len(batch)==n,"task roster")
        frozen = [p.forecast(batch[i][0],stale) for i,p in enumerate(population)]
        if trace:
            history.append([f[0] for f in frozen])
        scored = [p.settle(keys,f,y) for p,(keys,y),f in zip(population,batch,frozen,strict=True)]
        metrics_log.append([s for s,_ in scored])
        diagnostics.append([d for _,d in scored])
        if (t+1)%period==0 and t+1<len(tasks):
            stale = np.stack([p.send() for p in population])
            rounds += 1
    regrets = np.stack([p.audit() for p in population])
    values = np.asarray(metrics_log)
    total = np.stack([p.totals for p in population]).sum(axis=2)
    require(np.allclose(total,values[:,:,5:,0].sum(axis=0),atol=1e-10,rtol=0),"loss mismatch")
    return values,np.asarray(diagnostics),dict(
        rounds=rounds,uploads=rounds*n*64,relay=rounds*n*(n-1)*64,
        max_regret_by_level=regrets.max(axis=(0,2)).tolist(),
        max_sum_regret=regrets.sum(axis=2).max(axis=0).tolist()),history
