"""Generate frozen, strictly chronological two-date inputs from existing EPIC actions."""
from pathlib import Path
import json
import time
import numpy as np
import torch

from resource_data import observed,weights,features,pca
from resource_opt import quadratic,require
from resource_study import digest,write
from successor_metrics import ordering
from join_base import Context,group,PORTABLE

KINDS=('plain','phase','joined')


def records(events,folder,train):
    clips=json.loads(events.read_bytes())
    src,dst=ordering(clips[8:] if train else clips[:8])
    person,s,_,y=observed(events,folder,train)
    require((len(src),len(np.unique(person[src])))==((29,7) if train else (28,7)) and
            np.array_equal(person[src],person[dst]),'observations')
    return (person[src],src,dst,tuple(x[src] for x in s),tuple(x[dst] for x in s),
            tuple(t[src] for t in y),tuple(t[dst] for t in y))


def encode(activations,events,train,src):
    items=json.loads(events.read_bytes())
    seal=json.loads((activations/'identity.json').read_bytes())
    files=[]
    for i in range(8,16) if train else range(8):
        info=seal[str(i)]
        require(info==json.loads((activations/f'{i:02d}.json').read_bytes()),'activation receipt')
        for j in range(len(items[i])):
            files.append([(activations/f'{i:02d}_{j:02d}_{m}.pt',
                           info['activations'][4*j+m]) for m in range(4)])
    rows=[]
    for i in src:
        for path,expected in files[i]:
            require(digest(path)==expected,'activation')
            rows.append(torch.load(path,weights_only=True,map_location='cpu'))
    return rows


def regression(train,owner):
    p,_,_,_,cue,history,y=train
    mask=p!=owner
    w=weights(p[mask])
    center=[np.tensordot(w,t[mask],1) for t in y]
    def conditional(word,alphabet):
        mat=np.eye(alphabet)[word[mask]].T@(y[0][mask]*(mask.sum()*w[:,None]))
        mat+=4*center[0]
        return mat/mat.sum(1,keepdims=True)
    return center,conditional(history[0].argmax(1),256),conditional(cue[0],257)


def proposals(data,train,training):
    person,_,_,_,cue,history,y=data
    out=np.empty((len(person),4,3,3))
    for owner in np.unique(person):
        ix=owner==person
        require((owner in train[0])==training,'cross fit')
        center,prev,late=regression(train,owner)
        base=[np.broadcast_to(v,(ix.sum(),*v.shape)) for v in center]
        carried=[prev[history[0][ix].argmax(1)],*(v[ix] for v in history[1:])]
        t,v,a=(x[ix] for x in cue)
        glimpse=[late[t],v,np.tile(a,(1,2)),np.stack([v,v],1)]
        for j in range(4):
            out[ix,j]=quadratic(base[j],carried[j],glimpse[j],y[j][ix],j==0)
    return out


def gates(h,r,c):
    if c is None:
        u=pca(h)
        proj=h@u
        cut=float(np.median(proj))
        z=pca(r)
        score=r@z
        c=dict(first=u.tolist(),cut=cut,second=z.tolist(),
               thresholds=[float(np.median(score[(proj>cut)==i])) for i in (0,1)])
    first=(h@c['first']>c['cut']).astype(int)
    late=2*first+(r@c['second']>np.array(c['thresholds'])[first])
    require(np.array_equal(first,late//2),'filtration')
    return first,late,c


def initial(net,body,x,kind):
    if kind=='plain':
        a=net.base.initial(x,torch.ones(4))
        return a.double().numpy(),None
    h=net.begin(x,torch.ones(4),body)
    return net.readout64(h).numpy(),h.physical


def response(net,body,state,shock,kind):
    if kind=='plain':
        return np.array([shock])
    from carry_torch import carry
    def evolve(r):
        held=torch.tensor([[r]],dtype=torch.double)
        return carry(net.engine,state,held,body,steps=4).flatten().numpy()
    return evolve(shock)-evolve(0.)


def make(ctx,root,receipt,rows):
    frozen=json.loads(receipt.read_bytes())
    base,original=ctx.init(False)
    tail,joined=ctx.restore(root/'fixed_update.pt',frozen['fit']['fixed_update'])
    x=group(base,rows)
    ref=torch.stack([row[3] for row in rows]).view(-1,4,768)
    ctx.encoder_difference=float((x-ref).abs().max())
    require(ctx.encoder_difference<1e-5 if PORTABLE else torch.equal(x,ref),'cold initial')
    x=ref
    y=group(tail,rows)
    return {'plain':(original,x),'phase':(original,x),'joined':(joined,y)}


def signal(s,cue):
    return np.sqrt(np.square(features(s)-features(cue)).mean(1))


@torch.no_grad()
def prepare(store,bank,model,events,folder,activations,root,receipt,src,dest,summary):
    start=time.perf_counter()
    train=records(events,folder,True)
    person,idx,_,s,cue,*_=train
    rows=encode(activations,events,True,idx)
    ctx=Context(store,bank,model,src)
    nets=make(ctx,root,receipt,rows)
    shock=signal(s,cue)
    data=dict(person=person,q=proposals(train,train,True))
    stats={}
    rules={}
    for kind,((net,body,_),x) in nets.items():
        a,b=[],[]
        for v,z in zip(x,shock,strict=True):
            h,state=initial(net,body,v,kind)
            a.append(h)
            b.append(response(net,body,state,z,kind))
        h,r=np.stack(a),np.stack(b)
        f,g,c=gates(h,r,None)
        require(np.all(np.bincount(g,minlength=4)>0),'support')
        rules[kind]=c
        data[kind+'_f']=f
        data[kind+'_g']=g
        stats[kind]=dict(first=np.bincount(f).tolist(),last=np.bincount(g).tolist(),
                      max_response=float(abs(r).max()),initial_dim=h.shape[1],response_dim=r.shape[1])
    ctx.check()
    dest.mkdir(mode=0o700)
    with (dest/'training.npz').open('xb') as f:
        np.savez(f,**data)
    write(dest/'gates.json',rules)
    write(summary,dict(training=digest(dest/'training.npz'),gates=digest(dest/'gates.json'),
          events=digest(events),frozen=digest(receipt),sources=len(idx),people=len(np.unique(person)),
          encoding_rows=len(rows),features=stats,elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    prepare(*(Path(x) for x in sys.argv[1:]))
