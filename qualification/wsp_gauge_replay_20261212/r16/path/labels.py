"""Stage-specific labeled reader. Call only for a released panel."""
from source import *
def released(x,file):
    # Read exactly the requested panel keys, never an aggregate of unsealed outcomes.
    with np.load(file,allow_pickle=False)as f:
        pay,missing,outcome=[f[x.k+'_'+n]for n in ('pay','missing','outcome')]
    assert pay.shape==(len(x.t),3,2) and missing.shape==pay.shape[:2]and outcome.shape==(len(x.t),5)
    known=np.isfinite(pay).all(2);assert (np.isfinite(pay[:,:,0])==np.isfinite(pay[:,:,1])).all()
    assert (known[x.ix]==(missing[x.ix]==0)).all()and np.isin(missing,[0,1,2,3]).all()
    assert np.nanmin(pay[:,:,1])>=0.
    return make(x,pay,missing,outcome)
def make(x,pay,missing,outcome):
    known=np.isfinite(pay).all(2);y=outcome[x.ix].astype(int)
    ok=y[:,0]>=0;valid=y[ok];assert np.isin(valid[:,0],np.arange(7)).all()
    assert np.isin(valid[:,1],[-1,0,1]).all() and (valid[:,4]==(valid[:,2]>abs(valid[:,3]))).all()
    assert (valid[:,2]>=abs(valid[:,3])).all()and ((valid[:,2]-abs(valid[:,3]))%2==0).all()
    active=np.zeros(len(x.t),bool);active[x.ix]=True
    data={};use={}
    def add(key,mask,v):
        use[key]=mask;data[key]=v.reshape(len(v),-1).astype(float)
    add('outcome',ok,np.column_stack([np.eye(7)[valid[:,0]],np.eye(3)[valid[:,1]+1],valid[:,4]]))
    allrows=np.ones(x.n,bool);m=missing[x.ix].astype(int)
    add('liquidity',allrows,np.column_stack([(m==0).all(1),np.eye(4)[m].reshape(x.n,-1)]))
    q=known[x.ix,1];g=pay[x.ix[q],1,0]
    add('trend',q,np.eye(3)[1+np.sign(g).astype(int)])
    support={}
    for j in range(4):
        r=x.j==j;obs=x.ix[r]
        lead=obs[:,None]+np.arange(4-j)
        a=patterns(j)
        sign=a[None,:,:,None];available=active[lead][:,None,:,None]
        g=pay[lead,:,0][:,None];c=pay[lead,:,1][:,None]
        net=np.where(available&(sign!=0),sign*g-c-.10,0.)
        value=0.
        for i in range(3-j,-1,-1):
            value=np.nan_to_num((net[:,:,i]+G*value).clip(-4,4),nan=-4.)
        assert np.all(value[:,0]==0)
        add('q'+str(j),r,value/4.)
        support[j]=np.isfinite(net).all(2)
    return B(pay=pay,missing=missing,outcome=outcome,known=known,data=data,use=use,support=support)
def reflect(name,v):
    if name=='outcome':return np.c_[v[:,:7][:,::-1],v[:,7:10][:,::-1],v[:,10]]
    if name=='trend':return v[:,::-1]
    if name=='liquidity':return v
    return v.reshape(len(v),-1,3)[:,invert(int(name[-1]))].reshape(v.shape)
def readback_check(x,y):
    n=0;err=0.
    for j in range(4):
        label=y.data['q'+str(j)].reshape(-1,len(patterns(j)),3)*4.
        actual=set(x.ix)
        for i,idx in enumerate(x.ix[x.j==j]):
            for p,seq in enumerate(patterns(j)):
                for l in range(3):
                    u=0.
                    for step in reversed(range(len(seq))):
                        t=int(idx+step);a=int(seq[step])if t in actual else 0
                        if not a:u*=G
                        elif not y.known[t,l]:u=-4.
                        else:
                            g,c=y.pay[t,l];u=max(-4.,min(4.,a*g-c-.1+G*u))
                    err=max(err,abs(u-label[i,p,l]));n+=1
    assert err<1.e-11
    return dict(paths_lags=n,max_error=err)
