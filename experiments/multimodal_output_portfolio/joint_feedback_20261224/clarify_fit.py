"""Coherent event retrieval with external yes/no answers and constrained spending."""
import json
import math
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoConfig

from action_fit import ARMS,configure,inputs,write,digest,prefix
from action_metrics import require
from clarify_control import World,attributes
from clarify_score import Score,test
from retrieval import group,seal,Suffix
from successor import Portfolio
from successor_metrics import ordering
from successor_fit import Batch


class Prior(nn.Module):
    evolve=Portfolio.evolve

    def __init__(self,kind):
        super().__init__()
        self.kind=kind
        self.stem=nn.Linear(3072,16,bias=False)
        self.b0=nn.Parameter(torch.full((4,),.8675,dtype=torch.double))
        self.u1=nn.Parameter(.025*torch.eye(4,dtype=torch.double))
        self.b1=nn.Parameter(torch.full((4,),.8675,dtype=torch.double))
        self.selector=nn.Linear(16,4)
        self.temperature=nn.Parameter(torch.tensor(math.log(10.)))

    def forward(self,x,mean,keys):
        q=F.normalize(x-mean,dim=-1)
        h=self.evolve(self.stem(q.flatten(1)).tanh())
        sim=torch.einsum('nmd,nkmd->nmk',q,keys)
        return (self.selector(h).softmax(1)[:,None,:]@sim).squeeze(1).double().mul(
             self.temperature.exp()).softmax(1)


class Problem:
    def __init__(self,features,events,media,mean=None):
        train=mean is None
        xs=inputs(features,events,train)
        _,pan,ref=xs
        if train:
            mean=ref.mean(0)
        choose=range(8,16) if train else range(8)
        all_rows=json.loads(events.read_bytes())
        items=[all_rows[i] for i in choose]
        src,dest=ordering(items)
        self.b=b=Batch(xs,(src,dest),mean)
        self.mean=mean
        self.group=pan.group[src]
        self.subset=np.array([int(np.sum(pan.group==i))>2 for i in self.group])
        self.w=b.w
        ids=np.stack([pan.lookup[1,m[1]] for m in b.m.numpy()])
        row,idx=np.nonzero(ids==dest[:,None])
        require(np.array_equal(row,np.arange(b.n)) and not (ids==src[:,None]).any(),'candidate set')
        self.target=torch.tensor(idx)
        self.keys=F.normalize(ref[ids]-mean,dim=-1)
        require(int(self.subset.sum())==(27 if train else 25) and
            len(set(self.group[self.subset]))==(5 if train else 4),'eligibility')
        seal_=json.loads((media/'seal.json').read_bytes())
        descriptors=[]
        for i in choose:
            path=media/f'{i:02d}.npz'
            require(digest(path)==seal_[i],'sensor')
            with np.load(path,allow_pickle=False) as a:
                descriptors.append(attributes(a['visual'],a['audio'],[v['text'] for v in all_rows[i]]))
        table=np.concatenate(descriptors)
        self.world=World((table[ids]>table[src,None]).astype(int),pan.targets[ids,0])
        self.score=Score(self.world)
        self.n=b.n

    def record(self,p):
        return self.world.report(p.detach().numpy(),self.target.numpy(),self.group,self.subset)

    def controls(self,choice=None):
        sim=torch.einsum('nmd,nkmd->nmk',F.normalize(self.b.x-self.mean,dim=-1),self.keys).double()
        cases=dict(image=sim[:,1],mixture=sim.mean(1))
        stats={'uniform':self.record(torch.ones_like(cases['image'])/self.keys.size(1))}
        scales={}
        for k,val in cases.items():
            def pred(t):
                return (val*t).softmax(-1)
            def logloss(t):
                return float(-self.w@pred(t)[np.arange(self.n),self.target].log())
            scales[k]=min((.5,2,5,10,20,40,80),key=logloss) if choice is None else choice[k]
            stats[k+'_fixed']=self.record(pred(80 if k=='image' else 10))
            stats[k+'_nll']=self.record(pred(scales[k]))
        return dict(scale=scales,results=stats)


def estimate(problem,net,tail,update,batch):
    q=group(tail,problem.b.rows,block=batch) if update else problem.b.x
    return net(q,problem.mean,problem.keys)


def train(problem,state,cfg,tag,path,steps=12):
    arm,loss=tag.split('-')
    update=arm.endswith('_update')
    torch.manual_seed(9371)
    tail=Suffix(cfg,state).requires_grad_(update)
    net=Prior(arm.split('_')[0])
    before=seal(net)
    frozen=seal(tail)
    opt=torch.optim.Adam([dict(params=net.parameters(),lr=.015)]+
           ([dict(params=tail.parameters(),lr=.00005)] if update else []),foreach=False)
    curve=[]
    start=time.perf_counter()
    for j in range(steps):
        opt.zero_grad(set_to_none=True)
        p=estimate(problem,net,tail,update,True)
        z=problem.score.objective(p,problem.target,problem.w,loss)
        curve.append(float(z.detach()))
        z.backward()
        for t in [*net.parameters(),*tail.parameters()]:
            require((t.grad is not None)==t.requires_grad,'derivative')
            if t.requires_grad:
                require(bool(torch.isfinite(t.grad).all()),'finite gradient')
        opt.step()
        with torch.no_grad():
            net.temperature.clamp_(math.log(.5),math.log(80.))
            net.u1.clamp_(-1,1)
            net.b0.clamp_(-4,4)
            net.b1.clamp_(-4,4)
    delta=sum(int((x!=state[k]).sum()) for k,x in tail.named_parameters())
    require(update==(delta>0) and before!=seal(net),'updates')
    with path.open('xb') as f:
        torch.save((net.state_dict(),tail.state_dict()),f)
    return dict(steps=steps,curve=curve,encoder=frozen,initial=before,
        model=seal(net),suffix=seal(tail),changed=delta,checkpoint=digest(path),
        seconds=time.perf_counter()-start)


@torch.no_grad()
def assess(prob,cfg,dest,fit):
    result={}
    for tag,t in fit.items():
        path=dest/(tag+'.pt')
        require(digest(path)==t['checkpoint'],'reload')
        n,s=torch.load(path,weights_only=True,map_location='cpu')
        net=Prior(tag.split('-')[0].split('_')[0])
        net.load_state_dict(n,strict=True)
        tail=Suffix(cfg,s)
        require(seal(tail)==t['suffix'] and seal(net)==t['model'],'identity')
        p=estimate(prob,net,tail,'_update-' in tag,False)
        result[tag]=prob.record(p)
    return result


def run(model,original,features,events,media,dest,frozen,report):
    configure()
    checks=test()
    state=prefix(original)
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    prob=Problem(features,events,media)
    dest.mkdir(mode=0o700)
    control=prob.controls()
    fit={}
    for k in ARMS:
        for s in ('likelihood','utility','proper'):
            name=k+'-'+s
            r=train(prob,state,cfg,name,dest/(name+'.pt'))
            fit[name]=r
            print(name,round(r['seconds'],2),flush=True)
    require(len({v['initial'] for v in fit.values()})==1,'paired')
    write(frozen,dict(fit=fit,scale=control['scale'],checks=checks))
    locked=json.loads(frozen.read_bytes())
    train_result=dict(controls=control,results=assess(prob,cfg,dest,locked['fit']))
    other=Problem(features,events,media,prob.mean)
    eval_result=dict(controls=other.controls(locked['scale']),results=assess(other,cfg,dest,locked['fit']))
    write(report,dict(frozen=digest(frozen),train=train_result,evaluation=eval_result))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
