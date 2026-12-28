"""Core-only short continuation on the old 96-row FIT set."""
import hashlib
import json
from pathlib import Path
import sys
import time

import torch
import compare as c

s=c.s
STEPS=20
EXTRA=2014000


def frozen(model):
    h=hashlib.sha256()
    for name,x in sorted(model.state_dict().items()):
        if not name.startswith('core.'):
            h.update(name.encode())
            h.update(x.numpy().tobytes())
    return h.hexdigest()


def tune(net,fit,metric,seed,clock,out):
    before=frozen(net)
    initial=s.signature(net)
    net.train()
    net.requires_grad_(False)
    net.core.requires_grad_(True)
    params=list(net.core.parameters())
    opt=torch.optim.AdamW(params,lr=.0005,weight_decay=.002)
    rng=s.seedgen(seed+921600)
    trace=[]
    start=time.perf_counter()
    for k in range(1,STEPS+1):
        opt.zero_grad()
        loss,risk,events=metric(net,*fit[:2],rng)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(params,.25,error_if_nonfinite=True)
        if k in (1,5,10,15,20):
            trace.append([k,float(loss.detach())*3,float(risk),float(norm),events.tolist()])
        opt.step()
    elapsed=time.perf_counter()-start
    assert frozen(net)==before and s.signature(net)!=initial
    path=out/f'{clock}-{seed}.pt'
    torch.save(dict(core=net.core.state_dict(),rng=rng.get_state(),optimizer=opt.state_dict(),
                    steps=STEPS,clock=clock),path)
    return dict(initial=initial,frozen=before,trained=s.signature(net),trace=trace,
                seconds=elapsed,checkpoint=s.digest(path),parameters=sum(p.numel() for p in params))


def recover(net,path,receipt):
    assert s.digest(path)==receipt['checkpoint']
    net.core.load_state_dict(torch.load(path,weights_only=True,map_location='cpu')['core'])
    assert frozen(net)==receipt['frozen'] and s.signature(net)==receipt['trained']
    return net


def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    metadata=c.archive(weights)
    out.mkdir(exist_ok=False)
    fit=s.data(root,prefix,'fit')
    metric=c.media.Metric(fit)
    nets={}
    result=dict(archive=c.ARCHIVE,clocks=c.CLOCKS,seeds=s.SEEDS,steps=STEPS,reps=c.REPS,
                holdout_rng_offset=EXTRA,training={},panels={})
    for seed in s.SEEDS:
        rows={}
        for clock in c.CLOCKS:
            m=c.load(source,weights,metadata,seed,clock)
            info=tune(m,fit,metric,seed,clock,out)
            print(seed,clock,info['seconds'],info['trace'][-1][:4],flush=True)
            old=c.load(source,weights,metadata,seed,clock)
            new=c.load(source,weights,metadata,seed,clock)
            nets[seed,clock]=(old,recover(new,out/f'{clock}-{seed}.pt',info))
            rows[clock]=info
        assert len({a['initial'] for a in rows.values()})==1
        result['training'][seed]=rows
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        assert not set(panel[3]).intersection(fit[3])
        results={}
        for seed in s.SEEDS:
            group={}
            for clock in c.CLOCKS:
                old,new=nets[seed,clock]
                a,u=c.evaluate(old,panel,metric,seed+EXTRA)
                b,v=c.evaluate(new,panel,metric,seed+EXTRA)
                group[clock]=dict(before=a,after=b,difference=c.difference(u,v))
            results[seed]=group
            print(key,seed,[(k,round(v['after']['combined']-v['before']['combined'],6))
                  for k,v in group.items()],flush=True)
        result['panels'][key]=results
    path=out/'finetune.json'
    path.write_text(json.dumps(result,allow_nan=False))
    print(s.digest(path))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
