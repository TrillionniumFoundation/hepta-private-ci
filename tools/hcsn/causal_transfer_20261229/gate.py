"""Support-aware transfer with deterministic finite-state, all-outcome checks."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from pathlib import Path
import math
import sys
import json
import numpy as np
from time import perf_counter

ROOT=Path(__file__).resolve().parent
PREVIOUS=ROOT.parent/'causal_online_20261229'
sys.path.insert(0,str(PREVIOUS))
from online import (read,Source,Candidates,MatrixPosterior,EXPERTS,Native,check,Q,
                    contexts,sha,save)
from corpus import clean,events

BASE=EXPERTS.index('suffix')
LIMIT=Q//2
NAMES=('suffix','inherited','support_only','confidence','cap_only','guarded')


def rationals(p):
    # Exact normalization of the six stored binary64 values.
    check(p.shape==(6,) and p.dtype==np.float64 and p.min()>0
          and abs(p.sum()-1)<1e-12,'probability')
    f=[float(v).as_integer_ratio() for v in p]
    unit=max(d for _,d in f)
    numerators=[n*(unit//d) for n,d in f]
    return numerators,sum(numerators)


def transition(base,proposed,account):
    check(type(account) is int and LIMIT<=account<=Q,'credit')
    old,b=rationals(base)
    new,p=rationals(proposed)
    following=[]
    for v,w in zip(old,new,strict=True):
        a,d=w*b,v*p
        # Pay a maximum of log(4/3) per prediction, log(2) per interval.
        if 4*a<3*d or account*a//d<LIMIT:
            return None
        following.append(min(Q,account*a//d))
    return tuple(following)


def blend(base,model,alpha):
    if alpha==0:
        return base.copy()
    if alpha==1:
        return model.copy()
    out=base+alpha*(model-base)
    return out/out.sum()


class TransferGate:
    def __init__(self):
        self.account=Q
        self.pending=None

    def forecast(self,b,t,nominal):
        check(self.pending is None and 0<=nominal<=1,'state or nominal')
        minimum=min(t/b)
        floor=max(.75,LIMIT/self.account)
        cap=1. if minimum>=1 else max(0.,(1-floor-1e-12)/(1-minimum))
        alpha=min(nominal,cap)
        p=blend(b,t,alpha)
        next_state=transition(b,p,self.account)
        fallback=next_state is None
        if fallback:
            p=b.copy()
            alpha=0.
            next_state=transition(b,p,self.account)
        check(next_state is not None,'baseline rejected')
        self.pending=next_state
        return p,float(alpha),fallback

    def reveal(self,answer):
        check(self.pending is not None and type(answer) is int and 0<=answer<6,'sequence')
        self.account=self.pending[answer]
        self.pending=None


def confidence(t,count):
    check(type(count) is int and count>=0,'training support')
    entropy=float(-np.dot(t,np.log(t))/np.log(6))
    return math.sqrt(count/(1+count))*(1-.5*min(1.,max(0.,entropy)))


def forecast(rows,source,network,op):
    network.reset()
    candidates=Candidates(source,op)
    gates={'cap_only':TransferGate(),'guarded':TransferGate()}
    data=[]
    for _,j,y in rows:
        ps=candidates.predict(j)
        t=network.predict(j,ps)
        b=ps[BASE]
        hits=[int(source.history[k].sum()) for k in contexts(candidates.tail,j)
              if k in source.history]
        count=max(hits,default=0)
        nominal=confidence(t,count)
        prob=dict(suffix=b,inherited=t,support_only=t if count else b,
                  confidence=blend(b,t,nominal))
        stats=dict(count=count,nominal=nominal)
        for method,g in gates.items():
            target=nominal if method=='guarded' else float(count>0)
            prob[method],alpha,fallback=g.forecast(b,t,target)
            stats[method]=(alpha,g.account,min(g.pending),fallback)
        if not count:
            check(all(prob[k].tobytes()==b.tobytes() for k in NAMES[2:]),'unsupported drift')
        # Nothing through this line reads the current label for forecasting.
        data.append((np.stack([prob[k] for k in NAMES]),stats,y))
        for g in gates.values():
            g.reveal(y)
        network.reveal(y)
        candidates.reveal(y)
    return data,network.report()


def load_model(op):
    record=json.loads((PREVIOUS/'selected.json').read_bytes())
    winner=record['winner']
    return Source(read('train')),MatrixPosterior('0.1B',op,np.array(winner['prior']),
                                                 winner['eta'],winner['share'])


def read_group(name,folder):
    info=json.loads((ROOT/'sources.json').read_bytes())[name]
    panel={}
    import hashlib
    for path,blob,size in info['files']:
        raw=(folder/(blob+'.hepta')).read_bytes()
        check(len(raw)==size and hashlib.sha1(b'blob '+str(size).encode()+b'\0'+raw).hexdigest()==blob,
              'Git object '+path)
        try:
            panel[path]=events(raw.decode())
        except ValueError:
            panel[path]=None
    return panel


def extract(folder,dest):
    known={k:tuple(v) for k,v in json.loads((ROOT/'masked.json').read_bytes()).items()}
    for name in ('runtime','small'):
        panel=read_group(name,folder)
        keep,audit=clean(panel,known)
        save(dest/(name+'-audit.json'),audit)
        save(dest/(name+'-events.json'),keep)
        print(name,len(panel),len(keep),sum(map(len,keep.values())),flush=True)
