"""After pooled calibration, stress the learned rules with subject-wise constraints."""
from pathlib import Path
import argparse
import numpy as np
from adaptive.fit import save
from flow.paired import load
from .model import HERE,ENCODERS,fit,prefix
from .policy import PLANS,GRID,grid,choose,assess
from .study import timing,compare,by_prefix


def lock_robust(pred,y,people):
    cards={}
    rows=[]
    for name,h,force,budget in PLANS:
        key=h,force
        if key not in cards:
            c=grid(pred,y,h,force)
            groups=[grid(pred[people==p],y[people==p],h,force)for p in np.unique(people)]
            cards[key]=c,groups
        (cost,coverage,wrong),groups=cards[key]
        # max of mixtures <= mixture of max. One conservative constraint keeps
        # the two-vertex analytic solution, but may reject feasible mixtures.
        worst=np.max([u-budget*v for _,v,u in groups],axis=0)
        i,j,w,ok=choose(cost,coverage,wrong,budget,force,bound=worst)
        p=dict(plan=name,deadline=h,mandatory=int(force),target=budget,feasible=int(ok),
               threshold_a=GRID[i],threshold_b=GRID[j],mix_b=w)
        metrics,by=assess(pred,y,people,p)
        if ok:
            assert np.max(by[:,2]-budget*by[:,1])<=1e-10
        rows.append(dict(**p,val_error=metrics['error'],val_steps=metrics['steps'],
                         val_coverage=metrics['coverage'],val_max_error=metrics['max_error'],
                         val_people_covered=metrics['people_covered']))
    return rows


def run(root,out,benchmark):
    x,y,a,n,t=load(root,'har',13)
    models={};locked=[];results=[]
    for mode in ENCODERS:
        layers,bank,val,_=fit(x[:t],y[:t],n,mode)
        for kind,heads in bank.items():
            plans=lock_robust(val[kind],y[n:t],a[n:t])
            key=mode+'/'+kind
            locked.extend([dict(model=key,**p)for p in plans])
            models[key]=(mode,layers,heads,plans)
        print('locked',mode,flush=True)
    save(out/'robust_lock.csv',locked)
    paired={};times=[]
    for key,(mode,layers,heads,plans) in models.items():
        pred=prefix(x[t:],mode,layers,heads)
        _,acc=by_prefix(pred,y[t:],a[t:])
        for j in (4,8):
            paired[key,'fixed'+str(j),'accuracy_pp']=100*acc[:,j-1]
        if benchmark:
            times.extend([dict(model=key,**r)for r in timing(x[t:],pred,mode,layers,heads,plans)])
        for p in plans:
            estimate,people=assess(pred,y[t:],a[t:],p)
            if p['plan']=='force075':
                paired[key,'force075','accuracy_pp']=100*(1-people[:,2])
                paired[key,'force075','segments_saved']=8-people[:,0]
            if p['plan']=='reject4_05':
                paired[key,'reject4_05','coverage_pp']=100*people[:,1]
            results.append(dict(model=key,plan=p['plan'],target=p['target'],**estimate))
    save(out/'robust.csv',results)
    save(out/'robust_paired.csv',compare(paired))
    if benchmark:
        save(out/'robust_timing.csv',times)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--time',action='store_true')
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.time)
