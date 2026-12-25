"""Fit and lock every model before releasing test scores."""
from .route import (fit_dictionary, transform, Reduced, predict, CLOCK, HERE,
                    PENS, MODES, risk, load, np, hashlib, csv)
from flow.paired import SEEDS
from pathlib import Path
import argparse


def save(path,data):
    with path.open('w',newline='') as fp:
        table=csv.DictWriter(fp,list(data[0]),lineterminator='\n')
        table.writeheader()
        table.writerows(data)


def digest(a):
    return hashlib.sha256(a.astype('<f8').tobytes()).hexdigest()


def fit(x,y,n,task,mode,seed):
    start=CLOCK()
    state,f=fit_dictionary(x[:n],task,mode,seed)
    fv=transform(x[n:],task,mode,state)
    u=Reduced(f,y[:n])
    prep=CLOCK()-start
    rows=[]
    for lam in PENS:
        t=CLOCK()
        plain,w,d,ini,obj,gap=u.train(lam)
        sec=CLOCK()-t
        for method,z in [('fixed',plain),('gates',w)]:
            pv=predict(fv,z,u.mean)
            row=dict(task=task,seed=seed,mode=mode,method=method,pen=lam,rank=f.shape[-1],prep_s=prep,
                     joint_s=sec,calls=u.calls,initial_obj=ini,objective=ini if method=='fixed' else obj,
                     gap=gap if method=='gates' else '',val_mse=risk(pv,y[n:]),
                     val_acc=float((pv.argmax(1)==y[n:].argmax(1)).mean()),
                     **{f'd{i}':v if method=='gates' else 1/len(d) for i,v in enumerate(d)})
            rows.append((row,z,u.mean))
    wall=CLOCK()-start
    chosen=[]
    for m in ('fixed','gates'):
        row,w,c=min((triple for triple in rows if triple[0]['method']==m),key=lambda q:q[0]['val_mse'])
        chosen.append((dict(**row,wall_s=wall,weight_sha256=digest(w)),w,c))
    return [row for row,w,c in rows],chosen


def evaluate(row,w,c,x,y,who,n,t):
    start=CLOCK()
    task,mode,seed=row['task'],row['mode'],row['seed']
    state,f=fit_dictionary(x[:n],task,mode,seed)
    start=CLOCK()
    z=transform(x[t:],task,mode,state)
    pred=predict(z,w,c)
    wall=CLOCK()-start
    hit=pred.argmax(1)==y[t:].argmax(1)
    record=dict(task=task,seed=seed,mode=mode,method=row['method'],mse=risk(pred,y[t:]),accuracy=hit.mean(),
                correct=hit.sum(),count=len(hit),inference_s=wall,search_s=row['wall_s'])
    return hit,record


def summary(rows,hits,who,task):
    result=[];pairs=[]
    test={}
    for mode in MODES:
        for method in ['fixed','gates']:
            chosen=[r for r in rows if r['mode']==mode and r['method']==method]
            sensor=np.stack(hits[mode,method])
            if task!='digits':
                test[mode,method]=np.asarray([sensor[:,who==k].mean() for k in np.unique(who)])
            else:
                test[mode,method]=sensor.mean(1)
            label=dict(task=task,mode=mode,method=method)
            result.append(dict(**label,accuracy=sensor.mean(),equal_group=test[mode,method].mean(),
                               mse=np.mean([r['mse'] for r in chosen]),seeds=len(chosen),
                               search_s=np.median([r['search_s'] for r in chosen]),
                               inference_s=np.median([r['inference_s'] for r in chosen])))
    ref=test['hx','gates']
    n=len(ref)
    ix=np.random.default_rng(20186).integers(0,n,(20000,n))
    for (mode,method),v in test.items():
        diff=(ref-v)*100
        low,high=np.quantile(diff[ix].mean(1),[.025,.975]) if task!='digits' else ('','')
        pairs.append(dict(task=task,mode=mode,method=method,gap_pp=diff.mean(),lo=low,hi=high,
                          wins=(diff>1e-8).sum(),ties=(np.abs(diff)<=1e-8).sum(),losses=(diff< -1e-8).sum()))
    return result,pairs


def run(root,task,out):
    grid=[];selected=[]
    for seed in SEEDS:
        x,y,who,n,t=load(root,task,seed)
        for mode in np.random.default_rng(seed+12).permutation(MODES):
            choices,w=fit(x[:t],y[:t],n,task,mode,seed)
            print('dev',seed,mode,round(w[1][0]['val_mse'],4),round(w[1][0]['wall_s'],3),flush=True)
            grid.extend(choices)
            selected.extend(w)
    save(out/(task+'_grid.csv'),grid)
    save(out/(task+'_lock.csv'),[r for r,w,c in selected])
    hits={};rows=[]
    for row,w,c in selected:
        x,y,who,n,t=load(root,task,row['seed'])
        hit,r=evaluate(row,w,c,x,y,who,n,t)
        hits.setdefault((r['mode'],r['method']),[]).append(hit)
        rows.append(r)
    result,pairs=summary(rows,hits,who[t:],task)
    save(out/(task+'_test.csv'),rows)
    save(out/(task+'_summary.csv'),result)
    save(out/(task+'_paired.csv'),pairs)
    for r in result:
        print(r['task'],r['mode'],r['method'],round(r['accuracy'],4),round(r['mse'],4))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=['har','av','digits'])
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for task in args.tasks:
        run(args.root,task,args.out)
