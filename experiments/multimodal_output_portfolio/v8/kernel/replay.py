"""Dual V5 independent scalar-law audit, causal replay and local-only file delivery."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F
import study as s
from prefix import SETS_V7
from deliver import pack, unpack, assess


def reopen(source,summary,out,seed,mode='sampled'):
    row=summary['training'][str(seed)][mode]
    path=out/f'{mode}-{seed}.pt'
    assert s.digest(path)==row['checkpoint']
    model=s.Network(source,mode)
    model.load_state_dict(torch.load(path,weights_only=True,map_location='cpu')['model'])
    assert s.signature(model)==row['trained']
    return model.eval()


def reference(net,z,p,t,st,noise,renew=False):
    # Independent implementation. Draw the conditional maximum directly.
    a=net.core.layers[0]
    x=z+net.sense(p).tanh()
    y=F.layer_norm(x,(32,),a.norm.weight,a.norm.bias,a.norm.eps)
    c,v,r,h=[st[k] for k in ('content','voltage','adaptation','event')]
    rec,reg=a.channel_gates(torch.cat([y,c],1)).sigmoid().chunk(2,1)
    sp=F.softplus
    mu=(a.drift_bias+a.drift_input(y).tanh()-sp(a.raw_recovery)*rec*v
        +sp(a.raw_regeneration)*reg*h-r)
    b=sp(a.raw_boundary)+1e-4
    sigma=sp(a.raw_diffusion)+1e-4
    end=v+t*mu+sigma*np.sqrt(t)*noise['gaussian']
    logu=noise['uniform'].log()
    maximum=.5*(v+end+((end-v).square()-2*t*sigma.square()*logu).sqrt())
    hit=(maximum>b)
    H=hit.double()
    count=(maximum/b).ceil().sub(1).clamp_min(0)
    assert torch.equal(count>0,hit) and torch.isfinite(count).all()
    next_v=end-b*count if renew else end.masked_fill(hit,0.)
    rr=(-t*sp(a.raw_adaptation_decay)).exp()*r+H*sp(a.raw_adaptation)
    w=1.-(1.-H)*(-t*sp(a.raw_content_rate)).exp()
    cc=(1.-w)*c+w*(a.content_input(y)+a.content_state(c)).tanh()
    new=dict(content=cc,voltage=next_v,adaptation=rr,event=H)
    return x+a.output(cc),new,dict(hits=int(hit.sum()),multiple=int((count>=2).sum()),
        bridged=int((hit & (end<b)).sum()),coordinates=hit.numel())


def discrepancy(a,b):
    assert a.shape==b.shape
    return float((a-b).detach().abs().max())


@torch.no_grad()
def audit(net,x,seed):
    f,im,*ps=x
    n=len(f)
    z=net.encode(f)
    st=net.core.initial_state(n,content=z)
    rng=s.seedgen(410000+seed+n)
    tape,clocks,steps=[],[],[]
    for j,p in enumerate(ps):
        with torch.enable_grad():
            a,training,aux=net.advance(z,st,p,j,rng)
        tr=aux['trace'][0]
        assert torch.isfinite(aux['kernel_log_mass']).all()
        noise={k:tr[k] for k in ('gaussian','uniform')}
        tape.append(noise)
        b,replay,_=net.advance(z,st,p,j,None,[noise])
        c,manual,info=reference(net,z,p,s.DT[j],st[0],noise)
        err_train=max([discrepancy(a,b)]+[discrepancy(training[0][k],v)
                                        for k,v in replay[0].items()])
        err_ref=max([discrepancy(b,c)]+[discrepancy(manual[k],v) for k,v in replay[0].items()])
        assert err_train==0 and err_ref<1e-12
        assert torch.equal(manual['event'],tr['hit'])
        assert (replay[0]['voltage'][tr['hit'].bool()]==0.).all()
        methods,counts=torch.unique(tr['transport_method'],return_counts=True)
        steps.append(dict(**info,max_train_error=err_train,max_reference_error=err_ref,
                         transport=dict(zip(methods.tolist(),counts.tolist()))))
        st=replay
        clocks.append(net.decode(b,im,p,j))
    return tape,[torch.stack(a,dim=1) for a in zip(*clocks)],steps


@torch.no_grad()
def compact(net,root,prefix,key,policy,tape):
    # This function has no access to audit outputs, targets or precalculated plans.
    f,im,e=s.first(root,prefix,key)
    n=len(f)
    people=np.array([r['speaker'] for r,c in s.select_rows(root,key)])
    o=s.make_order(f,people)
    buy=s.rank(1-e[o].amax(1),torch.ones(n,dtype=torch.bool),8)
    idx=o[buy]
    z=net.encode(f)
    full=net.core.initial_state(n,content=z)[0]
    def execute(j,i,p):
        prev=[{k:v[i] for k,v in full.items()}]
        noise=[{k:v[i] for k,v in tape[j].items()}]
        h,nxt,_=net.advance(z[i],prev,p,j,None,noise)
        for k,v in full.items():
            v[i]=nxt[0][k]
        return net.decode(h,im[i],p,j)
    out=execute(0,torch.arange(n),e)
    if policy=='pre':
        buy2=s.rank(s.entropy(e[o]),buy,4)
    m=s.mid(root,key,idx.tolist())
    nxt=execute(1,idx,m)
    for dst,v in zip(out,nxt,strict=True):
        dst[idx]=v
    if policy=='post':
        score=torch.zeros(n)
        score[buy]=s.entropy(m)
        buy2=s.rank(score,buy,4)
    idx2=o[buy2]
    late=s.reveal(root,key,idx2.tolist())[3]
    nxt=execute(2,idx2,late)
    for dst,v in zip(out,nxt,strict=True):
        dst[idx2]=v
    assert buy.reshape(-1,16).sum(1).eq(8).all()
    assert buy2.reshape(-1,16).sum(1).eq(4).all()
    return (buy.long()+buy2.long())[o.argsort()],out


def deliver(path,out,files):
    p,a,i,v=out
    t=torch.multinomial(p,1,generator=s.seedgen(723617+len(p)))[:,0]
    pcm=(a*32768).round().clamp(-32768,32767).numpy().astype('<i2')
    pixels=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
    packets=list(zip(t.tolist(),pcm,pixels(i),pixels(v),strict=True))
    digest=hashlib.sha256()
    for j,pkt in enumerate(packets):
        digest.update(''.join(pack(path/str(j),pkt)).encode())
    observed=[unpack(path/str(j)) for j in range(len(packets))]
    for exp,obs in zip(packets,observed,strict=True):
        assert all(np.array_equal(x,y) for x,y in zip(exp,obs,strict=True))
    return dict(**assess(observed,files),sha256=digest.hexdigest(),files=4*len(packets))


def run(entry,root,prefix,ancestor,out,delivery):
    source=s.setup(entry,ancestor)
    summary=json.loads((out/'summary.json').read_bytes())
    delivery.mkdir(exist_ok=False)
    result={}
    for key in s.KEYS:
        x,y,plans,ppl=s.data(root,prefix,key)
        n=len(ppl)
        files=[root/SETS_V7[key][0]/'PACKETS'/r['packet'] for r,c in s.select_rows(root,key)]
        result[key]={}
        for seed in s.SEEDS:
            model=reopen(source,summary,out,seed)
            tape,potential,steps=audit(model,x,seed)
            row=dict(steps=steps)
            for k,expected in plans.items():
                choice,heads=compact(model,root,prefix,key,k,tape)
                assert torch.equal(choice,expected)
                err=max(discrepancy(h,r[torch.arange(n),choice]) for h,r in zip(heads,potential))
                assert err<1e-12
                metrics=s.summarize(s.loss(heads,y))
                target=summary['evaluation'][key][str(seed)]['sampled']['summaries']['all_'+k]
                assert abs(metrics[0]-target['path_risk'][0])<1e-9
                physical=deliver(delivery/key/str(seed)/k,heads,files)
                row[k]=dict(budget=[n,n//2,n//4],max_output_error=err,values=metrics,**physical)
            result[key][seed]=row
            print(key,seed,steps[0]['hits'],row['post']['max_output_error'],
                  row['post']['files'],row['post']['correct'],flush=True)
    (delivery/'replay.json').write_text(json.dumps(result,allow_nan=False))
    print(s.digest(delivery/'replay.json'))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
