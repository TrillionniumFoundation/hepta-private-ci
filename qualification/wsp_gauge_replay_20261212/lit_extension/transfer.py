"""Additional fixed-program transfer to newly trained MLPs. No network calls."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lit_work'))
from public_repair import (features, margin, images, score, gate, predict, choose, adam,
                           analytical, scalar, torch_order, verify, save_csv)
from collections import defaultdict
import numpy as np
import json,hashlib,time
from concurrent.futures import ProcessPoolExecutor
SEEDS=(4004,5005,6006)
TARGETS={'mnist':(7,3),'fashion':(9,2,6)}
EPOCHS=(1,2,4,8,16,32,64,128)

def protected(h,y,w,b,c):
    """Closed form on one output row, two disjoint groups and varying loss ratios."""
    pos=y==c
    x=h.astype(float)
    deficit=np.maximum(0.,3.-margin(y,h@w.T+b)[pos]).astype(float)
    t=x[pos]
    z=x[~pos]
    rhs=t.T@deficit/len(t)
    A=t.T@t/len(t)
    B=z.T@z/len(z)
    for k in (.25,1.,4.,16.):
        g=A+k*B
        penalty=max(1e-9,.01*np.trace(g)/g.shape[0])
        d=np.linalg.solve(g+penalty*np.eye(g.shape[0]),rhs)
        for amp in (.5,1.):
            out=w.copy()
            out[c]+=amp*d
            yield f'k{k}_a{amp}',out,b

def programs(h,y,w,b,c):
    yield 'protected',protected(h,y,w,b,c)
    yield 'damped',analytical(h,y,w,b,c,True)
    yield 'adam8',adam(h,y,w,b,c,range(1,9))
    yield 'adam128',adam(h,y,w,b,c,EPOCHS)
    yield 'adam1000',adam(h,y,w,b,c,(1,2,5,10,20,50,100,1000))
    yield 'scale',((n,u,l) for n,u,l in scalar(w,b,c,False) if n!='0.5')

def parts(root,ds):
    meta=json.loads((root/'fab'/('harness_private' if ds=='mnist' else 'fashion_panel/private')/'manifest.json').read_text())
    x,y=images(root/ds,'train')
    r,v,t=[np.array(meta[k+'_indices']) for k in ('repair','validation','train')]
    assert np.array_equal(np.sort(np.r_[r,v,t]),np.arange(len(y)))
    by=[t[y[t]==k] for k in range(10)]
    # Reserve 1,000 per class before forming shortages. No reuse of official test.
    hold=np.concatenate([u[-1000:] for u in by])
    base=[u[:-1000] for u in by]
    return x,y,base,hold,r,v

def init(seed):
    rng=np.random.default_rng(seed)
    return [rng.uniform(-1./np.sqrt(f),1./np.sqrt(f),size=shape).astype('f')
            for f,shape in [(784,(32,784)),(784,32),(32,(10,32)),(32,10)]]

def train(seed,x,y,v):
    params=init(seed)
    first=[np.zeros_like(u) for u in params]
    second=[np.zeros_like(u) for u in params]
    rng=np.random.RandomState(100000+seed)
    count=0
    high=-1
    best=None
    for epoch in range(1,8):
        ids=torch_order(rng,len(x))
        for i in range(0,len(y),256):
            k=ids[i:i+256]
            a,b,w,d=params
            u=x[k].astype('f')/np.float32(255)
            h=np.maximum(0,u@a.T+b)
            z=h@w.T+d
            p=np.exp(z-z.max(1,keepdims=True))
            p/=p.sum(1,keepdims=True)
            p[np.arange(len(k)),y[k]]-=1
            p/=len(k)
            dh=(p@w)*(h>0)
            grads=[dh.T@u,dh.sum(0),p.T@h,p.sum(0)]
            count+=1
            for j,g in enumerate(grads):
                first[j]=.9*first[j]+.1*g
                second[j]=.999*second[j]+.001*g*g
                params[j]-=.001*(first[j]/(1-.9**count))/(np.sqrt(second[j]/(1-.999**count))+1e-8)
        val=predict(features(params,v),params[2:]).mean()
        if val>high:
            best=[z.copy() for z in params]
            high=val
            at=epoch
    return best,at

def hsh(ts):
    return hashlib.sha256(b''.join(v.tobytes() for v in ts)).hexdigest()

def worker(arg):
    root,ds,seed,folder=arg
    x,y,base,hold,r,v=parts(root,ds)
    report=[]
    for target in (*TARGETS[ds],-1):
        tr=np.concatenate([a[:round(.01*len(a))] if k==target else a for k,a in enumerate(base)])
        model,epoch=train(seed,x[tr],y[tr],(x[v],y[v]))
        case=f'{ds}_{seed}_{target}'
        w,b=model[2:]
        h,labels=features(model,(x[r],y[r]))
        val=features(model,(x[v],y[v]))
        c=int(np.argmin(score(labels,predict((h,labels),(w,b)))))
        allpairs={'source':w,'a':model[0],'b':model[1],'bias':b}
        for method,menu in programs(h,labels,w,b,c):
            start=time.perf_counter()
            chosen,pair,vg,norm,n=choose(menu,val,(w,b))
            elapsed=1000*(time.perf_counter()-start)
            assert np.array_equal(np.delete(pair[0],c,0),np.delete(w,c,0)) and np.array_equal(pair[1],b)
            assert n==9
            allpairs[method]=pair[0]
            report.append(dict(case=case,dataset=ds,target=target,seed=seed,detected=c,epoch=epoch,train=len(tr),
                         method=method,choice=chosen,validation_gain_pp=100*vg,model_hash=hsh(model),
                         selected_hash=hsh(pair),elapsed_ms=elapsed,norm=norm))
        np.savez(folder/(case+'.npz'),**allpairs)
    return report

def select(root,folder,out):
    args=[(root,ds,s,folder) for ds in TARGETS for s in SEEDS]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=[row for group in pool.map(worker,args) for row in group]
    plan=dict(program=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         dependency=hashlib.sha256((Path(__file__).resolve().parents[1]/'lit_work/public_repair.py').read_bytes()).hexdigest(),
         rows=rows)
    path=out/'selected.json'
    path.write_text(json.dumps(plan,indent=2)+'\n')
    print('Frozen choices SHA256',hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)

def evaluate(root,folder,out):
    plan=json.loads((out/'selected.json').read_text())
    assert plan['program']==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert plan['dependency']==hashlib.sha256((Path(__file__).resolve().parents[1]/'lit_work/public_repair.py').read_bytes()).hexdigest()
    data={}
    for ds in TARGETS:
        x,y,_,hold,*_=parts(root,ds)
        data[ds]=(x[hold],y[hold])
    rows=[]
    diff=defaultdict(dict)
    for row in plan['rows']:
        ds=row['dataset']
        with np.load(folder/(row['case']+'.npz'),allow_pickle=False) as m:
            model=(m['a'],m['b'],m['source'],m['bias'])
            pair=(m[row['method']],m['bias'])
            assert hsh(model)==row['model_hash'] and hsh(pair)==row['selected_hash']
            t=features(model,data[ds])
            a=predict(t,model[2:])
            z=predict(t,pair)
        base=score(t[1],a)
        rec=score(t[1],z)
        rows.append(dict(**row,base_ba=base.mean()*100,new_ba=rec.mean()*100,success=gate(base,rec),
                         delta=(rec-base).mean()*100,worst_loss=max(0,(base-rec).max()*100)))
        if row['target']!=-1:
            diff[ds,row['method']][row['case']]=z.astype(float)-a
    save_csv(out/'transfer.csv',rows)
    methods=sorted({r['method'] for r in rows})
    groups=['all','new','healthy']
    summary=[]
    for g in groups:
        for m in methods:
            subset=[r for r in rows if r['method']==m and
                    (r['target']==-1 if g=='healthy' else
                     r['target'] in (3,6) if g=='new' else r['target']!=-1)]
            summary.append(dict(group=g,method=m,n=len(subset),accepted=sum(bool(r['choice']) for r in subset),
                        success=sum(bool(r['success']) for r in subset),
                        gain_pp=np.mean([r['delta'] for r in subset]),
                        worst_recall_loss_pp=np.mean([r['worst_loss'] for r in subset])))
    save_csv(out/'transfer_summary.csv',summary)
    print(json.dumps(summary,indent=2))
    rng=np.random.default_rng(20261212)
    # Joint paired resampling on fresh held-out images. Seeds are fixed.
    boot=np.zeros((4001,len(methods)))
    for ds in TARGETS:
        delta=np.array([np.sum(list(diff[ds,m].values()),axis=0) for m in methods]).T
        for cls in range(10):
            X=delta[data[ds][1]==cls]
            patterns,counts=np.unique(X,axis=0,return_counts=True)
            draws=np.vstack((counts,rng.multinomial(len(X),counts/len(X),size=4000)))
            boot+=draws@patterns/len(X)*10./15
    intervals=[]
    for i,m in enumerate(methods):
        d=boot[:,methods.index('protected')]-boot[:,i]
        lo,hi=np.percentile(d[1:],[2.5,97.5])
        intervals.append(dict(reference=m,protected_minus_reference_pp=d[0],lo=lo,hi=hi))
    save_csv(out/'transfer_bootstrap.csv',intervals)

if __name__=='__main__':
    root=verify(sys.argv[1])
    folder=Path(sys.argv[2])
    out=Path(sys.argv[3])
    folder.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    if sys.argv[4]=='select':
        select(root,folder,out)
    elif sys.argv[4]=='evaluate':
        evaluate(root,folder,out)
    else:
        raise ValueError('specify select or evaluate')
