"""Label-free contraction and trajectory invariants of frozen pair coefficients."""
from check import (auxiliary,Path,np,sys,os,json,sha,HERE,ROOT,top,parse,K,N,MODES,
                   peak,softmax,expit,schedule,support,apply)
from itertools import combinations
from hashlib import sha256

def compare(base,y,rows):
    # Compare the independent parse with all the published error/flip decompositions.
    official=json.loads((ROOT/'native_contact'/'RESULT.json').read_bytes())
    assert official['artifact']=='a2d9515adcd0b7c0250896114094acb5729e2eb559ddc05c966d5da86ab051cd'
    assert official['head']==sha256(base.astype('<f4').tobytes()).hexdigest()
    b=top(base)[K:]
    def counts(p):
        q=p[K:]
        correct=q==y[K:]
        prior=b==y[K:]
        return [int(sum(correct)),int(sum(prior&~correct)),int(sum(correct&~prior)),int(sum(q!=b))]
    assert counts(top(base))==official['base']
    for seed,(ex,mix,fused,paths) in rows.items():
        ref=official['seeds'][str(seed)]
        assert counts(ex)==ref['exact'] and counts(fused)==ref['blend'] and mix==ref['mix']
        for mode,name in zip(MODES,['half','top','free']):
            stats=ref[name]; steps,pred=paths[mode]
            assert stats['zero']==int(sum(steps.ravel()==0)) and stats['one']==int(sum(steps.ravel()==1))
            assert stats['interior']==int(np.count_nonzero((steps>0)&(steps<1)))
            assert [counts(v) for v in pred]==stats['rounds']
    return dict(official_sha256=sha(ROOT/'native_contact'/'RESULT.json'),integer_summaries=88)

def divergences(p,q):
    logratio=np.log(p)-np.log(q)
    return np.column_stack([np.sum(p*logratio,1),-np.sum(q*logratio,1),.5*np.sum(abs(p-q),1)])

def stats(x):
    return [float(f) for f in np.quantile(x,[0.,.5,1.])]

def contraction(v,t,mode,steps):
    p=softmax(v,axis=1)
    q=softmax(t,axis=1)
    r0=p/q
    A=np.broadcast_to(np.eye(10),(len(v),10,10)).copy()
    start=divergences(p,q)
    last=start.copy()
    worst=np.zeros(3)
    x=v.copy()
    peak_mass=peak_range=0.
    direct_active=np.zeros(len(v),int)
    for j,pairs in enumerate(schedule()):
        for n,pair in enumerate(pairs):
            i,k=pair; alpha=steps[j,n]
            a=alpha*support(x,pair,mode)
            direct_active+=a>0
            z=x[:,i]-x[:,k]; u=t[:,i]-t[:,k]; h=u-z
            # Stable secant slope of the logistic in current/desired log odds.
            f=np.divide(np.expm1(a*h),np.expm1(h),out=a.copy(),where=h!=0)
            kappa=f*np.exp(np.logaddexp(0.,u)-np.logaddexp(0.,z+a*h))
            kappa=np.where(a==1,1.,kappa)
            assert kappa.min()>=0. and kappa.max()<=1.+1e-12
            kappa=np.minimum(kappa,1.)[:,None]
            c=q[:,i]/(q[:,i]+q[:,k])
            mean=c[:,None]*A[:,i]+(1-c)[:,None]*A[:,k]
            A[:,i]=(1-kappa)*A[:,i]+kappa*mean
            A[:,k]=(1-kappa)*A[:,k]+kappa*mean
            x,_=apply(x,t,pair,mode,alpha)
            s=softmax(x,axis=1)
            reconstruct=q*np.einsum('bij,bj->bi',A,r0)
            peak_mass=max(peak_mass,peak(reconstruct-s))
            assert A.min()>=0.
            next_div=divergences(s,q)
            worst=np.maximum(worst,(next_div-last).max(axis=0))
            last=next_div
    assert peak_mass<1e-11 and worst.max()<1e-11
    rho=np.zeros(len(v))
    for i,j in combinations(range(10),2):
        rho=np.maximum(rho,np.sum(abs(A[:,i]-A[:,j]),axis=1)*.5)
    peak_range=max(0.,float(np.max(np.ptp(s/q,axis=1)/np.ptp(r0,axis=1)-rho)))
    assert peak_range<1e-10 and peak(A.sum(axis=2)-1.)<1.e-12
    if mode=='all':
        assert steps.min()>0 and A.min()>0 and (rho<1.).all()
    return dict(measure_order=['KL(p||q)','KL(q||p)','TV'],initial_mean=start.mean(axis=0).tolist(),
             final_mean=last.mean(axis=0).tolist(),peak_per_step_increase=worst.tolist(),
             peak_mass_reconstruction_error=peak_mass,max_oscillation_bound_residual=peak_range,
             active_pairs_min_median_max=stats(direct_active),positive_matrix_rows=int(sum(A.min(axis=(1,2))>0)),
             min_entry=float(A.min()),dobrushin_min_median_max=stats(rho),
             min_fitted_step=float(steps.min()),touches=45*len(v))

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    data=Path(sys.argv[1]); artifact=Path(sys.argv[2])
    assert sha(artifact)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    base,rows=parse(artifact)
    y,target,_=auxiliary(data)
    out=dict(compare=compare(base,y,rows),public={})
    for seed,v in target.items():
        x=base[K:]; t=v[K:]
        out['public'][seed]={}
        for mode in MODES:
            r=contraction(x,t,mode,rows[seed][3][mode][0])
            out['public'][seed][mode]=r
            print(seed,mode,r['final_mean'],r['dobrushin_min_median_max'],r['positive_matrix_rows'],flush=True)
    (HERE/'CONTRACTION.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

