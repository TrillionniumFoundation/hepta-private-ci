"""Fixed service dispatch, four predictions, and a label-free HMCELL3 state."""
from pathlib import Path
import numpy as np
from feedback_readout import S,Q,artifact
from hint_guard import score
from hint_readout import fit
from massive_panel import digest,require
from pooled_trial import center
from reserve_gate import remap
from reserve_trial import support
from circuit_bid import decision,propose,schedules
from wide_edit import bp_rows,gradient

EXPERTS=("adaptive","bp","blend","exemplar")
MODE="pooled_absolute"
WIDTH=8
COUNT=4
ORDER_SEED=285231
SCALE=6
ORIGIN=artifact(8,4,[S*int(i%9==0 and i<64) for i in range(72)]+[0]*36)


def experts(support_rows,queries):
    (u,y,p),v=center(*support_rows,queries)
    direct=fit(u,y,p)
    net=gradient(u,y,p,[0,16,16])
    a=v@direct.weight.T
    b=net.net.scores(bp_rows(v),net.multiplier*(v@p.T))
    c=score(u,y,p,v)
    cos=v@u.T
    d=np.column_stack([cos[:,y==k].max(axis=1) for k in range(len(p))])
    scores=np.stack([a,b,c,d],axis=1)
    action=scores.argmax(axis=2)
    require(np.array_equal(action[:,0],direct.act(v)) and
            np.array_equal(action[:,1],net.act(v)),"expert decision")
    return action,scores


def encode(a,scores):
    # One gap per expert in units of that expert's within-menu scatter.
    top=np.partition(scores,-2,axis=2)[:,:,-2:]
    gap=top[:,:,1]-top[:,:,0]
    dev=scores.std(axis=2)
    confidence=np.divide(gap,gap+dev,out=np.zeros_like(gap),where=(gap+dev)>0)
    peers=((a[:,None,:]==a[:,:,None]).sum(2)-1)/3
    raw=np.column_stack((confidence,peers))
    require(np.isfinite(raw).all() and raw.min()>=0 and raw.max()<=1,"state")
    return np.floor(raw*Q+.5).astype(np.int64),confidence


def records(q,menus,bid,dev):
    data=q["v" if dev else "z"]
    prior=propose(q,menus,data)
    eligible,bids=schedules(prior)[MODE]
    cuts=bid["config"]["cuts"][MODE]
    mask=np.column_stack([decision(eligible[:,j],bids[:,j],cut)
                          for j,cut in enumerate(cuts)])
    ref=(bid["config"]["validation"] if dev else bid["summary"])[MODE]
    require(mask.sum(1).max()<=1 and digest(mask.tolist())==ref["decisions"],"same dispatch")
    features={}
    for j,m in enumerate(q["menu"]):
        a,s=experts(support(q,m)[:3],data)
        require(all(np.array_equal(a[:,k],prior[j][0][name])
                    for k,name in enumerate(EXPERTS[:2])),"same experts")
        states,confidence=encode(a,s)
        for i in np.flatnonzero(mask[:,j]):
            r=a[i].tolist()
            votes=[r.count(x) for x in r]
            pooled=np.bincount(r,weights=confidence[i],minlength=len(m))
            features[int(i)]=(j,states[i].tolist(),r,r[votes.index(max(votes))],
                              max(r,key=lambda x:pooled[x]))
    order=np.random.default_rng(ORDER_SEED).permutation(len(data)).tolist() if dev else range(len(data))
    features=[(i,*features[i]) for i in order if i in features]
    truth=q["val" if dev else "test"]
    labels=np.column_stack([remap(truth,m) for m in q["menu"]])
    return features,labels,digest(features)


def targets(answers,label):
    # Train on contrastive, known, served cases only.
    correct=[int(x==label) for x in answers]
    n=sum(correct)
    return None if n in (0,4) else [S*SCALE*(4*b-n) for b in correct]
