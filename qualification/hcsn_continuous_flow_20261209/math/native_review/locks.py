"""Sufficient certificates for permanent top-two confinement of the strong gate."""
from check import auxiliary,parse,schedule,softmax,apply,np,sys,os,Path,sha,json,HERE,top,K

def certificate(p,q):
    # Use an explicit safety margin on observed numerical inequalities.
    order=np.argsort(-p,axis=1,kind='stable')[:,:3]
    a,b,c=np.take_along_axis(p,order,axis=1).T
    y,z=np.take_along_axis(q,order[:,:2],axis=1).T
    u=(a+b)*y/(y+z)
    v=a+b-u
    slack=np.minimum(2*b-a-c,2*np.minimum(u,v)-np.maximum(u,v)-c)
    lock=slack>1e-12
    m=np.zeros_like(p,dtype=bool)
    m[np.arange(len(p))[:,None],order[:,:2]]=True
    tv=.5*(abs(a+b-y-z)+(abs(p-q)*~m).sum(axis=1))
    return lock,m,tv,slack

def audit(v,t,y,steps):
    q=softmax(t,axis=1)
    orig=top(v); exact=top(t)
    rows=np.arange(len(v))
    impossible=(orig!=y)&(t[rows,y]<=t[rows,orig])
    locked=np.zeros(len(v),bool)
    allowed=np.ones_like(v,dtype=bool)
    bound=np.zeros(len(v))
    x=v.copy()
    data={}
    min_slack=1.
    for turn in range(18):
        p=softmax(x,axis=1)
        hit,mask,tv,s=certificate(p,q)
        assert np.all(allowed[rows,top(x)])
        new=hit&~locked
        if new.any():min_slack=min(min_slack,float(s[new].min()))
        allowed[new]=mask[new]
        bound[new]=tv[new]
        locked|=hit
        assert np.all(.5*abs(p-q).sum(axis=1)>=bound-1e-11)
        if turn in (0,1,2,3,5,9,17):
            a=~allowed[rows,y]; b=~allowed[rows,exact]
            data[turn]=dict(locked=int(locked.sum()),true_outside=int(a.sum()),target_winner_outside=int(b.sum()),
                    excluded_true_union=int((impossible|a).sum()),tv_lower_mean=float(bound.mean()),
                    tv_lower_max=float(bound.max()),top_disagreements=int(sum(top(x)!=exact)))
        if turn==17: break
        for j,block in enumerate(schedule()):
            for k,pair in enumerate(block):
                z,_=apply(x,t,pair,'narrow',steps[j,k])
                assert not np.any((z!=x)&~allowed)
                assert np.all(allowed[rows,top(z)])
                x=z
    return dict(min_slack=min_slack,snapshots=data)

def example():
    p=np.array([[4.,3.,1.,.9,.8,.7,.6,.5,.4,.3]])
    q=np.array([[4.1,3.,5.,.9,.8,.7,.6,.5,.4,.3]])
    x=np.log(p); t=np.log(q)
    assert certificate(softmax(x,axis=1),softmax(t,axis=1))[0][0]
    for group in schedule():
        for pair in group:
            x,_=apply(x,t,pair,'narrow',1.)
    assert top(x)[0]==0 and top(t)[0]==2
    return True

if __name__=='__main__':
    os.sched_setaffinity(0,{2})
    source=Path(sys.argv[2])
    assert sha(source)==json.loads((HERE/'RESULT.json').read_bytes())['artifact_sha256']
    v,records=parse(source)
    y,target,_=auxiliary(Path(sys.argv[1]))
    out=dict(no_tie_counterexample=example(),public={})
    for seed,t in target.items():
        r=audit(v[K:],t[K:],y[K:],records[seed][3]['narrow'][0])
        out['public'][seed]=r
        print(seed,r['snapshots'][0],r['snapshots'][17],flush=True)
    (HERE/'LOCKS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')

