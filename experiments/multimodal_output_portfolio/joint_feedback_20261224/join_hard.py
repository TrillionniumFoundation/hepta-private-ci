"""Counterfactual score on integer losses and feedback summaries, no media synthesis or files."""
import json
import math
import time
from pathlib import Path

import numpy as np
import torch

from join_base import Context, TRAIN, TEST, check, identity, seal
from join_eval import mass, ce
from prepare import sha
from saved import charge
from tail_cache import output


def readout(m,h,target,needed):
    import neural_media_codecs as codec
    check(bool(target[0]),'valid target')
    if not m:
        tokens=h.argmax(-1).tolist()
        end=tokens.index(256) if 256 in tokens else 64
        decoded=codec.decode(0,bytes(tokens[:end]))
        text=float(codec.quality(0,decoded,target))
        return text,codec.feedback(0,decoded) if needed else None,decoded[0],bool(decoded[0] and decoded[1])
    # Evaluate a quantized squared-error reduction and, if required, 15 block
    # means from normalized neural activations. No codec output stream is built.
    n=h.numel()
    acoustic=m==2
    span=65535 if acoustic else 255
    flat=h.flatten().double()
    expected=torch.tensor(target[1],dtype=torch.float64)
    def block(x,y):
        if acoustic:
            err=torch.round(32767.*x)-y
            mean=float(torch.round(32767.*x).sum()/(len(x)*32768.)) if needed else None
        else:
            err=torch.round(127.5*(1.+x))-y
            mean=sum(v/127.5-1 for v in torch.round(127.5*(1.+x)).tolist())/len(x) if needed else None
        return int(err.square().sum()),mean
    if needed:
        pieces=[slice(n*j//15,n*(j+1)//15) for j in range(15)]
        err,mu=zip(*(block(flat[i],expected[i]) for i in pieces))
        diff=sum(err)
        feedback=[*mu,1.]
    else:
        diff,_=block(flat,expected)
        feedback=None
    return 1.-diff/(n*span**2),feedback,True,True


def upper(r):
    # Upper bound under privileged access to all realized qualities. The
    # action is chosen before its independent innovation, at both dates.
    z=list(np.exp(-r))
    for i in reversed(range(9)):
        options=[sum(z[8*i+j:8*i+j+2])/2 for j in [1,3,5,7]]
        z[i]=min(z[i],min(options))
    return -math.log(z[0])


@torch.no_grad()
def graph(bundle,x,y,hard):
    from neural_media_tree import integer_policy
    from neural_media_model import soft_feedback
    m,body,proj=bundle
    root=m.begin(x,torch.ones(4),body)
    law=[]
    q=[None]*73
    def count(state):
        law.append(np.array(integer_policy(m.policy(state))[0])/16)
    def head(state,k,sign,first=False):
        u=m.head(state,k,sign)
        a,f,ok,live=readout(k,u,y[k],first and hard)
        if first:
            f=torch.tensor(f,dtype=torch.float64) if hard else soft_feedback(k,u).double()
        return (a,ok,live),f
    def keep(i,cache):
        check(q[i] is None,'path')
        q[i]=[a[0] for a in cache]+list(cache[0][1:])
    count(root)
    init=[head(root,m,0)[0] for m in range(4)]
    keep(0,init)
    for j in range(8):
        i,k=j+1,j//2
        p=init.copy()
        p[k],f=head(root,k,2*(j%2)-1,True)
        keep(i,p)
        state=m.observe(root,k,f,body,proj,kind='differentiable_feedback').state
        count(state)
        for u in range(8):
            v=p.copy()
            v[u//2]=head(state,u//2,2*(u%2)-1)[0]
            keep(8*i+u+1,v)
    p=mass(np.array(law))
    a=np.array(q)
    score=a[:,:4].sum(1)/8+a[:,:4].min(1)/2
    fees=np.array([float(charge(i)) for i in range(73)])
    r=score-fees
    return dict(policy=-math.log(p@np.exp(-r)),immediate=float(r[0]),oracle=upper(r),
                policy_components=(p@a).tolist(),initial_components=a[0].tolist(),
                fee=float(p@fees),gross=float(p@score),stop=float(p[0]),
                best=float(r[1:].max()-r[0])),np.array(law)


def summarize(rows):
    return {k:(ce([r[k] for r in rows]) if k in ('immediate','policy','oracle') else
            np.mean([r[k] for r in rows],axis=0).tolist()) for k in rows[0]}


def compare(group):
    def chosen(k):
        return 'immediate' if k.startswith('stop') else 'policy'
    def contrast(x,y):
        d=np.array(x)-np.array(y)
        leave=[ce(x[:j]+x[j+1:])-ce(y[:j]+y[j+1:]) for j in range(len(x))]
        return dict(delta=ce(x)-ce(y),win=int((d>1e-12).sum()),loss=int((d< -1e-12).sum()),
                    delete_one=[min(leave),max(leave)])
    result={}
    for a,b in [(k+'_update',k) for k in ('fixed','budget','neutral','stop')]+[
                (k+s,m+s) for k,m in (('fixed','stop'),('budget','fixed'),('neutral','fixed'))
                for s in ('','_update')]:
        x,y=([r[chosen(k)] for r in group[k]] for k in (a,b))
        result[a+'_minus_'+b]=contrast(x,y)
    return result


def run(store,bank,model,root,manifest,src,out):
    t0=time.perf_counter()
    ctx=Context(store,bank,model,src)
    receipt=json.loads(manifest.read_bytes())
    pairs={'initial':ctx.init(False)}
    for k,v in receipt['fit'].items():
        pairs[k]=ctx.restore(root/(k+'.pt'),v)
    result={}
    with torch.no_grad():
        for part,ids in [('train',TRAIN),('evaluation',TEST)]:
            target={i:ctx.targets(i) for i in ids}
            batch={}
            diag={}
            for k,(tail,bundle) in pairs.items():
                gap=[]
                changes=0
                for i in ids:
                    x=ctx.features(tail,i)
                    a,p=graph(bundle,x,target[i],False)
                    b,q=graph(bundle,x,target[i],True)
                    check(a['immediate']==b['immediate'] and np.array_equal(p[0],q[0]),'initial')
                    changes+=int((p!=q).any(-1).sum())
                    gap.append(abs(a['policy']-b['policy']))
                    batch.setdefault('quality',{}).setdefault(k,[]).append(a)
                    batch.setdefault('both',{}).setdefault(k,[]).append(b)
                ctx.check()
                bound=receipt if k=='initial' else receipt['fit'][k]
                check(seal(tail)==bound['encoder'] and identity(bundle)==bound['hepta'],'unchanged')
                diag[k]=dict(changed=changes,max_feedback_gap=max(gap))
                print(part,k,round(time.perf_counter()-t0,2),flush=True)
            result[part]={method:dict(arms={k:summarize(rows) for k,rows in data.items()},
                         comparisons=compare(data)) for method,data in batch.items()}
            result[part]['feedback']=diag
    output(out,dict(frozen=sha(manifest.read_bytes()),elapsed=time.perf_counter()-t0,
                    closed_trees=16*len(pairs)*2,**result))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
