"""Simultaneous finite-tree NDU updates from a single, pinned initial condition."""
import math
from pathlib import Path
import time
import torch
from join_base import Context, MODES, TRAIN, tree, check, identity, full, value, seal
from prepare import sha, AFTER
from tail_cache import output


def grads(v,tensors):
    g=torch.autograd.grad(v,tensors,allow_unused=True,retain_graph=True)
    return [torch.zeros_like(p) if u is None else u for p,u in zip(tensors,g,strict=True)]


def split(mode,l,r,named):
    # Cut at the terminal rewards or at the log probabilities. The remaining
    # paths include the derivative of the intermediate state in both cases.
    pars=list(named.values())
    total=grads(value(l,r,mode),pars)
    content=grads(value([z.detach() for z in l],r,mode),pars)
    route=grads(value(l,r.detach(),mode),pars)
    audit={}
    for label,idx in [('encoder',lambda s:s.startswith('e64.')),
                      ('hepta',lambda s:not s.startswith('e64.')),
                      ('adapter',lambda s:s.startswith('base.adapter')),
                      ('output',lambda s:s.startswith('base.head')),
                      ('policy',lambda s:s.startswith('base.policy')),
                      ('readback',lambda s:s.startswith('projection.')),
                      ('phase',lambda s:s.startswith('phase.'))]:
        def vector(g):
            return torch.cat([p.detach().double().flatten() for n,p in zip(named,g) if idx(n)])
        if label=='encoder' and not any(idx(n) for n in named):
            continue
        a,b,c=map(vector,[total,content,route])
        err=(a-b-c).abs().max().item()
        check(err<2e-6,'gradient split')
        audit[label]=dict(total=a.norm().item(),content=b.norm().item(),route=c.norm().item(),
                          dot=torch.dot(b,c).item(),error=err)
    return audit


def fit(ctx,mode,update,target,path):
    start=time.perf_counter()
    tail,bundle=ctx.init(update)
    named=dict(bundle[0].named_optimizer_tensors(*bundle[1:]))
    check(len(named)==18 and sum(t.numel() for t in named.values())==825228,'active')
    blocks=[dict(params=list(named.values()),lr=.0003)]
    if update:
        sub={'e64.'+k:t for k,t in tail.named_parameters()}
        check(len(sub)==5 and sum(t.numel() for t in sub.values())==918528,'suffix')
        blocks.append(dict(params=list(sub.values()),lr=.00005))
        named.update(sub)
    opt=torch.optim.Adam(blocks,betas=(.9,.999),eps=1e-8,weight_decay=0.,foreach=False)
    history=[]
    norms={k:0. for k in named}
    for j in range(6):
        startstep=time.perf_counter()
        opt.zero_grad(set_to_none=True)
        terms=[]
        for i in TRAIN:
            x=ctx.features(tail,i,j==0)
            t,l,r,q=tree(bundle,x,target[i])
            if i==TRAIN[0] and j==0:
                audit={} if mode=='stop' else split(mode,l,r,named)
            v=value(l,r,mode)
            loss=-v if mode=='neutral' else torch.exp(-v)
            terms.append(loss.item())
            loss.backward()
            del x,t,l,r,q,v,loss
        denom=len(TRAIN) if mode=='neutral' else math.fsum(terms)
        before=-math.fsum(terms)/len(TRAIN) if mode=='neutral' else -math.log(denom/len(TRAIN))
        for k,p in named.items():
            if p.grad is None:
                check(mode=='stop','incomplete')
                continue
            p.grad.div_(denom)
            norms[k]=max(norms[k],p.grad.double().norm().item())
        norm=float(torch.nn.utils.clip_grad_norm_(list(named.values()),1.,error_if_nonfinite=True))
        opt.step()
        with torch.no_grad():
            for k,p in named.items():
                if not k.startswith('e64.'):
                    cap=1. if k.startswith('phase.U_') or k=='projection.weight' else 4.
                    p.clamp_(-cap,cap)
        history.append(dict(utility_before=before,norm=norm))
        print(mode,update,j+1,round(before,9),round(time.perf_counter()-startstep,2),flush=True)
    changes={}
    def diff(n,a,b):
        d=int(torch.count_nonzero(a.detach()!=b.detach()))
        if n in named:
            changes[n]=d
        else:
            check(not d,'locked weights')
    for (n,p),(k,u) in zip(full(bundle),full(ctx.template),strict=True):
        check(n==k,'layout')
        diff(n,p,u)
    for n,p in tail.named_parameters():
        diff('e64.'+n,p,ctx.weights[n])
    if mode=='stop':
        for n in ('base.policy_w','base.policy_b','projection.weight','projection.bias','phase.U_0'):
            check(not changes[n] and not norms[n],'off path')
    ctx.check()
    with path.open('xb') as f:
        torch.save((tail.state_dict(),tuple((n,t.detach()) for n,t in full(bundle))),f)
    record=dict(steps=history,gradient=audit,max_norm=norms,changed=changes,
                hepta=identity(bundle),encoder=seal(tail),file=sha(path.read_bytes()),
                elapsed=time.perf_counter()-start)
    ctx.restore(path,record)
    return record


def run(store,bank,model,root,report):
    root.mkdir(mode=0o700)
    ctx=Context(store,bank,model,root/'source')
    target={i:ctx.targets(i) for i in TRAIN}
    results={}
    for mode in ('fixed','stop','neutral','budget'):
        for update in (False,True):
            name=mode+('_update' if update else '')
            results[name]=fit(ctx,mode,update,target,root/(name+'.pt'))
            output(root/(name+'.json'),results[name])
    output(report,dict(hepta=AFTER,encoder=ctx.initial_suffix,files=ctx.files,fit=results))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
