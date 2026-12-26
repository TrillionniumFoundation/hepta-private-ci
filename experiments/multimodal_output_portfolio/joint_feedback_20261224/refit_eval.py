"""Frozen held-out transfer and controller cross-fit on the original training participants."""
import json
import numpy as np
from refit_data import Context,records,hidden,regroup,subset,folds,proposals,weights,VIEWS,write,digest,require
from refit_train import METHODS,build
from resource_study import paired
from resource_opt import aggregate
from person_tv import stability


def evaluate(p,q,g,choices):
    w=weights(p)
    results={}
    for k in VIEWS:
        t=build(q,w,g,choices['anchor'],k,'open',0.)
        for rule in METHODS:
            name=k+'_'+rule
            x=choices[name]
            require(t.feasible(x),'frozen domain')
            _,_,_,b,_,u=t.assess(t.anchor)
            _,_,_,y,_,v=t.assess(x)
            results[name]=np.column_stack([b,u,y,v])
    return results


def metrics(p,results):
    w=weights(p)
    out={}
    for k,a in results.items():
        def side(v):
            return np.r_[w@v[:,:4],aggregate(v[:,4],w,1.)[0]]
        ref=side(a[:,:5])
        new=side(a[:,5:])
        delta=new-ref
        h=delta/(1-ref)
        out[k]=dict(reference=ref.tolist(),delta=delta.tolist(),minimum=float(h.min()),
                    positive=bool(h.min()>1.e-8),ce=float(new[4]),pair=paired(p,a[:,9],a[:,4]))
    comparison={}
    for rule in METHODS:
        x=results['phase_'+rule][:,9]
        for other in ('phase_direct','plain','shock4'):
            y=results[other+'_'+rule][:,9]
            comparison[other+'_'+rule]=paired(p,x,y)
    return dict(models=out,comparisons=comparison)


def score(args,src,source,root,receipt,models,frozen,report):
    data=json.loads(frozen.read_bytes())
    seal=json.loads(receipt.read_bytes())
    info=json.loads(source.read_bytes())
    require(data['source']==digest(receipt) and seal['source']==digest(source)
            and info['events']==digest(args[3]) and info['frozen']==digest(args[7]),'binding')
    ctx=Context(*args[:3],src)
    train=records(args[3],args[4],True)
    test=records(args[3],args[4],False)
    h=hidden(args,ctx,test,False)
    z=hidden(args,ctx,train,True)
    ctx.check()
    evaluated=[]
    excluded=[]
    people=[]
    for i,ix in enumerate(folds(train)):
        block=subset(train,ix)
        rules=root/f'{i}.json'
        path=models/f'{i}.npz'
        require(digest(path)==data['rows'][i]['file'] and
                digest(rules)==seal['files'][i][1],'frozen')
        fixed=json.loads(rules.read_bytes())
        g,_=regroup(h,slice(None),fixed)
        q=proposals(test,block,False)
        with np.load(path,allow_pickle=False) as c:
            a=evaluate(test[0],q,g,c)
            row=metrics(test[0],a)
            tv={}
            for k in VIEWS:
                t=build(q,weights(test[0]),g,c['anchor'],k,'open',0.)
                for rule in METHODS:
                    name=k+'_'+rule
                    st=stability(test[0],t,c[name])
                    tv[name]=[st['joint'],st['deleted_success']]
            evaluated.append(dict(**row,tv=tv,
                       mismatches=int(np.count_nonzero(g['phase']!=g['phase_direct']))))
            if i:
                other=subset(train,~ix)
                parts,_=regroup(z,~ix,fixed)
                excluded.append(evaluate(other[0],proposals(other,block,False),parts,c))
                people.append(other[0])
    p=np.concatenate(people)
    require(np.array_equal(np.sort(p),np.sort(train[0])) and len(np.unique(p))==7,'held out people')
    joined={name:np.concatenate([r[name] for r in excluded]) for name in excluded[0]}
    write(report,dict(freeze=digest(frozen),evaluation=evaluated,training_crossfit=metrics(p,joined)))
