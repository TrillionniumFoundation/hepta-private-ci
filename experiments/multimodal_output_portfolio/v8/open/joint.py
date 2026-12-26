"""Exact finite scenario-tree search over both ASR purchases and final media revisions."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys
import numpy as np
from study import (HEADS,FILMS,PAIRS,events,feature,predict,ridge,reduce_scores,
                   schedule,word_metrics,ingest)
from revisions import ACTIONS,COST,CAP,table

RULES=('blind','hepta','wrong','pre','no_final','tail','last_entropy','fixed','oracle')


def interleave(n):
    assert n%4==0 and n>=4
    return np.arange(n).reshape(4,-1).T.ravel()


def hidden(root,film,n):
    """The existing frozen Hepta context and post-advance shared state. No media emitted."""
    from corpus import sha,PINS
    p=root/'OPEN_FILM_NATIVE_V1'
    assert sha(p/'RESULT.json')=='12f1a9da9b766659e6beb69717a4396267bc755579a3204351249876638832b9'
    assert sha(p/'BANK.json')==json.loads((p/'RESULT.json').read_text())['bank']
    bank=json.loads((p/'BANK.json').read_text())
    states={(r['case'],r['rep']):r['hidden'] for r in bank if r['film']==film}
    folder=root/'OPEN_FILM_PACKETS_V1'/film
    assert sha(folder/'PACKETS.json')==PINS[film]
    rows=[]
    for o in json.loads((folder/'PACKETS.json').read_text())['cases']:
        cut=o['cutoff']
        assert max(o['public_frame_times']+[o['last_image_time']])<cut<o['cue']-.2
        assert not o['prior'] if o['prior_end'] is None else o['prior_end']<=cut
        assert o['audio_indices'][1]/8000<=cut
        if not rows or o['cue']-rows[-1]['cue']>=4:
            assert sha(folder/o['packet'])==o['sha256']
            rows.append(o)
    assert len(rows)//4*4==n
    rows=rows[:n]
    gap=min(rows[i+n//4]['prior_end']-rows[i]['cue'] for i in range(3*n//4))
    assert gap>3.5
    assert min(rows[i+2]['prior_end']-rows[i]['cue'] for i in range(n-2))>3.5
    contexts=np.array([[states[o['packet'],k] for k in range(4)] for o in rows])
    assert contexts.shape==(n,4,64) and np.isfinite(contexts).all()
    return contexts.mean(1),round(gap,4)


def assemble(root,folder,film):
    d=ingest(folder,film)
    n=len(d['feat'])
    d['context'],gap=hidden(root,film,n)
    return {k:v[interleave(n)] for k,v in d.items()},gap


def persistence():
    return np.zeros(68),np.ones((3,68))


def covariates(d,ids,t,context):
    block=[feature(d['feat'][ids,k],d['media'][ids,k]) for k in range(t+1)]
    if t:
        change=np.abs(d['media'][ids,t]-d['media'][ids,0])
        block.append(np.stack([change[:,h].mean(1) for h in HEADS],axis=1))
    if context:
        block.append(d['context'][ids])
    return np.column_stack(block)


def payoff(d):
    initial=events(d['media'][:,0],d['target'],word_metrics(d)[:,0])
    upgrades=np.stack([table(d,persistence(),t) for t in (1,2)],axis=1)
    return initial[:,None,None,0]-upgrades[:,:,:,0]


def compress(err):
    """Six empirical vector innovations, preserving the mean and within-request dependence."""
    order=np.argsort(err.mean(axis=tuple(range(1,err.ndim))),kind='stable')
    groups=np.array_split(order,6)
    e=np.stack([err[group].mean(0) for group in groups])
    p=np.array(list(map(len,groups)))/len(err)
    return e-np.tensordot(p,e,axes=(0,0)),p


@dataclass
class Model:
    context:bool
    first:tuple
    second:tuple
    third:tuple
    shocks2:tuple
    shocks3:tuple


def fit(train,context):
    gain=payoff(train)
    ids=np.arange(len(gain))
    x,y,z=[covariates(train,ids,t,context) for t in range(3)]
    # Realized gains inform final action values. Back up their predictions to earlier clocks.
    final=ridge(z,gain[:,1])
    a3=predict(final,z)
    middle=ridge(y,np.column_stack((gain[:,0],a3)))
    a2=predict(middle,y)
    early=ridge(x,a2)
    e2=(a2-predict(early,x)).reshape(-1,2,8)
    e3=a3-a2[:,8:]
    return Model(context,early,middle,final,compress(e2),compress(e3))


def value(short,long,shocks):
    """Optimise a pair of output masks after the selected final innovation is revealed."""
    e,p=shocks
    gains=short[...,None,ACTIONS[:,0]]+long[...,None,ACTIONS[:,1]]+e[:,ACTIONS[:,1]]
    return gains.max(-1)@p


def middle_value(a,b,shocks):
    x=value(b[...,0,:],a[...,1,:],shocks)
    y=value(a[...,0,:],b[...,1,:],shocks)
    return np.stack((x,y),axis=-1)


def initial_value(a,b,model):
    e,p=model.shocks2
    v=middle_value(a+e[:,None],b+e[None,:],model.shocks3)
    return p@v.max(-1)@p


def best_mask(short,long):
    return ACTIONS[np.argmax(short[ACTIONS[:,0]]+long[ACTIONS[:,1]])]


def static_plan(train):
    gains=payoff(train).reshape(-1,4,2,8).mean(0)
    plans=[]
    for i,j in PAIRS:
        for x,y in ((i,j),(j,i)):
            a,b=best_mask(gains[x,0],gains[y,1])
            plans.append((gains[x,0,a]+gains[y,1,b],x,y,a,b))
    return max(plans,key=lambda t:t[0])


def route(d,model,rule,read=None,static=None):
    n=len(d['feat'])
    assert n%4==0
    level=np.zeros(n,dtype=int)
    masks=np.zeros((n//4,2),dtype=int)
    if rule=='wrong':
        # Only the first-clock context changes, within the simultaneous four-request group.
        ix=np.arange(n).reshape(-1,4)
        d={**d,'context':d['context'][np.roll(ix,1,axis=1).ravel()]}
    if rule in ('tail','last_entropy'):
        level=schedule(d,(None,)*4,rule+'_post',read)
        masks[:]=[4,7]
    elif rule in ('fixed','oracle'):
        assert read is None
        for start in range(0,n,4):
            if rule=='fixed':
                _,i,j,a,b=static
            else:
                _,i,j,a,b=static_plan({k:v[start:start+4] for k,v in d.items()})
            level[start+i],level[start+j]=1,2
            masks[start//4]=[a,b]
    else:
        for start in range(0,n,4):
            ids=np.arange(start,start+4)
            early=predict(model.first,covariates(d,ids,0,model.context)).reshape(4,2,8)
            pair=max(PAIRS,key=lambda ij:initial_value(early[ij[0]],early[ij[1]],model))
            chosen=ids[list(pair)]
            if read is not None:
                read(chosen,1)
            mid=predict(model.second,covariates(d,chosen,1,model.context)).reshape(2,2,8)
            v=early[list(pair)] if rule=='pre' else mid
            last=np.argmax(middle_value(*v,model.shocks3))
            level[chosen]=1
            level[chosen[last]]=2
            if read is not None:
                read(chosen[[last]],2)
            if rule=='no_final':
                end=mid[last,1]
            else:
                end=predict(model.third,covariates(d,chosen[[last]],2,model.context))[0]
            masks[start//4]=best_mask(mid[1-last,0],end)
    assert (np.sort(level.reshape(-1,4),axis=1)==[0,0,1,2]).all()
    assert (COST[masks].sum(1)<=CAP).all()
    return level,masks


def emit(d,level,masks):
    out=d['media'][:,0].copy()
    for t in (1,2):
        ids=np.flatnonzero(level==t)
        for j,h in enumerate(HEADS):
            selected=ids[(masks[:,t-1]&(1<<j))>0]
            out[selected,h]=d['media'][selected,t,h]
    text=d['text'][np.arange(len(level)),level]
    return out,text


def evaluate(d,out,text):
    word=word_metrics(dict(text=text[:,None],ref=d['ref']))[:,0]
    return events(out,d['target'],word)


def assess(train,test):
    models={c:fit(train,c) for c in (False,True)}
    static=static_plan(train)
    ans={}
    logs={}
    for rule in RULES:
        level,masks=route(test,models[rule!='blind'],rule,static=static)
        values=evaluate(test,*emit(test,level,masks))
        costs=COST[masks].sum(1)
        ans[rule]=dict(metrics=reduce_scores(values),max_cost=int(costs.max()),sum_cost=int(costs.sum()),
                       counts=np.bincount(masks.ravel(),minlength=8).tolist())
        logs[rule]=(level,masks,values[:,0].reshape(-1,4).mean(1))
    for name,(level,masks,risk) in logs.items():
        l,m,z=logs['hepta']
        ans[name]['paired']=dict(hepta_win=int(np.sum(z<risk)),hepta_loss=int(np.sum(z>risk)),
            tie=int(np.sum(z==risk)),changed_requests=int(np.sum(l!=level)),
            changed_masks=int(np.sum(m!=masks)))
    return ans


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    root,folder=map(Path,sys.argv[1:])
    data={k:assemble(root,folder,k) for k in FILMS}
    result={a:dict(min_context_gap=data[a][1],scores=assess(data[b][0],data[a][0]))
            for a,b in (FILMS,FILMS[::-1])}
    print(json.dumps(result,separators=(',',':')))
