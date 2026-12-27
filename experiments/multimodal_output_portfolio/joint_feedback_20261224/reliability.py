"""Training-only paired permutation screen plus abstention and predictive losses."""
import itertools
import json
from pathlib import Path

import numpy as np

from retrieval_controls import SOURCES, scores, predict, controls, choose
from test_hits import hits

R=np.arange(8)


def screen(a):
    assert a.shape==(8,4,3,8) and np.isfinite(a).all()
    perms=np.array(list(itertools.permutations(range(8))))
    counts=np.empty((4,3),int)
    for i,j in itertools.product(range(4),range(3)):
        losses=a[:,i,j][R,perms].sum(1)
        counts[i,j]=(losses>=losses[0]-1e-12).sum()
    pick=counts.argmin(-1)
    keep=counts.min(-1)*240<=len(perms)
    return keep,pick,counts


def records(p,keep):
    assert p.shape==(8,4,8) and (p>0).all() and np.max(abs(p.sum(-1)-1))<1e-10
    def predictive(z):
        correct=z[R,:,R]
        return dict(log_loss=-np.log(correct).mean(0),
            brier=((z**2).sum(-1)-2*correct+1).mean(0),
            ce=-np.log(hits(correct).mean()),probability=correct.mean(0))
    hit=p.argmax(-1)==R[:,None]
    q=np.where(keep[None,:,None],p,1/8)
    return dict(original=predictive(p),uniform=predictive(q),
                abstain_ce=-np.log(hits(p[R,:,R]*keep).mean()),
                hits=hit.sum(0),answered_hits=(hit*keep).sum(0),
                answered_count=8*keep.sum(),all_answered_correct=(hit&keep).all(1).sum())


def run(model,cache,fit,report):
    import torch
    from retrieval import (Allocation, Suffix, AutoConfig, group, configure, read_data,
                           seal, require, gallery)
    configure()
    _,inputs,ref=read_data(cache)
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    train,test=ref[8:].double().numpy(),ref[:8].double().numpy()
    a=scores(train,train,train)
    keep,pick,counts=screen(a)
    settings=controls(train,test)
    b=scores(train,test,test)
    chosen=settings['probability_corner']
    corner=np.array([ids.index(e) for ids,e in zip(SOURCES,chosen['ids'],strict=True)])
    outputs={'corner':choose(predict(b,chosen['scale']),corner),
             'signal':predict(b.mean(2),settings['signal']['scale']),
             'screen':choose(predict(b,30.),pick)}
    tags=json.loads((fit/'frozen.json').read_bytes())
    mean=ref[8:].mean(0)
    gallery_keys,truth=gallery(ref[:8],mean,6712)
    with torch.no_grad():
        for name in ('phase','phase_update'):
            actor=Allocation('phase')
            a1,b1=torch.load(fit/(name+'.pt'),weights_only=True,map_location='cpu')
            actor.load_state_dict(a1)
            net=Suffix(cfg,b1)
            require(seal(actor)==tags[name]['control_updated'] and
                    seal(net)==tags[name]['encoder_updated'],"state")
            p,_=actor(group(net,inputs[:32]),mean,gallery_keys)
            outputs[name]=p.gather(2,truth.T[None].expand(8,-1,-1)).numpy()
    table={name:records(p,keep) for name,p in outputs.items()}
    result=dict(keep=keep,source_order=SOURCES,counts=counts,permutations=40320,alpha=.05/12,
                strongest_source=[SOURCES[j][i] for j,i in enumerate(pick)],results=table)
    with report.open('x') as f:
        print(json.dumps(result,sort_keys=True,indent=2,default=lambda v:v.tolist(),allow_nan=False),file=f)


def test():
    a=np.zeros((8,4,3,8))
    a[:,0,2]=np.eye(8)
    a[:,3,1]=np.eye(8)*-1
    k,p,r=screen(a)
    assert r[0,2]==1 and k.tolist()==[True,False,False,False] and p[0]==2
    assert (r[1:]==40320).all()
    b=np.arange(8)[::-1]
    assert np.array_equal(screen(a[b][:,:,:,b])[2],r)
    q=np.full((8,4,8),.125)
    values=records(q,k)
    assert values['uniform']['ce']==values['original']['ce'] and values['answered_count']==8
    assert np.allclose(values['uniform']['brier'],.875)
    print('permutation, multiplicity, proper score, coverage checked')


if __name__=='__main__':
    import sys
    if len(sys.argv)==1:
        test()
    else:
        run(*(Path(v) for v in sys.argv[1:]))
