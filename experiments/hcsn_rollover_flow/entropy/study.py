"""Run CPU trials, write the validation lock, then score held-out predictions."""
from .head import Data, loss, audit, np, TOL, REF
from flow.paired import load, SEEDS
from flow.kernel import flow
import argparse
import csv
import sys
from pathlib import Path
from time import perf_counter as clock
import scipy

HERE=Path(__file__).resolve().parent
LAMBDAS=(1e-5,1e-4,1e-3,1e-2,1e-1)


def save(path,rows):
    with path.open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)


def features(x,n,task):
    if task=='av':
        x=np.diff(x,axis=1,prepend=x[:,:1])
    x=np.clip((x-x[:n].mean((0,1)))/np.maximum(x[:n].std((0,1)),.01),-4,4)
    u=x.copy()
    u[:,1:]-=.65*x[:,:-1]
    z=flow((.24/.45)*u,'hx',1.5)[0]
    if task=='digits':
        f=z.reshape(len(z),-1)
    elif task=='av':
        f=np.column_stack([z.mean(1),z.std(1),np.diff(z,axis=1).std(1),z.min(1),z.max(1)])
    else:
        a,b=np.triu_indices(z.shape[2])
        def cross(t):
            return (t.swapaxes(1,2)@t)[:,a,b]/t.shape[1]
        f=np.column_stack([z.mean(1),cross(z),cross(np.diff(z,axis=1))])
    f=np.clip((f-f[:n].mean(0))/np.maximum(f[:n].std(0),1.e-5),-5,5)
    return np.column_stack([f,np.ones(len(f))])/np.sqrt(f.shape[1]+1)


def nearest(x,means):
    return np.argmin((means*means).sum(1)-2*x@means.T,axis=1)


def continuous(f,basis):
    # Compact C1 partition. A full plateau shortcut is exact away from the seams.
    means,width=basis
    dist=(means*means).sum(1)-2*f@means.T
    i=dist.argmin(1)
    p=np.eye(len(means))[i]
    near=np.partition(dist,1,axis=1)
    for k in np.flatnonzero(near[:,1]-near[:,0]<width):
        t=np.clip(.5+.5*(dist[k,None,:]-dist[k,:,None])/width,0,1)
        np.fill_diagonal(t,1.)
        a=(t*t*(3-2*t)).prod(1)
        p[k]=a/a.sum()
    return p


def design(x,y,n,task,seed,group):
    f=features(x,n,task)
    if not group:
        return Data(f[:n],y,np.full(n,1/n)),f[n:],None
    codes=np.random.default_rng(seed).choice(n,96,replace=False)
    centers=f[codes].copy()
    for _ in range(3):
        j=nearest(f[:n],centers)
        total=np.zeros_like(centers)
        np.add.at(total,j,f[:n])
        count=np.bincount(j,minlength=len(centers))
        centers=total[count>0]/count[count>0,None]
    j=nearest(f[:n],centers)
    counts=np.zeros((len(centers),y.shape[1]))
    np.add.at(counts,j,y)
    count=counts.sum(1)
    active=count>0
    centers=centers[active]
    count=count[active]
    near=np.partition((centers*centers).sum(1)-2*f[:n]@centers.T,1,axis=1)
    width=.5*(near[:,1]-near[:,0]).min()
    assert width>0 and len(centers)>1
    basis=(centers,width)
    return Data(None,counts[active]/count[:,None],count/n),continuous(f[n:],basis),basis


def score(f,y,w):
    z=f@w
    return float(loss(z,y,np.full(len(y),1/len(y)))[0]), float(np.mean(z.argmax(1)==y.argmax(1)))


def timed(fn,repeats):
    vals=[]
    for _ in range(repeats):
        a=clock()
        obj=fn()
        vals.append(1000*(clock()-a))
    return float(np.median(vals)),obj


def prepare(root,task,seed,group,trials,repeats):
    x,y,_,n,t=load(root,task,seed)
    y=np.eye(y.shape[1])[y.argmax(1)]
    create=lambda:design(x[:t],y[:n],n,task,seed,group)
    create()
    cost,(d,v,centers)=timed(create,repeats)
    def candidate(method,lam):
        if method=='group':
            return d.group(lam)
        if method in ('bp','tight'):
            return d.bp(lam, TOL if method=='bp' else REF)
        return d.write(lam,method=='ray')
    def pipeline(method,lam):
        w,it,record=candidate(method,lam)
        return w,it,record,*score(v,y[n:t],w)
    tag='group' if group else 'hx'
    family=['group','bp','tight'] if group else ['write','ray','bp','tight']
    if centers is not None:
        # Independent full uncompressed feature check. Excluded from timing.
        dense=continuous(features(x[:n],n,task),centers)
        assert np.all((dense==1).sum(1)==1)
        assert np.max(abs(dense.T@y[:n]/n-d.mass[:,None]*d.y))<1e-13
    for method in family:
        pipeline(method,.001)
    rng=np.random.default_rng(seed+990)
    models={}
    for lam in LAMBDAS:
        order=list(family)
        rng.shuffle(order)
        fits={}
        for method in order:
            ms,(w,it,record,ce,acc)=timed(lambda:pipeline(method,lam),repeats)
            err=audit(d,w,lam,record)
            fits[method]=(w,it,record,ce,acc,ms,err)
        upper=fits['tight'][2][0]
        for method in family:
            w,it,(obj,grad,gap),ce,acc,ms,err=fits[method]
            lower=max(0.,obj-upper)
            best=min(gap,obj-upper+fits['tight'][2][2])
            assert lower<=best+1.e-11 and best>=-1.e-11
            assert abs(w.sum(1)).max()<1e-9
            r=dict(task=task,seed=seed,features=tag,width=d.d,method=method,lam=lam,
                   seam=0 if centers is None else centers[1],
                   calls=it,feature_ms=cost,fit_val_ms=ms,objective=obj,own_gap=gap,
                   excess_lo=lower,excess_hi=max(0.,best),audit_abs=err,val_ce=ce,val_acc=acc)
            trials.append(r)
            models[method,lam]=(r,w)
    # Lock each method separately, plus a fully matched shared penalty.
    best={m:min(LAMBDAS,key=lambda l:models[m,l][0]['val_ce']) for m in family}
    common=best[family[0]]
    for (m,l),(r,w) in models.items():
        r['own']=int(l==best[m])
        r['matched']=int(l==common)
    print(task,seed,tag,best,flush=True)
    return task,seed,centers,models


def evaluate(root,payload):
    task,seed,centers,models=payload
    x,y,who,n,t=load(root,task,seed)
    y=np.eye(y.shape[1])[y.argmax(1)]
    f=features(np.concatenate((x[:n],x[t:])),n,task)[n:]
    if centers is not None:
        f=continuous(f,centers)
    for (method,lam),(r,w) in models.items():
        if not (r['matched'] or r['own']):
            continue
        ce,acc=score(f,y[t:],w)
        z=f@w
        hit=(z.argmax(1)==y[t:].argmax(1))
        groups,idx=np.unique(who[t:],return_inverse=True)
        macro=np.mean(np.bincount(idx,weights=hit)/np.bincount(idx))
        budget=sum(item['fit_val_ms'] for (m,l),(item,_) in models.items() if m==method)
        yield dict(**r,full_grid_ms=r['feature_ms']+budget,
                   transition_count=0 if centers is None else int(((f>0).sum(1)>1).sum()),
                   test_n=len(f),
                   test_ce=ce,test_acc=acc,test_macro=float(macro))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--repeats',type=int,default=5)
    p.add_argument('--dev',action='store_true')
    a=p.parse_args()
    assert a.repeats>0
    a.out.mkdir(exist_ok=True,parents=True)
    trials=[]
    locked=[]
    for task in ('digits','av','har'):
        for group in (False,True):
            for seed in (SEEDS if not a.dev and (task=='digits' or group) else SEEDS[:1]):
                locked.append(prepare(a.root,task,seed,group,trials,a.repeats))
    if a.dev:
        for r in trials:
            print(r['task'],r['features'],r['method'],r['lam'],round(r['val_ce'],4),
                  round(r['excess_lo'],6),round(r['own_gap'],6),round(r['feature_ms'],2),round(r['fit_val_ms'],2))
        return
    save(a.out/'validation.csv',trials)
    scores=[row for run in locked for row in evaluate(a.root,run)]
    save(a.out/'test.csv',scores)
    print(sys.version.split()[0],np.__version__,scipy.__version__,a.repeats,
          len(trials),len(scores),max(r['audit_abs'] for r in trials))


if __name__=='__main__':
    main()
