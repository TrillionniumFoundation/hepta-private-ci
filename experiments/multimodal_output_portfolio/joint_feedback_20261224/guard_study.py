"""Precommit all controls. Compare frozen policies using the same unseen roles."""
import time
import json
import numpy as np
from guard_data import NAMES,LATE,write,digest,extract,weights
from guard_opt import Guard,require,FLOORS,LOCKS,TOL
from resource_study import paired
from resource_opt import C,aggregate

KEY='phase_fixed_1_single'
MAIN='phase_fixed_mean'


def prepare(args,src,prepared,source,base,dest,report):
    import torch
    torch.set_num_threads(1)
    p,wt,q,g=extract(*args,src,prepared,source,base,True,dest)
    with (dest/'training.npz').open('xb') as f:
        np.savez(f,person=p,w=wt,q=q,**g)
    write(report,dict(training=digest(dest/'training.npz'),splits=digest(dest/'extra.json'),
          source=digest(source),prior=digest(base)))


def reference(root,old):
    data=json.loads(old.read_bytes())['models'][KEY]
    path=root/(KEY+'.npz')
    require(data['selected']==3 and digest(path)==data['file'],'shared')
    with np.load(path,allow_pickle=False) as z:
        return z['3']


def tasks():
    for k in NAMES:
        for lock in LOCKS:
            for floor in FLOORS:
                yield '_'.join([k,lock,floor]),(k,lock,floor)


def summary(task,person,x):
    v,_,_,q,_,net=task.assess(x)
    _,_,_,base,_,prior=task.assess(task.anchor)
    w=task.w
    first,last=np.moveaxis(task.map@x,2,0)
    used=(first+last)@C
    require(np.all(first+last<=1+TOL) and np.min(x)>=0 and used.max()<=15+TOL and
            np.array_equal(task.anchor[~task.active],x[~task.active]),'admissible')
    charge=(1.+used/16)/256
    exact=q.sum(1)/8+q.min(1)/2-charge
    require(abs(v-aggregate(exact,w,1.)[0])<1.e-12 and np.max(abs(exact-net))<1.e-12,'valuation')
    change=q-base
    parts=np.stack([w[person==i]@change[person==i]/w[person==i].sum() for i in np.unique(person)])
    delta=w@change
    stats=paired(person,net,prior)
    return dict(ce=float(v),delta=stats,quality=(w@q).tolist(),improvement=delta.tolist(),
                minimum=parts.min(0).tolist(),no_drop=bool(np.all(delta>=-TOL)),
                people_safe=int((parts.min(1)>=-TOL).sum()),use=float(1.+w@used),
                max_use=float(1.+used.max()),billed=float(w@charge*256),
                first=(w@first).tolist(),second=(w@last).tolist()),net


def train(dest,prepared,receipt,root,old,report):
    t=time.perf_counter()
    src=json.loads(receipt.read_bytes())
    require(digest(prepared/'training.npz')==src['training'] and
            digest(prepared/'extra.json')==src['splits'],'inputs')
    ref=reference(root,old)
    dest.mkdir(mode=0o700)
    rows={}
    with np.load(prepared/'training.npz',allow_pickle=False) as d:
        p,w,q=d['person'],d['w'],d['q']
        require(np.array_equal(w,weights(p)) and len(w)==29,'training cohort')
        for name,(k,lock,floor) in tasks():
            problem=Guard(q,w,d[k],p,ref,k in LATE,lock,floor)
            if not rows:
                baseline,_=summary(problem,p,problem.anchor)
                expected=json.loads(old.read_bytes())['models'][KEY]['options']['3']
                require(abs(baseline['ce']-expected['ce'])<1.e-12,'anchor CE')
            x,solver=problem.fit()
            r,_=summary(problem,p,x)
            require((floor=='free' or r['no_drop']) and (floor!='person' or r['people_safe']==7)
                    and r['use']<=baseline['use']+TOL,'training constraints')
            path=dest/(name+'.npy')
            with path.open('xb') as f:
                np.save(f,x,allow_pickle=False)
            rows[name]=dict(file=digest(path),solver=solver,train=r)
            print(name,solver['gap'],solver['distance'],flush=True)
        counts={k:np.bincount(d[k],minlength=4).tolist() for k in NAMES}
    write(report,dict(source=digest(receipt),anchor=digest(old),counts=counts,baseline=baseline,
                      models=rows,primary=MAIN,elapsed=time.perf_counter()-t))


def score(args,src,prepared,source,prior,gates,receipt,root,old,models,freeze,report):
    import torch
    torch.set_num_threads(1)
    t=time.perf_counter()
    data=json.loads(freeze.read_bytes())
    meta=json.loads(receipt.read_bytes())
    require(digest(receipt)==data['source'] and digest(old)==data['anchor'] and
            digest(gates/'extra.json')==meta['splits'] and digest(source)==meta['source'] and
            digest(prior)==meta['prior'] and data['primary']==MAIN,'evidence')
    ref=reference(root,old)
    values={}
    require(set(data['models'])==dict(tasks()).keys(),'coverage')
    for name,_ in tasks():
        path=models/(name+'.npy')
        require(digest(path)==data['models'][name]['file'],'rule')
        values[name]=np.load(path,allow_pickle=False)
    p,w,q,groups=extract(*args,src,prepared,source,prior,False,gates)
    require(len(p)==28 and len(np.unique(p))==7,'evaluation cohort')
    results,net={},{}
    for name,(k,lock,floor) in tasks():
        problem=Guard(q,w,groups[k],p,ref,k in LATE,lock,floor,fit=False)
        if not results:
            base,_=summary(problem,p,problem.anchor)
        require(all(data['counts'][k][j]>0 for j in np.unique(groups[k])),'observed support')
        results[name],net[name]=summary(problem,p,values[name])
    counts={k:np.bincount(groups[k],minlength=4).tolist() for k in NAMES}
    contrast={k:paired(p,net[MAIN],v) for k,v in net.items()}
    write(report,dict(freeze=digest(freeze),baseline=base,counts=counts,models=results,
                      primary=MAIN,against=contrast,elapsed=time.perf_counter()-t))
