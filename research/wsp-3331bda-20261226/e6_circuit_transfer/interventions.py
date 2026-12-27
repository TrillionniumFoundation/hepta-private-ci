"""Frozen TRAIN activation attribution and deployable in-memory ablations."""
from native import *
from itertools import combinations

PARTS={
    'clock_budget_elapsed':[0,1,2],
    'past_charges':[3],
    'status':[4,5,6],
    'symbol_reliability':[7,8],
    'service_prices':[9,10,*range(14,36,4)],
    'failure':[11],
    'schedule_duration':list(range(12,36,4)),
    'schedule_reliability':list(range(13,36,4)),
    'delay':list(range(15,36,4)),
    'drive':list(range(36,42)),
    'prior':[42],
    'interior_minus':list(range(43,58)),
    'interior_zero':[58],
    'interior_plus':list(range(59,74)),
    'reset_minus':[74],
    'reset_plus':[75],
    'bank':list(range(76,85)),
    'offset':[85]}
assert sorted(sum(PARTS.values(),[]))==list(range(86))


def decompose(f,X,model,reference):
    # Compare the new action and reference at each state using an exact
    # finite secant in Belief. A separate finite secant resolves W1 paths.
    old=f.Y
    diff=head(model)-head(f.parent)
    now=old+f.H@diff.T
    scores=f.scores(now)
    chosen=f.predict(now)
    rows=np.arange(len(X))
    previous=f.scores(old)
    swing=(scores[rows,chosen]-scores[rows,reference])-(previous[rows,chosen]-previous[rows,reference])
    selector=np.array([[0,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-1],[0,0,0,1]],float)
    r=selector[chosen]-selector[reference]
    p0,p1=np.tanh(.5*old[:,3]),np.tanh(.5*now[:,3])
    slope=np.full(len(X),.5)*(1.-p0**2)
    nonzero=now[:,3]!=old[:,3]
    slope[nonzero]=(p1[nonzero]-p0[nonzero])/(now[nonzero,3]-old[nonzero,3])
    r[:,3]*=slope
    scale=r@diff
    channels=scale*f.H
    hidden=front(f.parent)
    x=np.column_stack((X,np.ones(len(X))))
    z=x@hidden.T
    c=np.ones_like(z)
    np.divide(f.H[:,:48],z,out=c,where=abs(z)>1.e-12)
    inputs=x*((scale[:,:48]*c)@hidden)
    inputs[:,85]+=channels[:,48]
    error=max(np.max(abs(a.sum(1)-swing))for a in (channels,inputs))
    assert error<1.e-11
    active=chosen!=reference
    return channels,inputs,active,dict(cases=int(sum(active)),error=float(error),
               continuation_to_commit=int(sum(active&(reference>=1)&(reference<=3)&(chosen>=4))),
               commit_to_continuation=int(sum(active&(reference>=4)&(chosen>=1)&(chosen<=3))))


def describe(f,X):
    split=names(f)
    zero=f.predict(f.Y)
    out={};order={}
    for key,model,ref in [('Q46',f.q,zero),('B17',f.b,zero),('sum',combo(f),f.A)]:
        heads,path,active,stats=decompose(f,X,model,ref)
        for name,where in [('first',split<64),('second',split>=64),('all',split>=0)]:
            take=active&where
            value=path[take]
            pairs={k:[float(value[:,ix].sum()),float(abs(value[:,ix].sum(1)).sum())]
                   for k,ix in PARTS.items()}
            stats[name]=dict(n=int(take.sum()),signed=float(value.sum()),by_group=pairs,
                gross=float(np.sum(abs(heads[take]))))
        out[key]=stats
        if key=='sum':
            changed=np.flatnonzero(np.any(head(model)!=head(f.parent),axis=0))
            removed=head(model)-head(f.parent)
            share=heads[active&(split<64)].sum(0)
            assert active[split<64].any()
            order['signed']=changed[np.argsort(-share[changed],kind='stable')]
            order['magnitude']=changed[np.argsort(-np.linalg.norm(removed[:,changed],axis=0),kind='stable')]
            order['shuffle']=np.random.default_rng(21974231).permutation(changed)
            order['reverse']=order['signed'][::-1]
    return out,order


def support_only(f,arm):
    a=f.predict(f.H@head(arm).T)
    world=names(f)
    original=f.predict(f.Y)
    return dict(first=int(sum((a!=f.A)&(world<64))),second=int(sum((a!=f.A)&(world>=64))),
            retained=int(sum((a==f.A)&(original!=f.A))))


def cut(f,source,keep):
    parent=head(f.parent)
    parent[:,keep]=head(source)[:,keep]
    return merge(f.parent,front(f.parent),parent)


def small(metrics):
    return {k:metrics[k]for k in ('targets','misses','novel','J','mean','worse','changes')}


def lesion(bench,ordering):
    f=bench.f
    o=combo(f)
    rows={}
    for mode,ids in ordering.items():
        for n in (1,2,4,8,16):
            if n>=len(ids):continue
            name=mode+str(n)
            for key,subset in [('keep',ids[:n]),('revert',ids[n:])]:
                model=cut(f,o,subset)
                a=bench.run(model)
                rows[key+'_'+name]=dict(**support_only(f,model),
                     edits=int(np.sum(head(model)!=head(f.parent))),actual=small(a),
                     transfer=a['transfer'])
    return rows


def individual(bench):
    f=bench.f
    metrics={}
    for key,child in [('Q46',f.q),('B17',f.b),('sum',combo(f))]:
        support=np.flatnonzero(np.any(head(child)!=head(f.parent),axis=0))
        rows=[]
        for j in support:
            omit=bench.run(cut(f,child,support[support!=j]))
            alone=bench.run(cut(f,child,[j]))
            rows.append(dict(slot=int(j),revert=small(omit),keep=small(alone),
                             same_after_revert=omit['pmf']==RELEASED[key][1],
                             same_alone=alone['pmf']==RELEASED[key][1]))
        metrics[key]=rows
        print('individual',key,len(rows),sum(t['same_after_revert']for t in rows),
              sum(t['same_alone']for t in rows),flush=True)
    return metrics


def ablate(bench):
    # Actual front-end lesions, not mutations of a physical transition or
    # splicing together illegal public histories. Strongly off manifold.
    f=bench.f
    rows={}
    for name,cols in PARTS.items():
        hidden=front(f.parent)
        hidden[:,cols]=0.
        row={}
        for tag,model in [('base',f.parent),('Q46',f.q),('B17',f.b),('sum',combo(f))]:
            lesion=merge(f.parent,hidden,head(model))
            item=bench.run(lesion)
            row[tag]=dict(**small(item),risk=item['risk'],calls_saved=item['calls_saved'])
        effect=row['sum']['J']-row['base']['J']
        delta=effect-row['Q46']['J']-row['B17']['J']+2*row['base']['J']
        rows[name]=dict(removed=len(cols)*48,results=row,joint_effect=effect,interaction=delta)
        print(name,effect,delta,flush=True)
    return rows


def main():
    f,w=open_train()
    X=matrix(f,w)
    effects,order=describe(f,X)
    save('path.json',effects)
    bench,orig=validate(f,w)
    save('native.json',orig)
    saves=lesion(bench,order)
    save('ranked.json',saves)
    save('front.json',ablate(bench))
    results=individual(bench)
    for k,v in results.items():save('lesion_'+k+'.json',v)
    print('all actor replays',len(bench.known),flush=True)


if __name__=='__main__':main()
