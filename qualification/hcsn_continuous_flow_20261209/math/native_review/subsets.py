"""Sufficient forward-invariant top-k sets. Check only initial and completed schedules."""
from check import auxiliary,parse,schedule,softmax,apply,np,sys,os,Path,sha,json,HERE,top,K

def nested(p,q):
    order=np.argsort(-p,axis=1,kind='stable')
    a=np.take_along_axis(p,order,axis=1)
    b=np.take_along_axis(q,order,axis=1)
    width=np.full(len(p),10)
    slack=np.zeros(len(p))
    for k in range(2,10):
        P=a[:,:k]; Q=b[:,:k]
        total=P.sum(1)[:,None]
        U=total*Q/Q.sum(1)[:,None]
        tv=np.sum(abs(U-P),axis=1)[:,None]*.5
        upper=np.minimum(U+tv,Q*np.max(P/Q,axis=1,keepdims=True))
        lower=np.maximum(U-tv,Q*np.min(P/Q,axis=1,keepdims=True))
        # For candidate i, a competing class always has at least this much mass.
        competitor=np.broadcast_to(lower.max(axis=1,keepdims=True),lower.shape).copy()
        competitor[np.arange(len(P)),lower.argmax(axis=1)]=np.sort(lower,axis=1)[:,-2]
        competitor=np.maximum(competitor,(total-upper)/(k-1))
        gap=np.min(2*competitor-upper-a[:,k,None],axis=1)
        active=(gap>1e-12)&(width==10)
        slack[active]=gap[active]
        width[active]=k
    allowed=np.argsort(order,axis=1)<width[:,None]
    return allowed,slack

def audit(v,t,y,steps):
    q=softmax(t,axis=1)
    orig=top(v); exact=top(t); rows=np.arange(len(v))
    x=v.copy(); data={}
    allowed=np.ones_like(v,dtype=bool)
    slack=1.
    for n in range(18):
        p=softmax(x,axis=1)
        hit,gap=nested(p,q)
        if np.any(gap>0):slack=min(slack,float(gap[gap>0].min()))
        allowed&=hit
        assert np.all(allowed[rows,top(x)])
        if n in (0,1,2,3,5,9,17):
            impossible=(top(x)!=y)&(t[rows,y]<=t[rows,top(x)])
            a=~allowed[rows,y]; b=~allowed[rows,exact]
            m=allowed.sum(1)
            fixed=np.where(allowed,t,-np.inf).argmax(1)==top(x)
            data[n]=dict(locked=int(sum(m<10)),true_outside=int(a.sum()),target_winner_outside=int(b.sum()),
                        fixed_winner=int(fixed.sum()),fixed_winner_wrong=int(sum(fixed&(top(x)!=y))),
                        fixed_winner_correct=int(sum(fixed&(top(x)==y))),
                        width_counts=np.bincount(m,minlength=11).tolist(),excluded_true_union=int((impossible|a).sum()),
                        wrong=int(sum(top(x)!=y)),target_disagreement=int(sum(top(x)!=exact)),
                        tv_floor_mean=float(np.mean(.5*(np.sum(abs(p-q)*~allowed,1)+np.abs(np.sum((p-q)*allowed,1))))))
            if n==17:data[n]['not_certified']=np.flatnonzero(~fixed).tolist()
        if n==17:break
        for j,pairs in enumerate(schedule()):
            for k,pair in enumerate(pairs):
                z,_=apply(x,t,pair,'narrow',steps[j,k])
                assert np.all(z[~allowed]==x[~allowed]) and np.all(allowed[rows,top(z)])
                x=z
    return dict(min_certificate_slack=slack,snapshots=data)

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    source=Path(sys.argv[2])
    assert sha(source)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    v,records=parse(source)
    y,target,_=auxiliary(Path(sys.argv[1]))
    out={}
    for seed,t in target.items():
        out[seed]=r=audit(v[K:],t[K:],y[K:],records[seed][3]['narrow'][0])
        print(seed,r['snapshots'][17],flush=True)
    (HERE/'SUBSETS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

