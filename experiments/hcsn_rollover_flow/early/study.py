"""Original HAR folds, prefix-specific reads, disjoint policy lock and held-out test."""
import argparse
import itertools
import time
from pathlib import Path
import numpy as np
from adaptive.fit import save
from flow.paired import load
from joint.inference import holm
from .model import HERE,ENCODERS,fit,prefix,stop,margins,T
from .policy import lock,assess,GRID

CONTRASTS=(('hx/ridge','quadratic/ridge'),('hx/rbf','quadratic/rbf'),
           ('hx/ridge','leak/ridge'),('hx/rbf','leak/rbf'),
           ('hx/ridge','poly/ridge'),('hx/rbf','poly/rbf'))
TIMED=('full','force075','force10','reject4_05')


def train(x,y,n,out):
    weights={}
    decisions=[]
    records=[]
    for mode in ENCODERS:
        begin=time.process_time()
        layers,bank,val,rows=fit(x,y,n,mode)
        records.extend(rows)
        for kind,heads in bank.items():
            name=mode+'/'+kind
            rules=lock(val[kind],y[n:])
            for p in rules:
                result,_=assess(val[kind],y[n:],np.zeros(len(y)-n,int),p)
                for key in ('error','steps','coverage'):
                    assert abs(float(p['val_'+key])-result[key])<1e-10
                decisions.append(dict(model=name,**p))
            weights[name]=(mode,layers,heads,rules)
        print('trained',mode,round(time.process_time()-begin,3),flush=True)
    save(out/'heads.csv',records)
    save(out/'policy.csv',decisions)
    return weights


def by_prefix(pred,y,who):
    people=np.unique(who)
    hit=pred.argmax(-1)==y.argmax(1)[:,None]
    loss=np.sum((pred-y[:,None])**2,axis=2)
    acc=np.stack([hit[who==p].mean(0)for p in people])
    rows=[]
    for j in range(T):
        rows.append(dict(step=j+1,samples=16*(j+1),n=len(y),correct=hit[:,j].sum(),
                    accuracy=hit[:,j].mean(),risk=loss[:,j].mean(),
                    person_accuracy=acc[:,j].mean(),person_low=acc[:,j].min(),
                    person_high=acc[:,j].max(),people90=np.sum(acc[:,j]>=.9)))
    return rows,acc


def compare(bank):
    signs=np.array(list(itertools.product((-1,1),repeat=9)))
    draws=np.random.default_rng(22071).integers(0,9,size=(25000,9))
    rows=[]
    for a,b in CONTRASTS:
        for plan,field in [('fixed4','accuracy_pp'),('fixed8','accuracy_pp'),
                           ('force075','accuracy_pp'),('force075','segments_saved'),
                           ('reject4_05','coverage_pp')]:
            d=bank[a,plan,field]-bank[b,plan,field]
            assert len(d)==9 and np.isfinite(d).all()
            low,high=np.quantile(d[draws].mean(1),[.025,.975])
            p=np.mean(abs(signs@d)>=abs(d.sum())-1.e-10)
            rows.append(dict(first=a,reference=b,plan=plan,metric=field,delta=d.mean(),
                      lo=low,hi=high,win=sum(d>1.e-10),tie=sum(abs(d)<=1.e-10),loss=sum(d< -1.e-10),
                      omit_min=((d.sum()-d)/8).min(),omit_max=((d.sum()-d)/8).max(),p=p))
    for row,adjusted in zip(rows,holm(np.array([r['p']for r in rows]))):
        row['p_holm']=adjusted
    return rows


def timing(x,pred,mode,layers,heads,rules):
    rng=np.random.default_rng(879)
    ids=rng.choice(len(x),256,replace=False)
    x=x[ids];pred=pred[ids]
    coins=rng.random(len(x))
    samples=[]
    for name in TIMED:
        if name=='full':
            deadline=T
            thresholds=np.full(len(x),GRID[-1])
        else:
            rule=next(p for p in rules if p['plan']==name)
            deadline=rule['deadline']
            thresholds=np.where(coins<rule['mix_b'],rule['threshold_b'],rule['threshold_a'])
        valid=margins(pred[:,:deadline])>=thresholds[:,None]
        planned=np.where(valid.any(1),valid.argmax(1),deadline-1)
        ref=pred[np.arange(len(x)),planned]
        for batch,n in ((1,32),(64,256)):
            times=[]
            for rep in range(4):
                runs=[]
                start=time.process_time()
                for j in range(0,n,batch):
                    sl=slice(j,j+batch)
                    runs.append(stop(x[sl],mode,layers,heads,thresholds[sl],deadline))
                elapsed=time.process_time()-start
                if rep:
                    times.append(elapsed*1.e3/n)
                if rep==0:
                    arrays=[np.concatenate(z)for z in zip(*runs)]
                    np.testing.assert_allclose(arrays[0],ref[:n],atol=2.e-7,rtol=0.)
                    assert np.array_equal(arrays[1],planned[:n]+1)
                    assert np.array_equal(arrays[2],valid[:n].any(1))
            samples.append(dict(plan=name,batch=batch,windows=n,steps=np.mean(planned[:n]+1),
                       cpu_ms=np.median(times),cpu_min=min(times),cpu_max=max(times)))
    return samples


def test(x,y,who,weights,out,measure):
    policies=[];prefixes=[];by={};times=[]
    for name,(mode,layers,heads,rules) in weights.items():
        pred=prefix(x,mode,layers,heads)
        rows,actors=by_prefix(pred,y,who)
        prefixes.extend([dict(model=name,**row)for row in rows])
        for j in (4,8):
            by[name,'fixed'+str(j),'accuracy_pp']=100*actors[:,j-1]
        for rule in rules:
            estimate,people=assess(pred,y,who,rule)
            policies.append(dict(model=name,plan=rule['plan'],target=rule['target'],**estimate))
            if rule['plan']=='force075':
                by[name,'force075','accuracy_pp']=100*(1-people[:,2])
                by[name,'force075','segments_saved']=T-people[:,0]
            if rule['plan']=='reject4_05':
                by[name,'reject4_05','coverage_pp']=100*people[:,1]
        if measure:
            times.extend([dict(model=name,**row)for row in timing(x,pred,mode,layers,heads,rules)])
        print(name,rows[-1]['correct'],flush=True)
    save(out/'prefix.csv',prefixes)
    save(out/'policies.csv',policies)
    save(out/'paired.csv',compare(by))
    if measure:
        save(out/'timing.csv',times)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--release',action='store_true')
    p.add_argument('--time',action='store_true')
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    x,y,who,n,t=load(args.root,'har',13)
    assert [len(np.unique(v))for v in (who[:n],who[n:t],who[t:])]==[17,4,9]
    weights=train(x[:t],y[:t],n,args.output)
    if args.release:
        test(x[t:],y[t:],who[t:],weights,args.output,args.time)
