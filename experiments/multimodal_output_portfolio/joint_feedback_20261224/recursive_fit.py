"""Fit and freeze priors with the single-observation derivative of a recursive risk."""
from pathlib import Path
import json
import time
import math
import torch
from clarify_fit import Problem,Prior,AutoConfig,Suffix,configure,seal,digest,write,require,prefix
from enumerate_clarify import report
from recursive_clarify import Recursive
from test_recursive_clarify import test
from risk_curve import SCHEDULES,FALLING,bound

ARMS=('likelihood','static','rising','falling','insufficient')


def fit(prob,cfg,state,name,path):
    start=time.perf_counter()
    kind,arm=name.split('-')
    torch.manual_seed(9371)
    block=Suffix(cfg,state).requires_grad_(False)
    frozen=seal(block)
    net=Prior(kind)
    initial=seal(net)
    model=Recursive(prob.world)
    opt=torch.optim.Adam(net.parameters(),lr=.015,foreach=False)
    curve=[]
    if arm!='likelihood':
        eta=FALLING if arm=='insufficient' else SCHEDULES[arm]
        factor=.02+(bound(eta,prob.world.k) if arm!='insufficient' else 0.)
    else:
        factor=1.
    for i in range(12):
        opt.zero_grad(set_to_none=True)
        p=net(prob.b.x,prob.mean,prob.keys)
        if arm=='likelihood':
            obj=-prob.w@p.gather(1,prob.target[:,None]).squeeze(1).log()
        else:
            obj=model.objective(p,prob.target,prob.w,eta,factor)
        curve.append(float(obj.detach()))
        obj.backward()
        require(all(t.grad is not None and torch.isfinite(t.grad).all() for t in net.parameters()),'fit')
        opt.step()
        with torch.no_grad():
            net.temperature.clamp_(math.log(.5),math.log(80.))
            net.u1.clamp_(-1,1)
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
    require(seal(block)==frozen and seal(net)!=initial,'update')
    with path.open('xb') as f:
        torch.save(net.state_dict(),f)
    return dict(encoder=frozen,initial=initial,weights=seal(net),file=digest(path),factor=factor,
                losses=curve,seconds=time.perf_counter()-start)


@torch.no_grad()
def assess(prob,fit,dest):
    result={}
    for tag,v in fit.items():
        path=dest/(tag+'.pt')
        require(digest(path)==v['file'],'weights')
        net=Prior(tag.split('-')[0])
        net.load_state_dict(torch.load(path,map_location='cpu',weights_only=True),strict=True)
        require(seal(net)==v['weights'],'state')
        p=net(prob.b.x,prob.mean,prob.keys)
        scores={k:report(prob.world,p.numpy(),eta,prob.target.numpy(),prob.group)
               for k,eta in SCHEDULES.items()}
        reference=prob.record(p)
        errors=[abs(scores['static'][k]['ce']-reference['scores'][k]['all']['ce'])
                for k in ('stop','preset','feedback')]
        require(max(errors)<1e-10,'unit-risk execution')
        result[tag]=dict(nll=reference['nll'],scores=scores,unit_error=max(errors))
    return result


def run(model,original,features,events,media,dest,frozen,results):
    configure()
    tests=test()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    state=prefix(original)
    a=Problem(features,events,media)
    dest.mkdir(mode=0o700)
    trained={}
    for k in ('plain','phase'):
        for arm in ARMS:
            name=k+'-'+arm
            trained[name]=fit(a,cfg,state,name,dest/(name+'.pt'))
            print(name,round(trained[name]['seconds'],3),flush=True)
    require(len(set(t['initial'] for t in trained.values()))==1,'initials')
    write(frozen,dict(checks=tests,fit=trained))
    info=json.loads(frozen.read_bytes())['fit']
    train=assess(a,info,dest)
    evaluation=assess(Problem(features,events,media,a.mean),info,dest)
    write(results,dict(frozen=digest(frozen),train=train,evaluation=evaluation))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
