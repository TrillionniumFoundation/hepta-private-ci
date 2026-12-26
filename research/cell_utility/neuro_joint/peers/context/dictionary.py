"""One byte per public source-domain state. Absent edges use current local estimates."""
from collections import Counter
from math import log
import numpy as np

from hia_online.check import require
from ..online import metrics,soft
from .online import Client

LEVELS = ("primary","uniform","per_entry","exact","minimum_one","sham")


def codebook(seq):
    counts = Counter(bytes(row) for e in seq for row in e["features"])
    require(sum(counts.values())==7725 and len(counts)>=64 and
            all(len(k)==64 and set(k)<={0,1} for k in counts),"source features")
    return {k:i for i,k in enumerate(sorted(counts,key=lambda k:(-counts[k],k))[:64])}


def wire(scores):
    q = np.asarray(scores)
    require(q.shape==(64,) and np.all((q==-1)|((q>=0)&(q<=1))),"dictionary")
    return np.where(q==-1,0,1+np.rint(q*254)).astype(np.uint8).tobytes()


def read(payload):
    require(type(payload) is bytes and len(payload)==64,"64-byte message")
    x = np.frombuffer(payload,dtype=np.uint8).astype(float)
    return np.where(x>0,(x-1)/254,-1)


def snapshot(client,book,minimum):
    p = client.send()
    exact = np.full(64,-1.)
    for key,i in book.items():
        n = client.counts[1][key]
        if n>=minimum:
            c = 4*key[0]+2*key[11]+key[2]
            exact[i] = (client.sums[1][key]+4*p[c])/(n+4)
    return exact


def envelopes(clients,book):
    exact = np.stack([snapshot(c,book,4) for c in clients])
    rounded = np.stack([read(wire(v)) for v in exact])
    more = np.stack([read(wire(snapshot(c,book,1))) for c in clients])
    require(np.max(abs(rounded-exact))<=1/508+1e-14,"rounding")
    return np.stack([rounded,exact,more,np.roll(rounded,17,axis=1)])


class Selector:
    def __init__(self,i,n,book):
        self.local = Client(i,n)
        self.i,self.n,self.book = i,n,book
        self.loss = np.zeros((4,n))
        self.bound = np.zeros(4)
        self.actual = np.zeros(4)
        self.entry = np.zeros((65,n))
        self.entry_actual = np.zeros(65)
        self.entry_bound = np.zeros(65)

    def predict(self,keys,packets):
        n = np.asarray([self.local.counts[1][u[2]] for u in keys])
        s = np.asarray([self.local.sums[1][u[2]] for u in keys])
        p = self.local.send()[[u[0] for u in keys]]
        q = (s+4*p)/(n+4)
        k = np.asarray([self.book.get(u[2],64) for u in keys])
        view = packets[:,:,np.minimum(k,63)].transpose(0,2,1).copy()
        view[:,k==64] = -1
        view[:,:,self.i] = -1
        priors = np.where(view<0,p[None,:,None],view)
        proposed = (s[None,:,None]+4*priors)/(n[None,:,None]+4)
        require(np.allclose(proposed[0,:,self.i],q,atol=1e-13,rtol=0),"own")
        require(np.all(abs(proposed[0]-proposed[1])<=4/(n[:,None]+4)/508+1e-14),"direct")
        # Main, exact, lower threshold and sham use their own independent histories.
        weights = soft(self.loss[:4])
        selected = (proposed*weights[:,None,:]).sum(axis=2)
        uniform = proposed[0].mean(axis=1)
        per = (proposed[0]*soft(self.entry[k])).sum(axis=1)
        allp = np.column_stack([selected[0],uniform,per,*selected[1:],q])
        peers = np.sum(view[0]>=0,axis=1)
        def decision(v):
            return np.where(v>.5+1e-12,1,np.where(v<.5-1e-12,-1,0))
        status = np.column_stack((k<64,peers>0,peers,abs(q-selected[0])>1e-12,
                                  decision(q)!=decision(selected[0])))
        return allp,k,proposed,status

    def update(self,keys,issued,y):
        pred,k,proposed,status = issued
        require(y.shape==(len(keys),) and np.isin(y,[0,1]).all(),"target")
        raw = (proposed-y[None,:,None])**2
        loss = raw.sum(axis=1)
        self.loss[:4] += loss
        self.actual[:4] += ((pred[:,[0,3,4,5]]-y[:,None])**2).sum(axis=0)
        self.bound[:4] += np.ptp(loss,axis=1)**2/16
        for j in np.unique(k):
            mask = k==j
            dl = raw[0,mask].sum(axis=0)
            self.entry[j] += dl
            self.entry_actual[j] += ((pred[mask,2]-y[mask])**2).sum()
            self.entry_bound[j] += np.ptp(dl)**2/16
        for (c,_,r),bit in zip(keys,y,strict=True):
            self.local.coarse[c] += [1,int(bit)]
            self.local.sums[1][r] += int(bit)
            self.local.counts[1][r] += 1
        return np.array([metrics(a,y) for a in pred.T]),status.sum(axis=0),len(y)

    def audit(self):
        r = self.actual[:4]-self.loss[:4].min(axis=1)
        b = 2*log(self.n)+self.bound[:4]
        e = self.entry_actual-self.entry.min(axis=1)
        f = 2*log(self.n)+self.entry_bound
        require(np.all(r<=b+1e-9) and np.all(e<=f+1e-9),"delayed bound")
        return [r[0],b[0],e.sum(),f.sum()]


def simulate(tasks,book,trace=False):
    n = len(tasks[0])
    clients = [Selector(i,n,book) for i in range(n)]
    packets = envelopes([p.local for p in clients],book)
    records,details,lengths,history = [],[],[],[]
    rounds = 0
    for t,batch in enumerate(tasks):
        require(len(batch)==n and n>=2,"roster")
        forecasts = [p.predict(batch[i][0],packets) for i,p in enumerate(clients)]
        if trace:
            history.append([r[0] for r in forecasts])
        results = [p.update(keys,f,y) for p,(keys,y),f in zip(clients,batch,forecasts,strict=True)]
        records.append([v[0] for v in results])
        details.append([v[1] for v in results])
        lengths.append([v[2] for v in results])
        if (t+1)%8==0 and t+1<len(tasks):
            packets = envelopes([p.local for p in clients],book)
            rounds += 1
    audit = np.array([p.audit() for p in clients])
    return (np.asarray(records),np.asarray(details),np.asarray(lengths),
            dict(rounds=rounds,upload_bytes=rounds*n*64,relay_bytes=rounds*n*(n-1)*64,
                 worst_regret=float(audit[:,0].max()),max_bound=float(audit[:,1].max()),
                 worst_entry_sum=float(audit[:,2].max()),max_entry_bound=float(audit[:,3].max())),
            history)
