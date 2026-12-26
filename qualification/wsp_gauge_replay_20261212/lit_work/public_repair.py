"""Reimplementation of Schmeisser et al. 2612.14947v1, §§6.2–6.3 and App. B.
Uses original 9 US1, 6 BASE, 6 BIAS and 3 SWAP checkpoints. NumPy only
for forward passes, analytical edits and gradient-based Adam baseline.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
import csv
import gzip
import hashlib
import json
import struct
import sys
import time
import zipfile
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linear_sum_assignment, minimize
from public_inputs import verify

ALPHAS = (.25,.50,.75,1.)
EPOCHS = (1,2,5,10,20,50,100,300,1000)
RANDOM_STEPS = (-1.,-.5,-.25,-.1,.1,.25,.5,1.,2.)
SEEDS = (1001,2002,3003)
NBOOT = 4000

def read_mlp(file):
    # Each SHA-pinned torch zip has four known, contiguous FP32 storages.
    # Access only named raw bytes. Never execute a pickle to read the model.
    with zipfile.ZipFile(file) as zz:
        if zz.read('model/byteorder') != b'little':
            raise ValueError('unexpected byte order')
        vals = tuple(np.frombuffer(zz.read(f'model/data/{k}'),'<f4').reshape(s)
                     for k,s in enumerate(((32,784),32,(10,32),10)))
        if not all(np.isfinite(t).all() for t in vals):
            raise ValueError('nonfinite checkpoint')
        return vals

def images(path,prefix):
    with gzip.open(path / f'{prefix}-images-idx3-ubyte.gz') as f:
        magic,n,h,w=struct.unpack('>4I',f.read(16))
        assert (magic,h,w)==(2051,28,28)
        x=np.frombuffer(f.read(),np.uint8).reshape(n,h*w)
    with gzip.open(path / f'{prefix}-labels-idx1-ubyte.gz') as f:
        assert struct.unpack('>2I',f.read(8))==(2049,n)
        y=np.frombuffer(f.read(),np.uint8).astype(np.int64)
    return x,y

def split(root,ds):
    path='harness_private' if ds=='mnist' else 'fashion_panel/private'
    meta=json.loads((root/'fab'/path/'manifest.json').read_text())
    x,y=images(root/ds,'train')
    r,v,t=[np.array(meta[k+'_indices']) for k in ('repair','validation','train')]
    assert np.array_equal(np.sort(np.r_[r,v,t]),np.arange(len(y)))
    assert (np.bincount(y[r])==20).all()
    return (x[r],y[r]),(x[v],y[v])

def features(model,data):
    a,b,_,_=model
    x,y=data
    return np.maximum(0,x.astype('f')/np.float32(255)@a.T+b),y

def score(y,correct):
    return np.bincount(y,weights=correct,minlength=10)/np.bincount(y,minlength=10)

def predict(data,pair):
    h,y=data
    w,b=pair
    return (h@w.T+b).argmax(1)==y

def gate(base,candidate):
    return (round(float((candidate-base).mean()),14)>0 and
            round(float((base-candidate).max()),14)<=.02)

def key(best,old,norm):
    return (round(float(best.mean()),14),-norm) if gate(old,best) else None

def choose(menu,val,start):
    base=score(val[1],predict(val,start))
    record=('',start,0.,0.)
    rank=None
    count=1
    for name,w,b in menu:
        count+=1
        assert np.isfinite(w).all() and np.isfinite(b).all()
        rec=score(val[1],predict(val,(w,b)))
        norm=float(np.linalg.norm(np.r_[(w-start[0]).ravel(),b-start[1]]))
        current=key(rec,base,norm)
        if current is not None and (rank is None or current>rank):
            record=(name,(w,b),float((rec-base).mean()),norm)
            rank=current
    return record+(count,)

def margin(y,z):
    other=z.copy()
    other[np.arange(len(y)),y]=-np.inf
    return z[np.arange(len(y)),y]-other.max(1)

def directions(h,y,z):
    r=np.zeros_like(z)
    r[np.arange(len(y)),y]=np.maximum(3-margin(y,z),0)
    g=h.T@h
    reg=np.trace(g)/h.shape[1]
    return {'ridge':np.linalg.solve(g+reg*np.eye(len(g),dtype='f'),h.T@r).T,
            'pinv':(np.linalg.pinv(h,rcond=1.e-5)@r).T}

def restrict(a,c):
    if c is None:
        return a
    out=np.zeros_like(a)
    out[c]=a[c]
    return out

def analytical(h,y,w,b,c,damp):
    for name,dw in directions(h,y,h@w.T+b).items():
        for scale in ALPHAS if damp else (1.,):
            yield f'{name}_{scale:.2f}', w+scale*restrict(dw,c),b

def torch_order(rng,n):
    # Small-n CPU randperm uses forward Fisher–Yates with MT19937 draws.
    order=np.arange(n)
    draws=rng.randint(0,2**32,size=n-1,dtype=np.uint32).astype(np.int64)
    offsets=draws%np.arange(n,1,-1)
    for i,z in enumerate(offsets):
        j=i+z
        order[i],order[j]=order[j],order[i]
    return order

def adam(h,y,w,b,c,epochs=EPOCHS):
    rng=np.random.RandomState(20261118)
    a=w.copy()
    m,s=np.zeros_like(w),np.zeros_like(w)
    steps=0
    for epoch in range(1,max(epochs)+1):
        for ids in np.split(torch_order(rng,len(h)),4):
            x=h[ids]
            z=x@a.T+b
            p=np.exp(z-z.max(axis=1,keepdims=True))
            p/=p.sum(axis=1,keepdims=True)
            p[np.arange(len(x)),y[ids]]-=1
            g=restrict((p/len(ids)).T@x,c)
            steps+=1
            m=.9*m+.1*g
            s=.999*s+.001*g*g
            a-=.001*(m/(1-.9**steps))/(np.sqrt(s/(1-.999**steps))+1.e-8)
        if epoch in epochs:
            yield f'adam_{epoch}',a.copy(),b

def constrained(h,y,w,b,c,scales=ALPHAS):
    z=h@w.T+b
    m=margin(y,z)
    x=h.astype(float)
    target=y==c
    keep=(~target)&(z.argmax(1)==y)
    gap=(z[keep,y[keep]]-z[keep,c]).astype(float)
    cap=gap-np.clip(gap,0,1e-4)
    nt,d=int(target.sum()),x.shape[1]
    lam=max(.01*np.mean(x*x),1e-8)
    lhs=np.block([[x[target],np.eye(nt)],[-x[keep],np.zeros((keep.sum(),nt))]])
    need=np.r_[3.-m[target].astype(float),-cap]
    lower=np.r_[np.full(d,-np.inf),np.zeros(nt)]
    diag=np.r_[np.full(d,lam),np.full(nt,1./nt)]
    start=np.r_[np.zeros(d),np.maximum(0,need[:nt])]
    sol=minimize(lambda u:(.5*float((u*diag)@u),diag*u),start,jac=True,
                 bounds=Bounds(lower,np.inf),constraints=LinearConstraint(lhs,need,np.inf),
                 method='SLSQP',options={'ftol':1e-10,'maxiter':750})
    if not sol.success or (need-lhs@sol.x).max()>1e-8:
        raise ValueError(sol.message)
    for a in scales:
        v=w.copy()
        v[c]+=a*sol.x[:d]
        result=(h@v.T+b).argmax(1)
        assert np.all(result[keep]==y[keep])
        assert np.max(x[keep]@(v[c].astype(float)-w[c])-cap)<=1e-5
        yield f'qp_{a:.2f}',v,b

def scalar(w,b,c,bias):
    for t in ((.25,.5,.75,1.,1.5,2.,3.,4.,6.) if bias else (.5,.75,1.1,1.25,1.5,2.,2.5,3.,4.)):
        v,l=w.copy(),b.copy()
        if bias:
            l[c]+=t
        else:
            v[c]*=t
        yield str(t),v,l

def random_menu(h,w,b,case,c,rep):
    seed=int(hashlib.sha256(f'public-v1/{case}/{rep}/{c}'.encode()).hexdigest()[:14],16)
    rng=np.random.default_rng(seed)
    if c is None:
        c=int(rng.integers(10))
    v=rng.normal(size=w.shape[1])
    q=np.sqrt(np.mean((h@v)**2))
    for t in RANDOM_STEPS:
        a=w.copy()
        a[c]+=v*(t/q)
        yield str(t),a,b

def menus(h,y,w,b,c,case):
    yield 'base',0,()
    for local in (None,c):
        k='all' if local is None else 'row'
        for damp in (False,True):
            yield ('damped_' if damp else 'full_')+k,0,analytical(h,y,w,b,local,damp)
        yield 'adam_'+k,0,adam(h,y,w,b,local)
    yield 'qp_full_row',0,constrained(h,y,w,b,c,(1.,))
    yield 'qp_row',0,constrained(h,y,w,b,c)
    yield 'bias_only',0,scalar(w,b,c,True)
    yield 'rescale',0,scalar(w,b,c,False)
    for rep in range(1,31):
        yield 'random_row',rep,random_menu(h,w,b,case,c,rep)
        yield 'random_any',rep,random_menu(h,w,b,case,None,rep)

def diagnose_fault(repair,w,b,kind):
    if kind=='SWAP':
        h,y=repair
        pred=(h@w.T+b).argmax(1)
        cm=np.bincount(10*y+pred,minlength=100).reshape(10,10)
        _,perm=linear_sum_assignment(cm,maximize=True)
        return w[perm],b[perm]
    med=np.sort(b)[4]
    deviation=np.abs(b-med)
    j=np.argmax(deviation)
    new=b.copy()
    if deviation[j]>max(1.,6*1.4826*np.sort(deviation)[4]):
        new[j]=np.median(np.delete(b,j))
    return w,new

def source(root,ds,s,variant):
    prefix='confirmatory' if ds=='mnist' else 'fashion_panel'
    return read_mlp(root/'fab'/prefix/'checkpoints'/str(s)/variant/'model.pt')

def select(root):
    choices={}
    faults={}
    for ds,tasks in [('mnist',[7]),('fashion',[2,9])]:
        train,val=split(root,ds)
        for seed in SEEDS:
            for k in tasks:
                case=(ds,k,seed)
                tag='US1' if ds=='mnist' else f'US1_{k}'
                model=source(root,ds,seed,tag)
                w,b=model[2:]
                h,y=features(model,train)
                v=features(model,val)
                c=int(np.argmin(score(y,predict((h,y),(w,b)))))
                records=[]
                for method,rep,menu in menus(h,y,w,b,c,case):
                    t=time.perf_counter()
                    name,pair,vg,norm,count=choose(menu,v,(w,b))
                    elapsed=(time.perf_counter()-t)*1000
                    if method!='bias_only':
                        assert pair[1].tobytes()==b.tobytes()
                    if method.endswith('_row') or method=='rescale':
                        assert np.array_equal(np.delete(pair[0],c,0),np.delete(w,c,0))
                    records.append((method,rep,name,pair,vg,norm,count,elapsed))
                choices[case]=(model,c,records)
            for tag in (('BASE','BIAS') if ds=='mnist' else ('BASE','BIAS_9','SWAP_7_9')):
                model=source(root,ds,seed,tag)
                repair=features(model,train)
                v=features(model,val)
                for kind in (('BIAS','SWAP') if tag=='BASE' else (tag.split('_')[0],)):
                    fixed=diagnose_fault(repair,*model[2:],kind)
                    chosen=choose([('candidate',*fixed)],v,model[2:])
                    faults[ds,seed,tag,kind]=(model,fixed,chosen)
    return choices,faults

def save_csv(path,rows):
    with path.open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

def summarize(root,choices,faults,out):
    rows=[]
    checks=[]
    cases=[]
    bootstrap=[]
    rng=np.random.default_rng(20261207)
    for ds,lit in [('mnist','MNIST'),('fashion','Fashion-MNIST')]:
        test=images(root/ds,'t10k')
        y=test[1]
        arc=np.load(root/'fab'/'submission_analysis'/f'paired_predictions_{lit}.npz',allow_pickle=False)
        assert np.array_equal(y,arc['labels'])
        stored={'base':'SOURCE','adam_row':'ADAM_SINGLE_ROW__budget',
                'damped_row':'ANALYTICAL_LOCALIZED_DAMPED','qp_row':'CONSTRAINED_ROW_DAMPED',
                'astra_archive':'ASTRA'}
        stack=[]
        for (name,target,seed),(model,c,records) in choices.items():
            if name!=ds:
                continue
            ix=list(arc['case_ids']).index(f"{lit.replace('-','')}_{target}_{seed}")
            h=features(model,test)
            before=score(y,predict(h,model[2:]))
            vec=[]
            for method,rep,selected,pair,vg,norm,count,ms in records+[('astra_archive',0,'archived',None,None,None,None,None)]:
                reference=None
                if method in stored:
                    col=ix*len(arc['methods'])+list(arc['methods']).index(stored[method])
                    reference=arc['correct'][:,col]
                corr=reference if pair is None else predict(h,pair)
                if method=='base' and not np.array_equal(corr,reference):
                    raise ValueError('baseline mismatch')
                diff=None if reference is None or pair is None else int((reference!=corr).sum())
                rec=score(y,corr)
                if rep==0:
                    vec.append(corr)
                rows.append(dict(dataset=name,target=target,seed=seed,diagnosed=c,method=method,
                         rep=rep,choice=selected,validation_calls=count,
                         accepted=bool(selected) if pair is not None else None,
                         validation_gain_pp=None if vg is None else 100*vg,
                         balanced_accuracy_pct=100*rec.mean(),test_gain_pp=100*(rec-before).mean(),
                         worst_recall_loss_pp=max(0,100*(before-rec).max()),
                         target_recall_pct=100*rec[target],heldout=gate(before,rec),
                         update_norm=norm,wall_ms=ms,disagree_archive=diff))
            stack.append(np.array(vec).T)
        snap=np.stack(stack,axis=1)
        n,ns,nm=snap.shape
        methods=list(dict.fromkeys(r['method'] for r in rows if not r['rep']))
        b=np.zeros((NBOOT+1,ns,nm))
        for cls in range(10):
            mat=snap[y==cls].reshape(-1,ns*nm)
            unique,cnt=np.unique(mat,axis=0,return_counts=True)
            # Each replicate draws the same images for all checkpoints and methods.
            draws=rng.multinomial(len(mat),cnt/len(mat),size=NBOOT)
            b+=np.vstack((cnt,draws)).dot(unique.astype(float)).reshape(NBOOT+1,ns,nm)*10./len(mat)
        bootstrap.append(b)
        for (name,seed,tag,kind),(model,proposed,chosen) in faults.items():
            if name!=ds:
                continue
            t=features(model,test)
            raw=score(y,predict(t,model[2:]))
            rec=score(y,predict(t,chosen[1]))
            healthy=source(root,ds,seed,'BASE')
            checks.append(dict(dataset=name,seed=seed,variant=tag,algorithm=kind,
                           accepted=bool(chosen[0]),test_gain_pp=100*(rec-raw).mean(),
                           worst_recall_loss_pp=max(0,100*(raw-rec).max()),heldout=gate(raw,rec),
                           proposed_equals_base=all(np.array_equal(v,w) for v,w in zip((*model[:2],*proposed),healthy))))
    allb=np.concatenate(bootstrap,axis=1).mean(axis=1)
    for i,m in enumerate(methods):
        for ref in ('base','adam_row'):
            if ref==m:
                continue
            u=allb[:,i]-allb[:,methods.index(ref)]
            lo,hi=np.percentile(u[1:],[2.5,97.5])
            cases.append(dict(method=m,reference=ref,delta_pp=u[0],lo_pp=lo,hi_pp=hi))
    summary={}
    for m in dict.fromkeys(r['method'] for r in rows):
        z=[r for r in rows if r['method']==m]
        summary[m]={'n':len(z),'accepted':None if m=='astra_archive' else sum(r['accepted'] for r in z),
                    'heldout':sum(r['heldout'] for r in z),
                    'test_gain_pp':np.mean([r['test_gain_pp'] for r in z]),
                    'mean_worst_loss_pp':np.mean([r['worst_recall_loss_pp'] for r in z]),
                    'median_ms':None if m=='astra_archive' else np.median([r['wall_ms'] for r in z]),
                    'archive_differences':None if z[0]['disagree_archive'] is None else sum(r['disagree_archive'] for r in z)}
    save_csv(out/'by_checkpoint.csv',rows)
    save_csv(out/'faults.csv',checks)
    save_csv(out/'bootstrap.csv',cases)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    root=verify(sys.argv[1])
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=True,parents=True)
    choices,faults=select(root)
    summarize(root,choices,faults,out)
