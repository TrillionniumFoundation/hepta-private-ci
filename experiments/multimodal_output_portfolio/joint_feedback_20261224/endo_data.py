"""Split-specific inputs. Only visible proposal geometry enters the controller."""
import json
import numpy as np
import torch
from forward_data import Context,records,encode,signal,proposals
from guard_study import reference,weights,require,digest,write
from endo_control import Controller,Utility,reward
from resource_opt import C,aggregate


def sample(args,src,frozen,inputs,root,old,path,fit):
    ctx=Context(*args[:3],src)
    _,bundle=ctx.init(False)
    _,_,_,events,folder,cache,_,prior=args
    manifest=json.loads(frozen.read_bytes())
    require(manifest['events']==digest(events) and manifest['frozen']==digest(prior),'encoder')
    field='training' if fit else 'cache'
    require(digest(path)==json.loads(inputs.read_bytes())[field],'fold')
    training=records(events,folder,True)
    data=training if fit else records(events,folder,False)
    p,idx,_,s,cue,*_=data
    rows=encode(cache,events,fit,idx)
    x=torch.stack([item[3] for item in rows]).view(len(idx),4,768)
    shock=torch.tensor(signal(s,cue))
    with np.load(path,allow_pickle=False) as d:
        q=d['q']
        require(np.array_equal(p,d['person']) and np.array_equal(weights(p),d['w'])
                and np.array_equal(q,proposals(data,training,fit)),'private inputs')
        ref=reference(root,old)
        objective=Utility(q,d['w'],d['phase'],ref)
    geometry=torch.tensor(q[:,:,:2,:2].copy())
    require(geometry.is_contiguous() and not geometry.requires_grad and
            len(p)==(29 if fit else 28),'observable')
    return ctx,bundle,ref,p,(x,geometry,shock),objective


def account(a,b):
    first=a.detach().numpy()
    last=b.detach().numpy()
    total=first+last
    cap=1+total@C
    require(np.isfinite(cap).all() and cap.max()<16+1.e-10 and
          min(first.min(),last.min())>=0 and total.max()<1+1.e-11 and
          first.max()<=.12+1.e-11,'admission')
    return cap


def verify(policy,inputs,action,scalar=False):
    # Recompute on a different path and check non-anticipation exactly.
    x,g,d=inputs
    with torch.no_grad():
        a,b,h,r,u=policy(x,g,d,action,scalar)
        cap=account(a,b)
        a2,b2,h2,_,_=policy(x,g.flip(0),d.flip(0),action,scalar)
        require(torch.equal(a,a2) and torch.equal(h,h2),'first stage')
        alt=policy.finish(h,a,g,d,not action,scalar)
        values=[float((v-z).abs().max()) for v,z in zip((u,r,b),alt[::-1],strict=True)]
        return dict(cue_effect=float((b-b2).abs().max()),action_effect=values,peak=float(cap.max()))


def compare(policy,inputs,action,n):
    x,geom,d=[v[:n] for v in inputs]
    left=policy(x,geom,d,action)
    right=policy(x,geom,d,action,True)
    inputs=list(policy.parameters())
    diffs=[]
    vjp=[]
    for a,b in zip(left,right,strict=True):
        diffs.append(float((a-b).detach().abs().max()))
    def gradient(row):
        y=sum((v*torch.sin(torch.arange(v.numel(),dtype=torch.double)).reshape_as(v)).sum()
              for v in row)
        return torch.autograd.grad(y,inputs)
    nwords=0
    for a,b in zip(gradient(left),gradient(right),strict=True):
        nwords+=a.numel()
        vjp.append(float((a-b).abs().max()))
    require(max(diffs)<1.e-9 and max(vjp)<1.e-6,'physical replay')
    return dict(rows=len(x),coordinates=nwords,forward=max(diffs),grad=max(vjp))
