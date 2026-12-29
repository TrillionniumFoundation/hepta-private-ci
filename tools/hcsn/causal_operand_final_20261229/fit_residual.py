"""Fit only to previously evaluated programs. All state updates happen at file boundaries."""
from base import *
from history import save
import hashlib

SCOPES=('group','key','joint','winner','detailed')
PSEUDO=(.0625,.25,1.,4.,16.)
GAINS=(.25,.5,.75,1.)
POWERS=(.85,1.,1.15,1.3,1.45,1.6)


def route(keys,p,scope):
    j,g=keys.T
    first=p.argmax(axis=1)
    if scope=='group': return g*32
    if scope=='key': return j
    if scope=='joint': return g*32+j
    if scope=='winner': return first*32+j
    if scope=='detailed': return (g*6+first)*32+j
    raise ValueError('scope')


def features(files,scope):
    actual=np.zeros((768,6))
    expected=actual.copy()
    pairs=[]
    for i,(keys,all_p,y) in enumerate(files):
        p=all_p[:,3]
        idx=route(keys,p,scope)
        if i>=64:
            pairs.append(np.stack([actual[idx],expected[idx]]))
        np.add.at(actual,(idx,y),1.)
        np.add.at(expected,idx,p)
    return np.concatenate(pairs,axis=1)


def fit(files):
    check(len(files)==128 and sum(len(y) for _,_,y in files)==44827,'support')
    lengths=[len(r[2]) for r in files[64:]]
    y=np.concatenate([r[2] for r in files[64:]])
    p=np.concatenate([r[1] for r in files[64:]])[:,3]
    scales=np.repeat(1/np.array(lengths),lengths)/len(lengths)
    lp=np.log(p)
    def score(z):
        normal=np.log(np.exp(z).sum(axis=1))
        return float((normal-z[np.arange(len(y)),y]) @ scales)
    baseline=score(lp)
    choices=[]
    counts=[]
    for scope in SCOPES:
        count,forecast=features(files,scope)
        for k in (4.,16.,64.,256.,1024.,4096.,16384.,1.e6):
            for t in POWERS:
                q=normalized(np.exp(t*lp))
                val=score(np.log(count+k*q))
                counts.append(dict(scope=scope,pseudo=k,power=t,nll=val))
        for k in PSEUDO:
            residual=np.log((count+k)/(forecast+k))
            for gain in GAINS:
                for temp in POWERS:
                    val=score(temp*lp+gain*residual)
                    choices.append(dict(scope=scope,pseudo=k,gain=gain,power=temp,nll=val))
    correction=min(choices,key=lambda v:v['nll'])
    power=min((dict(power=t,nll=score(t*lp)) for t in POWERS),key=lambda v:v['nll'])
    return dict(support=44827,development=len(y),rolling_dual=baseline,winner=correction,
                temperature=power,grid=choices,direct_count=min(counts,key=lambda v:v['nll']),counts=counts)


if __name__=='__main__':
    obj=fit(support_pass()[1])
    save(HERE/'fit.json',obj)
