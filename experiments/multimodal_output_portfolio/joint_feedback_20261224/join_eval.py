"""Reload every pair before reading held-out labels. Never emits a media payload."""
import json
import math
from pathlib import Path
import time

import numpy as np
import torch
from join_base import Context, TRAIN, TEST, MODES, tree, value, check, identity, seal
from prepare import sha, AFTER
from risk_value import ARMS, evaluate
from saved import charge
from tail_cache import output


def ce(x):
    return -math.log(math.fsum(math.exp(-v) for v in x)/len(x))


def mass(law):
    a=np.array(law)
    m=np.column_stack([a[:,4],np.repeat(a[:,:4]/2,2,axis=1)])
    w=m[0,1:,None]*m[1:]
    weights=np.r_[m[0,0],w[:,0],w[:,1:].flatten()]
    check(abs(weights.sum()-1)<1e-11 and np.all(weights>0),'path mass')
    return weights


@torch.no_grad()
def measure(ctx,pair,i,y):
    from neural_media_tree import integer_policy
    tail,b=pair
    x=ctx.features(tail,i)
    t,l,r,q=tree(b,x,y)
    law=torch.stack(l).softmax(-1).numpy()
    hard=np.array([integer_policy(b[0].policy(s))[0] for _,s in t.states],dtype=np.float64)/16
    check(np.all(hard>=1/16) and np.all(hard.sum(1)==1.),'counts')
    best=r[1:].max().item()-r[0].item()
    row=dict(immediate=r[0].item(),best_difference=best,initial_quality=q[0].tolist(),
             feature_change=(x-ctx.ref[i]).double().norm(dim=-1).tolist(),
             probability_error=float(abs(law-hard).max()))
    residual=0.
    for label,p in [('soft',law),('integer',hard)]:
        w=mass(p)
        v={}
        for key in ARMS:
            u,d=evaluate(p,r.numpy(),key)
            direct=value(l if label=='soft' else list(torch.tensor(p).log()),r,key)
            residual=max(residual,abs(u-direct.item()),max(z['reconstruction'] for z in d),
                         max(z['drift'] for z in d))
            v[key]=u
        check(residual<1e-10,'CE reconstruction')
        check(abs(v['fixed']+math.log(w@np.exp(-r.numpy())))<1e-11,'leaf reduction')
        v.update(quality=(w@q.numpy()).tolist(),fee=float(w@[float(charge(j)) for j in range(73)]),
                 root_stop=float(w[0]),double=float(w[9:].sum()))
        row[label]=v
    row['error']=residual
    return row


def describe(rows):
    r=dict(immediate=ce([x['immediate'] for x in rows]),
           max_best_difference=max(x['best_difference'] for x in rows),
           profitable_leaves=sum(x['best_difference']>0 for x in rows),
           max_probability_error=max(x['probability_error'] for x in rows),
           error=max(x['error'] for x in rows))
    for k in ('initial_quality','feature_change'):
        r[k]=np.mean([x[k] for x in rows],axis=0).tolist()
    for label in ('soft','integer'):
        v=[x[label] for x in rows]
        r[label]={}
        for k in v[0]:
            a=[x[k] for x in v]
            r[label][k]=ce(a) if k in ('fixed','budget') else np.mean(a,axis=0).tolist()
    return r


def compare(rows):
    def vals(k,label):
        return [r['immediate'] if k.startswith('stop') else r[label]['fixed'] for r in rows[k]]
    results={}
    for a,b in ([(k+'_update',k) for k in MODES]+
                [(k+s,'stop'+s) for k in ARMS for s in ('','_update')]+
                [(k+s,'fixed'+s) for k in ('neutral','budget') for s in ('','_update')]):
        r={}
        for label in ('soft','integer'):
            x,y=map(lambda k: vals(k,label),(a,b))
            d=np.subtract(x,y)
            omit=[ce(x[:i]+x[i+1:])-ce(y[:i]+y[i+1:]) for i in range(len(x))]
            r[label]=dict(delta=ce(x)-ce(y),wins=int((d>0.).sum()),losses=int((d<0.).sum()),
                          delete_one=[min(omit),max(omit)])
        results[a+'_minus_'+b]=r
    return results


def run(store,bank,model,root,manifest,src,out):
    start=time.perf_counter()
    ctx=Context(store,bank,model,src)
    raw=manifest.read_bytes()
    m=json.loads(raw)
    check(m['encoder']==ctx.initial_suffix and m['hepta']==AFTER,'initial')
    check(set(m['fit'])=={k+s for k in MODES for s in ('','_update')},'fits')
    pairs={'initial':ctx.init(False)}
    for k,v in m['fit'].items():
        pairs[k]=ctx.restore(root/(k+'.pt'),v)
    result={}
    for split,ids in [('train',TRAIN),('evaluation',TEST)]:
        y={i:ctx.targets(i) for i in ids}
        rows={}
        for k,pair in pairs.items():
            rows[k]=[measure(ctx,pair,i,y[i]) for i in ids]
            ctx.check()
            v=m if k=='initial' else m['fit'][k]
            check(seal(pair[0])==v['encoder'] and identity(pair[1])==v['hepta'],'unchanged')
            print(split,k,round(time.perf_counter()-start,2),flush=True)
        result[split]=dict(arms={k:describe(v) for k,v in rows.items()},comparisons=compare(rows))
    output(out,dict(frozen=sha(raw),trees=16*len(pairs),solves=16*len(pairs)*2*3*9,
                    elapsed=time.perf_counter()-start,**result))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
