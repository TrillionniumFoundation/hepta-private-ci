"""Post-fit price sensitivity and video identity controls. No weights are updated."""
from fractions import Fraction
import json
from pathlib import Path
import numpy as np
import torch
from transformers import AutoConfig
from action_metrics import require,weights
from action_fit import inputs,digest,configure,write
from successor_metrics import ordering
from successor_fit import Batch,batch,reload
from successor import targets
from recourse_price import frontier


def video_controls(b,pan,items,src,dest,setting):
    require(setting==['image',80],'selected score')
    q=(b.x[:,1]-b.mean[1]).double().numpy()
    q/=np.linalg.norm(q,axis=1,keepdims=True)
    good=b.m.numpy()[:,1]
    ids=pan.lookup[1]
    target=b.y.numpy()[:,1]
    who=pan.group[src]
    x=q@b.k[1].double().numpy().T
    near=np.where(good,x,-np.inf)
    best=near.argmax(1)
    same=(who[:,None]==pan.group[ids])
    inside=good&same
    count=inside.sum(-1)
    local=np.where(inside,x,-np.inf)
    i=np.arange(len(src))
    require(inside[i,target].all() and np.all(count>=1),'within')
    def probability(score):
        a=np.exp(80*(score-score.max(1,keepdims=True)))
        return a[i,target]/a.sum(1)
    def stats(mask):
        if not mask.any():
            return dict(n=0)
        w=weights(who,mask)
        return dict(n=int(mask.sum()),people=len(set(who[mask])),chance=float(w@(1/count)),
              scene=float(w@same[i,best]),top1=float(w@(best==target)),
              local=float(w@(local.argmax(1)==target)),full_prob=float(w@probability(near)),
              local_prob=float(w@probability(local)))
    times=[Fraction(c['begin']) for clip in items for c in clip]
    past=np.array([max([j for j,t in enumerate(times)
          if pan.group[j]==pan.group[a] and t+1<=times[a]],default=-1) for a in src])
    ok=past>=0
    pair=dict(n=int(ok.sum()))
    if ok.any():
        w=weights(who,ok)
        gap=x[i,target]-x[i,pan.targets[past,1]]
        pair.update(people=len(set(who[ok])),later=float(w@(gap>0)),
                    tie=float(w@(gap==0)),cosine_gap=float(w@gap))
    return dict(all=stats(count>0),nontrivial=stats(count>1),at_least_three=stats(count>2),
                past_or_next=pair)


@torch.no_grad()
def run(model,path,events,out,frozen,evaluation,coupled,report):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    f=json.loads(frozen.read_bytes())
    r=json.loads(evaluation.read_bytes())
    require(r['frozen']==digest(frozen),'sealed')
    fit=json.loads(coupled.read_bytes())
    settings=fit['results']['known']['setting']
    results={}
    train=batch(path,events)
    for name,eligible in [('train',True),('evaluation',False)]:
        items=json.loads(events.read_bytes())[8:] if eligible else json.loads(events.read_bytes())[:8]
        ids=ordering(items)
        xs=inputs(path,events,eligible)
        b=Batch(xs,ids,train.mean)
        extra=video_controls(b,xs[1],items,*ids,settings)
        data={}
        for tag,info in f['fit'].items():
            net,tail,up=reload(tag,cfg,out/(tag+'.pt'),info)
            values=targets(net(*b.feed(tail,up,False)),b.y)
            z=frontier(*(a.numpy() for a in (*values,b.y,b.w)))
            old=(info['train'] if eligible else r['results'][tag])['scores']
            require(max(abs(z['grid'][-1][k]-old[k]['ce']) for k in ('upper','policy'))<1e-12
                  and abs(z['stop']-old['immediate']['ce'])<1e-12,'at posted prices')
            data[tag]=z
        results[name]=dict(video=extra,price=data)
    write(report,dict(frozen=digest(frozen),evaluation=digest(evaluation),coupling=digest(coupled),
            results=results))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
