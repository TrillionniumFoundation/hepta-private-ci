"""Observable gates for the four-output floor study. No target is passed to the gate."""
import json
import numpy as np
import torch

from resource_data import weights
from resource_opt import require
from forward_data import records,encode,Context,initial,response,signal,gates,make,proposals,regression
from stop_price import digest,write

PAIRS=('phase','plain','joined','phase_direct','plain_phase')
LATE=('shock2','shock4','language','confidence')
NAMES=PAIRS+LATE


def late_features(train,owners,cue):
    value=[]
    for i in np.unique(owners):
        ix=np.flatnonzero(owners==i)
        base,_,table=regression(train,i)
        cond=table[cue[ix]]
        for j,p in zip(ix,cond,strict=True):
            value.append((j,np.linalg.norm(p-base[0]),p.max()))
    value.sort(key=lambda z:z[0])
    return np.array(value)[:,1:]


def divide(x,cond,split=None):
    if split is None:
        split=[float(np.median(x[cond==i])) if (cond==i).any() else float(np.median(x))
               for i in (0,1)]
    return 2*cond+(x>np.array(split)[cond]),split


def features(people,visible,cue,train,states,rules,extra=None):
    fit=extra is None
    if fit:
        extra={}
    dist,conf=late_features(train,people,cue[0]).T
    shock=signal(visible,cue)
    out={}
    for kind,(h,r) in states.items():
        f,g,_=gates(h,r,rules[kind])
        out[kind]=g
    for name,x in [('phase_direct',shock),('plain_phase',states['phase'][1]@rules['phase']['second'])]:
        f=out[name.split('_')[0]]//2
        out[name],cuts=divide(x,f,extra.get(name))
        if fit:
            extra[name]=cuts
    for key,x in [('shock2',shock),('shock4',shock),('language',dist)]:
        thresholds=(np.quantile(x,[.5] if key=='shock2' else [.25,.5,.75]).tolist()
                    if fit else extra[key])
        out[key]=np.searchsorted(thresholds,x,side='left')
        if fit:
            extra[key]=thresholds
    threshold=float(np.median(conf)) if fit else extra['conf']
    out['confidence'],cut=divide(shock,(conf>threshold).astype(int),extra.get('confidence'))
    if fit:
        extra.update(conf=threshold,confidence=cut)
    return out,extra


@torch.no_grad()
def extract(store,bank,model,events,folder,activations,joined,original,src,prepared,source,
            base,fit,gated):
    info=json.loads(source.read_bytes())
    prior=json.loads(base.read_bytes())
    require(digest(events)==info['events'] and digest(original)==info['frozen'] and
            digest(prepared/'gates.json')==info['gates'] and prior['replay']['labels']==174,'origin')
    rules=json.loads((prepared/'gates.json').read_bytes())
    ctx=Context(store,bank,model,src)
    train=records(events,folder,True)
    data=train if fit else records(events,folder,False)
    person,idx,_,s,cue,_,_=data
    nets=make(ctx,joined,original,encode(activations,events,fit,idx))
    diff=prior['replay']['training_features' if fit else 'evaluation_features']
    require(diff==ctx.encoder_difference,'features')
    shock=signal(s,cue)
    states={}
    for kind,((net,body,_),x) in nets.items():
        early=[initial(net,body,v,kind) for v in x]
        h=np.stack([v for v,_ in early])
        r=np.stack([response(net,body,state,a,kind) for (_,state),a in zip(early,shock,strict=True)])
        states[kind]=h,r
    extra=None if fit else json.loads((gated/'extra.json').read_bytes())
    groups,extra=features(person,s,cue,train,states,rules,extra)
    q=proposals(data,train,fit)
    ctx.check()
    if fit:
        require(digest(prepared/'training.npz')==info['training'],'private data')
        with np.load(prepared/'training.npz',allow_pickle=False) as z:
            require(np.max(abs(z['q']-q))<1.e-12,'payoff')
            for k in nets:
                require(np.array_equal(z[k+'_g'],groups[k]),'training gates')
        gated.mkdir(mode=0o700)
        write(gated/'extra.json',extra)
    return person,weights(person),q,groups
