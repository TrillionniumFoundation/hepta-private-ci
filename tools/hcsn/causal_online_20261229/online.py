"""Causal HIA operator forecaster. The posterior is stored in a persistent matrix."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from collections import defaultdict
from pathlib import Path
import hashlib
import json
from time import perf_counter
import numpy as np

from corpus import HERE,CTX,LANG,save,check
from hierarchy import Suffixes,Observer,PRIOR,normalized,Field,Native,Q
from field import logits,softmax
from stem import digest,SIZES

EXPERTS=('prior_count','suffix','hcsn92','source_count','source_suffix','borrow',
         'local_history','short_context','source_decay')
K=len(EXPERTS)
GRID=(0.,4.,12.,32.,80.)
UNIFORM=np.full(K,1/K)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(group,root=HERE/'data'):
    return json.loads((root/(group+'-events.json')).read_bytes())


def contexts(tail,j):
    return [(j,tuple(tail[-k:])) for k in range(1,1+min(4,len(tail)))]


def short_keys(tail,j):
    return [(j,tuple(y for _,y in tail[-k:])) for k in range(1,1+min(3,len(tail)))]


def update(table,keys,y):
    for key in keys:
        if key not in table:
            table[key]=np.zeros(6)
        table[key][y]+=1


class Source:
    def __init__(self,files):
        self.count=np.zeros((32,6))
        self.history={}
        self.short={}
        for rows in files.values():
            tail=[]
            for _,j,y in rows:
                self.count[j,y]+=1
                update(self.history,contexts(tail,j),y)
                update(self.short,short_keys(tail,j),y)
                tail=(tail+[(j,y)])[-4:]
        self.base=normalized(self.count+12*PRIOR)


def extend(p,keys,table,previous=None):
    # Discount a source suffix to <=4 pseudo-observations per address.
    for k,key in enumerate(keys,1):
        local=table.get(key)
        donor=previous.get(key) if previous is not None else None
        if local is None and donor is None:
            continue
        c=0 if local is None else local
        escape=1+.5*k+np.count_nonzero(c)
        add=0 if donor is None else 4*donor/(8+donor.sum())
        p=normalized(c+add+escape*p)
    return p


class Candidates:
    def __init__(self,source,op=None):
        self.source=source
        self.base=Observer(op)
        self.suffix=Suffixes(op)
        self.tail=[]
        self.counts={}
        self.local={}
        self.short={}
        self.recent=defaultdict(list)
        self.pending=None

    def predict(self,j):
        check(self.pending is None,'feedback missing')
        base=self.base.predict(j)
        exact,_=self.suffix.predict(j,base)
        keys=contexts(self.tail,j)
        short=short_keys(self.tail,j)
        inner=short_keys(self.recent[j],j)
        count=normalized(self.base.seen[j]+2*self.source.base[j])
        decay=np.maximum(0.,(64*(self.base.a[j,6:]/Q)-22)/6)/.08
        self.pending=j,keys,short,inner
        return np.stack([base['prior_count'],exact,base['hcsn92'],count,
            extend(count,keys,self.counts),
            extend(count,keys,self.counts,self.source.history),
            extend(count,inner,self.local),
            extend(count,short,self.short,self.source.short),
            normalized(decay+2*self.source.base[j])])

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'bad reveal')
        j,keys,short,inner=self.pending
        self.suffix.reveal(j,y)
        self.base.reveal(y)
        update(self.counts,keys,y)
        update(self.short,short,y)
        update(self.local,inner,y)
        self.tail=(self.tail+[(j,y)])[-4:]
        self.recent[j]=(self.recent[j]+[(j,y)])[-3:]
        self.pending=None


def bank(rows,source,op=None):
    c=Candidates(source,op)
    values=[]
    ids=[]
    labels=[]
    for _,j,y in rows:
        # Commit each expert distribution before observing the answer.
        values.append(c.predict(j))
        ids.append(j)
        c.reveal(y)
        labels.append(y)
    p=np.array(values)
    check(p.shape==(len(rows),K,6) and p.min()>0 and
          abs(p.sum(axis=2)-1).max()<1e-12,'expert distribution')
    return np.array(ids),np.array(labels),p


def direct(data,prior,eta=1.,share=0.):
    ids,y,values=data
    state=np.tile(prior,(32,1))
    result=[]
    for j,answer,ps in zip(ids,y,values,strict=True):
        result.append(state[j]@ps)
        state[j]=(1-share)*normalized(state[j]*ps[:,answer]**eta)+share*prior
    return np.array(result)


class MatrixPosterior:
    """Read before answering, then edit the posterior for future visits."""
    def __init__(self,size,op,prior,eta,share):
        field=Field(size,op)
        self.H=field.H
        self.dual=field.dual
        self.identity=field.identity
        self.prior=prior.copy()
        self.eta,self.share=eta,share
        self.start=np.vstack([np.tile(logits(prior),(32,1)),np.zeros(K)])
        self.initial=(self.start.T@self.dual.T).astype('f')
        self.reset()

    def reset(self):
        self.pending=None
        self.W=self.initial.copy()
        self.expected=self.start.copy()
        self.peak=self.cost2=self.largest=0.
        self.writes=self.changed=0

    def predict(self,j,ps):
        check(self.pending is None and type(j) is int and 0<=j<32,'order')
        check(ps.shape==(K,6) and ps.min()>0 and abs(ps.sum(axis=1)-1).max()<1e-12,'experts')
        raw=(self.W@self.H[j]).astype('d')
        self.peak=max(self.peak,float(abs(raw-self.expected[j]).max()))
        posterior=softmax(raw)
        self.pending=(j,ps.copy(),posterior)
        return posterior@ps

    def reveal(self,answer):
        check(self.pending is not None and type(answer) is int and 0<=answer<6,'feedback')
        j,ps,posterior=self.pending
        q=(1-self.share)*normalized(posterior*ps[:,answer]**self.eta)+self.share*self.prior
        target=logits(q)
        w=self.W.astype('d')
        old=w@self.H[j].astype('d')
        self.W=(w+np.outer(target-old,self.dual[:,j])).astype('f')
        self.expected[j]=target
        change=float(np.linalg.norm(self.W.astype('d')-w))
        self.writes+=1
        self.changed+=int(change>0)
        self.cost2+=change**2
        self.largest=max(change,self.largest)
        self.pending=None

    def report(self):
        check(self.pending is None,'missing label')
        drift=abs(self.W.astype('d')@self.H.astype('d').T-self.expected.T)
        check(max(drift.max(),self.peak)<2e-5,'protected-key error')
        return dict(writes=self.writes,changed=self.changed,energy=self.cost2,
                    peak_norm=self.largest,read_error=self.peak,final_error=float(drift.max()),
                    silent_error=float(drift[:,-1].max()),sha256=digest(self.W))


def loss(data,p):
    labels=data[1]
    return float(-np.log(p[np.arange(len(labels)),labels]).mean())


def select():
    train=read('train')
    val=read('select')
    source=Source(train)
    panel=[bank(rows,source) for rows in val.values()]
    risk=np.array([[loss(data,data[2][:,i]) for i in range(K)] for data in panel]).mean(axis=0)
    # Selection is ex post on these files only. Source counts stay frozen.
    from itertools import product
    trials=[]
    for beta,eta,share in product(GRID,(.25,.5,1.),(0.,.05)):
        prior=.05*UNIFORM+.95*softmax(-beta*risk)
        nll=float(np.mean([loss(d,direct(d,prior,eta,share)) for d in panel]))
        trials.append(dict(beta=beta,eta=eta,share=share,prior=prior.tolist(),nll=nll))
    best=min(range(len(trials)),key=lambda i:trials[i]['nll'])
    return dict(train_files=len(train),select_files=len(val),experts=list(EXPERTS),
                trained_events=int(source.count.sum()),source_addresses=len(source.history),
                select_events=sum(len(z) for z in val.values()),macro_nll=risk.tolist(),
                grid=trials,best=best,winner=trials[best],best_single=EXPERTS[int(risk.argmin())])


if __name__=='__main__':
    obj=select()
    print(dict(zip(EXPERTS,obj['macro_nll'])),obj['winner'])
    save(HERE/'selected.json',obj)
