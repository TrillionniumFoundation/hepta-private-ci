"""Hard-label softmax CE in 1024 distributed rows. No temporal reverse pass."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import argparse
import csv
from fractions import Fraction as Q
import json
from math import factorial, sqrt
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter as clock

import numpy as np
from scipy.linalg import hadamard
from distributed import tight as T
from entropy.head import Data, loss, audit, REF
from entropy.study import features, LAMBDAS, save, score
from flow.paired import load
from implicit.cell import TABLE

HERE=Path(__file__).resolve().parent
TASKS=('av','digits','har')
N,ALPHA,M=T.N,float(T.ALPHA),5.
R=4.e-7
MAIN=.001
NREP=3
METHODS=('tight','write')


def curvature():
    # Standalone rational second-order bound on the FULL decoder composition.
    from graded.refine import weight_bounds
    from graded.rails import refine
    b=T.B
    b.t.certificate()
    b.t.smooth()
    out=[]
    for i,center in enumerate(b.CENTER):
        x,r,v,w,a,h2=refine(center,b.R)
        _,_,va,wa=b.propagate(center,Q(0),120)
        d=abs(b.SLOPE[i])
        other=abs(b.SLOPE[1-i])
        gap=abs(b.ANCHOR[0]-b.ANCHOR[1])
        h=abs(x-b.ANCHOR[i])+r+b.EPS
        assert h<gap/2
        _,err=weight_bounds(i,h)
        floor=(abs(va-b.SLOPE[i])+wa)/d+err*(abs(v)+w)
        slope=(abs(a)+h2)/d
        assert floor<T.FLOOR and slope<T.C[i]
        t=h/(gap-h)
        ds=gap/(gap-h)**2
        d2s=2*gap/(gap-h)**3
        dw=4*t**3*ds
        d2w=(12*t**2+32*t**6)*ds**2+4*t**3*d2s
        spread=Q(1,2)+h/d+(gap+h)/other
        dd=d2w*spread+2*dw*(1/d+1/other)
        second=dd*(abs(v)+w)**2+(1/d+err)*(abs(a)+h2)
        assert second<T.C[i]
        out.append(dict(center=str(center),intercept=T.decimal(floor),slope=T.decimal(slope),
                        decoder_second=T.decimal(dd),station_second=T.decimal(second)))
    assert T.ALPHA*(511*T.C[0]+512*T.C[1])*Q('1.003')**3<Q('1.571e-6')
    return out


def exact():
    # Relies on the two table inequalities in distributed.tight.proof.
    assert N==1024 and T.ALPHA==Q('2.4e-10') and T.B.R==Q('4e-7')
    assert T.FLOOR==Q('3e-11') and T.C==(Q('4.403'),Q('8.270'))
    def tau(r):
        return (1+T.FLOOR+T.C[0]*r)**511*(1+T.FLOOR+T.C[1]*r)**512-1
    r=Q('8.2e-8')
    log=Q('2.303')
    lam=Q('.001')
    assert sum(log**k/factorial(k) for k in range(18))>10
    a=tau(r)
    assert a<Q('.000531875') and tau(T.B.R)<Q('.002598')
    assert 25*T.ALPHA**2*(1+a)**2*2*log < r*r*lam
    gap=log*a*a/(2*lam)
    assert gap<Q('.000325749')
    return dict(stations=N,alpha=str(T.ALPHA),lambda_main=str(lam),radius=str(r),
                tau_upper=T.decimal(a),gap_upper=T.decimal(gap),
                full_tau_upper=T.decimal(tau(T.B.R)),repetitions=NREP)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def previous(table):
    return {(r['task'],r['method'],float(r['lam'])):r
            for r in read(HERE.parent/'entropy'/table)
            if r['features']=='hx' and r['seed']=='13' and r['method'] in METHODS}


def tau(r):
    a,b=map(float,T.C)
    return np.expm1(511*np.log1p(a*r+float(T.FLOOR))+512*np.log1p(b*r+float(T.FLOOR)))


def timeit(fn):
    times=[]
    for i in range(NREP+1):
        start=clock()
        obj=fn()
        if i:
            times.append(1000*(clock()-start))
    return float(np.median(times)),obj


def prepare(root,task,prev,log):
    x,y,_,n,t=load(root,task,13)
    ft,y0=timeit(lambda:features(x[:t],n,task))
    f=y0[:n]
    y=np.eye(y.shape[1])[y[:t].argmax(1)]
    data=Data(f,y[:n],np.full(n,1/n))
    assert np.sum(f*f)/n<=1+1e-13
    h=hadamard(N,dtype=float)[:f.shape[1]]/32
    np.testing.assert_array_equal(h@h.T,np.eye(len(h)))
    models={}
    for lam in LAMBDAS:
        for method in METHODS:
            def fit():
                v,it,rec=data.bp(lam,REF) if method=='tight' else data.write(lam)
                return h.T@v,v,it,rec,score(y0[n:],y[n:],v)
            ms,(w,v,it,rec,(val,acc))=timeit(fit)
            err=audit(data,v,lam,rec)
            old=prev[task,method,lam]
            assert abs(val-float(old['val_ce']))<1e-7 and abs(rec[0]-float(old['objective']))<1e-8
            active=int((np.linalg.norm(w,axis=1)>0).sum())
            assert active==N and abs(np.linalg.norm(v)-np.linalg.norm(w))<1e-10
            row=dict(task=task,method=method,lam=lam,train=n,val=t-n,width=len(h),classes=w.shape[1],
                     calls=it,active_rows=active,feature_ms=ft,fit_val_ms=ms,linear_objective=rec[0],
                     linear_gap=rec[2],audit_abs=err,val_ce=val,val_acc=acc)
            models[method,lam]=row,w
            log.append(row)
    best={m:min(LAMBDAS,key=lambda l:models[m,l][0]['val_ce']) for m in METHODS}
    for (m,l),(row,w) in models.items():
        row.update(own=int(l==best[m]),matched=int(l==best['write']),
                   fixed=int(l==MAIN),replay=int(l==MAIN or l in best.values()))
        assert row['own']==int(prev[task,m,l]['own'])
    print('validated',task,best,flush=True)
    return models


def envelope(x,w):
    # Each logit gets its own prefix maximum and displacement allowance.
    m=np.column_stack([np.abs(np.cumsum(x*col,axis=1)).max(1) for col in w.T])
    rad=ALPHA*1.003*m
    assert rad.max()<R
    point=tau(rad/2)*m
    return point,m.max(),rad.max()


def rms(z):
    return float(np.linalg.norm(z)/sqrt(len(z)))


def candidate(x,y,w,lam):
    z=x@w
    ce,r=loss(z,y,np.full(len(y),1/len(y)))
    e=float(np.linalg.norm(x.T@r+lam*w))
    rnorm=rms(r*len(r))
    assert rnorm*rnorm<=ce+1e-13
    u,peak,rad=envelope(x,w)
    g=rms(u)
    norm=float(np.linalg.norm(w))
    jl=ce+lam*norm*norm/2
    lo=jl-rnorm*g
    hi=jl+rnorm*g+g*g/4
    return dict(linear_ce=ce,linear_objective=jl,objective_lo=lo,objective_hi=hi,
                stationarity=e,residual=rnorm,weight_norm=norm,prefix=peak,
                candidate_radius=rad,train_score_rms_bound=g)


def localize(c,lam,ref):
    # If J*<=ref, any optimizer has norm <=sqrt(2 ref/lambda).
    r=ALPHA*1.003*M*max(c['weight_norm'],sqrt(2*ref/lam))
    assert r<R
    u=c['train_score_rms_bound']
    for i in range(7):
        a=tau(r)
        b=c['stationarity']+a*c['residual']
        gap=u*u/4+b*b/(2*lam)
        dist=(b+sqrt(b*b+lam*u*u/2))/lam
        if not i:
            c.update(initial_radius=r,initial_gap=gap)
        if i<6:
            r=min(r,ALPHA*1.003*(c['prefix']+M*dist))
    c.update(local_radius=r,local_tau=a,distance=dist,gap_lo=max(0.,c['objective_lo']-ref),gap_hi=gap)
    assert c['gap_lo']<=gap+1e-11


def stream(exe,z,w):
    values=[]
    for start in range(0,len(z),3072//w.shape[1]):
        block=z[start:start+3072//w.shape[1]]
        u=block[:,None,:]*w.T[None,:,:]
        buff=TABLE.tobytes()+np.float64(ALPHA).tobytes()+u.tobytes()
        cmd=subprocess.run([str(exe)],input=buff,stdout=subprocess.PIPE,check=True)
        values.append(np.frombuffer(cmd.stdout,dtype=np.float64).reshape(len(block),w.shape[1],4))
    a=np.concatenate(values)
    assert np.isfinite(a).all() and a[:,:,1].max()<R
    return a


def test(row,exe,x,y,w,old):
    z=x@w
    ce,acc=score(x,y,w)
    if old:
        assert abs(ce-float(old['test_ce']))<1e-7 and abs(acc-float(old['test_acc']))<1e-12
    point,_,rad=envelope(x,w)
    guess=z.argmax(1)
    ix=np.arange(len(z))
    upper=z+point
    upper[ix,guess]=-np.inf
    safe=(z-point)[ix,guess]>upper.max(1)
    before=clock()
    out=stream(exe,x,w)
    ms=1000*(clock()-before)
    actual=out[:,:,0]
    hit=actual.argmax(1)
    err=abs(z-actual)
    assert np.max(err-point)<1e-12
    assert out[:,:,1].max()<=rad+1e-16 and np.all(hit[safe]==guess[safe])
    test_ce,_=loss(actual,y,np.full(len(y),1/len(y)))
    ce_delta=2*point.max(1).mean()
    assert abs(ce-test_ce)<=ce_delta+2.e-12
    row.update(test=len(y),linear_test_ce=ce,chain_test_ce=test_ce,
               test_ce_bound=ce_delta,linear_correct=int((guess==y.argmax(1)).sum()),
               chain_correct=int((hit==y.argmax(1)).sum()),changed=int((hit!=guess).sum()),
               prefix_safe=int(safe.sum()),chain_logits=len(z)*w.shape[1],
               max_score_bound=float(point.max()),max_score_error=float(err.max()),
               max_radius=float(out[:,:,1].max()),max_local_slope_delta=float(out[:,:,3].max()),
               suffix_min=float(out[:,:,2].min()),suffix_max=float(out[:,:,2].max()),
               replay_ms=ms)
    print('replayed',*(row[k] for k in ('task','method','lam','chain_correct','changed',
          'prefix_safe','max_score_error','gap_lo','gap_hi','replay_ms')),flush=True)


def evaluate(root,task,models,exe,previous_test):
    x,y,_,n,t=load(root,task,13)
    f=features(x,n,task)
    h=hadamard(N,dtype=float)[:f.shape[1]]/32
    x=f@h
    y=np.eye(y.shape[1])[y.argmax(1)]
    assert np.linalg.norm(x,axis=1).max()<=M
    for lam in sorted(LAMBDAS,key=lambda v:(v!=MAIN,v)):
        if not models['tight',lam][0]['replay']:
            continue
        rows={m:candidate(x[:n],y[:n],models[m,lam][1],lam) for m in METHODS}
        ref=rows['tight']['objective_hi']
        for m in METHODS:
            rec,w=models[m,lam]
            row=rows[m]
            localize(row,lam,ref)
            assert abs(row['linear_objective']-rec['linear_objective'])<1e-10
            assert abs(row['stationarity']**2/(2*lam)-rec['linear_gap'])<1e-9
            if m=='tight':
                assert row['gap_hi']<.001
            else:
                assert row['gap_lo']>.001
            item=dict(**rec,**{k:v for k,v in row.items() if k not in rec})
            item['full_grid_ms']=rec['feature_ms']+sum(a['fit_val_ms'] for (j,l),(a,v) in models.items() if j==m)
            test(item,exe,x[t:],y[t:],w,previous_test.get((task,m,lam)))
            yield item


def run(root,out):
    out.mkdir(parents=True,exist_ok=True)
    lock=[]
    old=previous('validation.csv')
    models={task:prepare(root,task,old,lock) for task in TASKS}
    save(out/'entropy_lock.csv',lock)
    old_test=previous('test.csv')
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'stable'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-fopenmp',
                        str(HERE/'stable.cpp'),'-o',str(exe)],check=True)
        for task in TASKS:
            for row in evaluate(root,task,models[task],exe,old_test):
                records.append(row)
                save(out/'entropy.csv',records)
    return records


def prox(a,y,rho):
    # Minimize CE + rho/2 * ||z-a||² separately in each row.
    from scipy.special import wrightomega
    b=a+y/rho-np.log(rho)
    logz=a.mean(axis=1,keepdims=True)+np.log(y.shape[1])
    for j in range(35):
        o=wrightomega(b-logz)
        p=rho*o
        diff=p.sum(axis=1,keepdims=True)-1
        if np.max(abs(diff))<1e-12:
            break
        logz+=diff/(p/(1+o)).sum(axis=1,keepdims=True)
    else:
        raise ArithmeticError('per-row CE solve failed')
    return a+(y-p)/rho


def admm(data,lam,rho=.03):
    from scipy.linalg import cho_factor,cho_solve
    x,y=data.x,data.y
    assert x is not None and np.all(data.mass==1/len(x))
    h=x.T@x
    h.flat[::len(h)+1]+=len(x)*lam/rho
    c=cho_factor(h)
    z=np.zeros_like(y)
    dual=np.zeros_like(y)
    for it in range(1,1001):
        v=cho_solve(c,x.T@(z-dual))
        rec=data.eval(v,lam)
        if rec[2]<REF:
            return v,it,rec
        new=1.7*(x@v)-.7*z
        z=prox(new+dual,y,rho)
        dual+=new-z
    raise ArithmeticError(('ADMM gap',rec[2]))

def split_study(root,out):
    """Three fixed-lambda replications with the alternative logit-splitting solver."""
    rows=[]
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'stable'
        subprocess.run(['g++','-std=c++17','-O3','-ffp-contract=off','-fopenmp',
                        str(HERE/'stable.cpp'),'-o',str(exe)],check=True)
        for task in TASKS:
            x,y,_,n,t=load(root,task,13)
            ft,f=timeit(lambda:features(x[:t],n,task))
            labels=np.eye(y.shape[1])[y.argmax(1)]
            data=Data(f[:n],labels[:n],np.full(n,1/n))
            h=hadamard(N,dtype=float)[:f.shape[1]]/32
            def fit():
                v,it,rec=admm(data,MAIN)
                return h.T@v,v,it,rec,score(f[n:],labels[n:t],v)
            ms,(w,v,it,rec,(val,acc))=timeit(fit)
            err=audit(data,v,MAIN,rec)
            x=features(x,n,task)@h
            active=int((np.linalg.norm(w,axis=1)>0).sum())
            assert active==N and np.linalg.norm(x,axis=1).max()<=M
            cert=candidate(x[:n],labels[:n],w,MAIN)
            assert abs(cert['linear_objective']-rec[0])<1e-10
            localize(cert,MAIN,cert['objective_hi'])
            assert cert['gap_hi']<1e-3
            row=dict(task=task,method='split',lam=MAIN,train=n,val=t-n,width=len(h),
                     classes=w.shape[1],calls=it,active_rows=active,feature_ms=ft,
                     fit_val_ms=ms,linear_gap=rec[2],audit_abs=err,val_ce=val,val_acc=acc,**cert)
            test(row,exe,x[t:],labels[t:],w,None)
            rows.append(row)
            save(out/'entropy_split.csv',rows)
    return rows


def verify(root):
    lock=read(root/'entropy_lock.csv')
    joint=read(root/'entropy.csv')
    split=read(root/'entropy_split.csv')
    assert len(lock)==30 and len(joint)==12 and len(split)==3
    old=previous('validation.csv')
    prior=previous('test.csv')
    key=lambda r:(r['task'],r['method'],float(r['lam']))
    matches={key(r):r for r in lock}
    assert set(matches)==set(old)
    assert {key(r) for r in joint}=={key(r) for r in lock if int(r['replay'])}
    assert {key(r) for r in split}=={(task,'split',MAIN) for task in TASKS}
    for task in TASKS:
        best={}
        for m in METHODS:
            best[m]=min(LAMBDAS,key=lambda l:float(matches[task,m,l]['val_ce']))
        for m in METHODS:
            for lam in LAMBDAS:
                r=matches[task,m,lam]
                assert int(r['own'])==(lam==best[m])
                assert int(r['matched'])==(lam==best['write'])
                assert int(r['replay'])==(lam==MAIN or lam in best.values())
                assert abs(float(r['val_ce'])-float(old[task,m,lam]['val_ce']))<1e-7
    for r in joint+split:
        task,m,lam=key(r)
        a={k:float(v) for k,v in r.items() if k not in ('method','task')}
        n=int(a['test'])
        if m!='split':
            assert all(r[k]==v for k,v in matches[key(r)].items())
        assert a['active_rows']==N and a['chain_logits']==n*a['classes']
        assert a['initial_radius']<R and a['candidate_radius']<R and a['max_radius']<R
        assert 0<=a['prefix_safe']<=n and a['changed']<=n-a['prefix_safe']
        assert a['max_score_error']<=a['max_score_bound']+1e-12
        assert abs(a['chain_test_ce']-a['linear_test_ce'])<=a['test_ce_bound']+2e-12
        assert abs(a['linear_gap']-a['stationarity']**2/(2*lam))<1e-9
        if key(r) in prior:
            assert abs(a['linear_test_ce']-float(prior[key(r)]['test_ce']))<1e-7
            assert abs(a['linear_correct']/n-float(prior[key(r)]['test_acc']))<1e-10
        if m=='split':
            ref=a['objective_hi']
            linear=next(q for q in joint if key(q)==(task,'tight',lam))
            assert abs(a['linear_objective']-float(linear['linear_objective']))<2*REF
        else:
            ref=float(next(q for q in joint if key(q)==(task,'tight',lam))['objective_hi'])
        cert=a.copy()
        localize(cert,lam,ref)
        for k in ('initial_radius','initial_gap','local_radius','local_tau','distance','gap_lo','gap_hi'):
            assert abs(cert[k]-a[k])<1e-14+1e-9*a[k]
        if m=='write':
            assert a['gap_lo']>.001
        else:
            assert a['gap_hi']<.001 and a['linear_gap']<=REF
        assert a['residual']**2<=a['linear_ce']+1e-12
    # Test the row-wise proximal equation including mixed signs and unequal logits.
    rng=np.random.default_rng(208)
    a=rng.normal(size=(17,6))
    y=np.eye(6)[rng.integers(6,size=len(a))]
    z=prox(a,y,.03)
    _,r=loss(z,y,np.ones(len(a)))
    assert np.max(abs(r+.03*(z-a)))<1e-10
    print('checked',len(lock),len(joint),len(split),sum(int(r['chain_logits']) for r in joint+split))


def certify(out,write):
    info=dict(constants=exact(),branches=curvature())
    path=out/'entropy_proof.json'
    if write:
        out.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(info,indent=2)+'\n')
    assert info==json.loads(path.read_text())
    print(info)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path,nargs='?')
    p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--split',action='store_true')
    p.add_argument('--certificate',action='store_true')
    p.add_argument('--write',action='store_true',help="Regenerate rational proof with --certificate")
    args=p.parse_args()
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    if args.certificate:
        certify(args.out,args.write)
    elif args.root:
        print(exact(),flush=True)
        (split_study if args.split else run)(args.root,args.out)
    else:
        exact()
        verify(args.out)
