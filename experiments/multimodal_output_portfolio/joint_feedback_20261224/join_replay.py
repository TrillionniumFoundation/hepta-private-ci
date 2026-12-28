"""Offline cold replay through all original input towers, original output graph and Adam."""
import json
import math
from collections import Counter
from pathlib import Path
import time
import torch
from join_base import Context, TRAIN, TEST, tree, identity, seal, value, check

from prepare import sha
from tail_cache import assets, stage, Tail, preprocess, pool, input_bytes, output


def build(tail,b):
    head=dict(b[0].named_optimizer_tensors(*b[1:]))
    other={'e64.'+k:p for k,p in tail.named_parameters()}
    opt=torch.optim.Adam([dict(params=list(head.values()),lr=.0003),
                          dict(params=list(other.values()),lr=.00005)],
                         betas=(.9,.999),eps=1e-8,weight_decay=0.,foreach=False)
    return dict(**head,**other),opt


def update(named,opt,total):
    for p in named.values():
        p.grad.div_(total)
    n=float(torch.nn.utils.clip_grad_norm_(list(named.values()),1.,error_if_nonfinite=True))
    opt.step()
    with torch.no_grad():
        for k,p in named.items():
            if not k.startswith('e64.'):
                cap=1. if k.startswith('phase.U_') or k=='projection.weight' else 4.
                p.clamp_(-cap,cap)
    return n


def run(store,source,model,root,manifest,src,out):
    t0=time.perf_counter()
    ctx=Context(store,source/'bank_01',model,src)
    receipt=json.loads(manifest.read_bytes())
    arm='fixed_update'
    meta=receipt['fit'][arm]
    cold,head=ctx.restore(root/(arm+'.pt'),meta)
    rows,bank,codec,revision,processor,enc=stage(model,source)
    live=Tail(enc)
    check(seal(live)==ctx.initial_suffix==receipt['encoder'],'baseline')
    live.load_state_dict(cold.state_dict(),strict=True)
    live.requires_grad_(True)
    cold.requires_grad_(True)
    check({id(v) for v in enc.parameters() if v.requires_grad}=={id(v) for v in live.parameters()},
          'live trainable coordinates')
    check(seal(live)==seal(cold)==meta['encoder'],'installed')
    _,twin=ctx.restore(root/(arm+'.pt'),meta)
    counts=Counter()
    def hook(key):
        def count(*args):
            counts[key]+=1
        return count
    handles=[m.register_forward_pre_hook(hook(k)) for k,m in
             [('vision',enc.vision_tower),('audio',enc.audio_tower),('language',enc.language_model)]]
    first,opt1=build(live,head)
    second,opt2=build(cold,twin)
    check(list(first)==list(second) and len(first)==23,'trainable pair')
    n=components=0
    max_err=0.
    stats={}
    print('joint model ready',round(time.perf_counter()-t0,2),flush=True)
    # Score the already frozen evaluation policy first. Gradients and the
    # additional equivalence step use only the training portion, with no re-score.
    for part,ids in [('evaluation',TEST),('train',TRAIN)]:
        active=part=='train'
        terms=[]
        for i in ids:
            with torch.set_grad_enabled(active):
                vectors=[]
                for m,r in enumerate(rows[i]['inputs']):
                    batch=preprocess(m,input_bytes(bank,r),codec,processor)
                    h,l,mask,_=ctx.rows[4*i+m]
                    check(torch.equal(mask,batch['attention_mask'].unsqueeze(-1).float()),'token mask')
                    z=enc(**batch).last_hidden_state
                    with torch.no_grad():
                        check(torch.equal(z,cold(h,l)),'token parity')
                    vectors.append(pool(z,mask))
                    n+=1
                a=torch.cat(vectors,dim=0)
                b=ctx.features(cold,i)
                check(torch.equal(a,b),'embedding parity')
                y=ctx.targets(i)
                def objective(bundle,x):
                    t,l,r,q=tree(bundle,x,y)
                    return value(l,r,'fixed'),torch.stack(l),r,q
                x=objective(head,a)
                u=objective(twin,b)
                for item,other in zip(x,u,strict=True):
                    check(torch.equal(item,other),'joint law parity')
                loss=torch.exp(-x[0])
                terms.append(loss.item())
                if active:
                    loss.backward()
                    torch.exp(-u[0]).backward()
                    for key,p in first.items():
                        g=p.grad
                        check(g is not None and torch.isfinite(g).all(),'live gradient')
                        delta=float((g-second[key].grad).abs().max())
                        max_err=max(max_err,delta)
                        check(delta==0,'gradient identity')
                        components+=g.numel()
                del x,u,a,b,vectors,z
            print(part,n,round(time.perf_counter()-t0,2),flush=True)
        stats[part]=-math.log(math.fsum(terms)/len(terms))
    for h in handles:
        h.remove()
    check(counts==dict(language=64,vision=32,audio=16) and n==64,'tower coverage')
    check(identity(head)==identity(twin)==meta['hepta'],'frozen')
    norms=[update(d,opt,math.fsum(terms)) for d,opt in ((first,opt1),(second,opt2))]
    check(norms[0]==norms[1] and identity(head)==identity(twin)!=meta['hepta'] and
          seal(live)==seal(cold)!=meta['encoder'],'next step')
    changed={k:int(torch.count_nonzero(v.detach()!=ctx.weights[k])) for k,v in live.named_parameters()}
    step=dict(norm=norms[0],hepta=identity(head),encoder=seal(live),change_from_initial=changed)
    live.load_state_dict(ctx.weights,strict=True)
    check(seal(live)==ctx.initial_suffix and assets(model)==revision,'restored')
    ctx.check()
    output(out,dict(arm=arm,manifest=sha(manifest.read_bytes()),loaded=meta['encoder'],
          hepta=meta['hepta'],revision=revision,counts=dict(counts),matched_inputs=n,
          parameters=sum(p.numel() for p in first.values()),gradient_coordinates=components,
          max_gradient_error=max_err,trees=len(rows),replayed_step=step,utility=stats,
          restored=True,elapsed=time.perf_counter()-t0))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
