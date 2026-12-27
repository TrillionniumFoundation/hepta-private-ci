"""Independent checks and a lower-dimensional exact constrained solver."""
from .study import (OUT,MODES,SEEDS,METHODS,TUNED,LINK,GAINS,DOMAINS,BUDGET,ORDERS,
                    read,save,prepare,initial,Editor,solve,np,R,argparse,Path,clock,data)
from .editor import trust


class Profiled:
    """Eliminate the two private matrices analytically before the trust-region solve."""
    def __init__(self,x,y,old,pen,gain):
        self.n=len(x)
        self.s=x.T@x
        self.t=x.T@y
        self.old=old.copy()
        self.w=np.vstack((old,np.zeros_like(old)))
        self.q=np.zeros((2,R,R))
        self.p=np.zeros((2,R,y.shape[1]))
        self.pen=pen
        self.tau=pen/gain

    def edit(self,m,z,y):
        self.q[m]+=z.T@z
        self.p[m]+=z.T@y
        a=self.s+self.pen*np.eye(2*R)
        b=self.t.copy()
        factors=[]
        for j in range(2):
            cols=slice(j*R,(j+1)*R)
            f=solve(self.q[j]+self.tau*np.eye(R),np.c_[self.q[j],self.p[j]])
            factors.append(f)
            a[cols,cols]+=self.tau*f[:,:R]
            b[cols]+=self.tau*f[:,R:]
        shared,self.dual=trust(a,b,self.s/self.n,self.old)
        self.w[:2*R]=shared
        for j,f in enumerate(factors):
            cols=slice(j*R,(j+1)*R)
            self.w[2*R:][cols]=f[:,R:]-f[:,:R]@shared[cols]

    def bytes(self):
        return sum(v.nbytes for v in vars(self).values() if isinstance(v,np.ndarray))


def check_tables(root):
    lock=read(root/'lock.csv')
    dev=read(root/'development.csv')
    assert len(lock)==len(METHODS)*len(MODES)
    assert len(dev)==len(MODES)*(4+len(GAINS)*len(TUNED))
    for row in lock:
        mode=row['mode'];method=row['method']
        subset=[r for r in dev if r['mode']==mode]
        def best(key):
            return min((r for r in subset if r['method']==key),key=lambda r:float(r['loss']))
        assert best('base')['pen']==row['pen']
        if method!='frozen':
            assert best(LINK.get(method,method))['gain']==row['gain']
    summary=read(root/'summary.csv')
    assert len(summary)==len(lock)*3
    actors={}
    for mode in MODES:
        rows=read(root/(mode+'_actor.csv'))
        for method in METHODS:
            for mask in DOMAINS:
                vals=sorted([r for r in rows if r['mask']==mask and r['method']==method],
                            key=lambda r:int(r['group']))
                assert len(vals)==27
                z=np.array([[float(r['accuracy']),float(r['loss'])] for r in vals])
                actors[mode,method,mask]=z
                rec=next(r for r in summary if (r['mode'],r['method'],r['mask'])==(mode,method,mask))
                np.testing.assert_allclose(z.mean(0),[float(rec['accuracy']),float(rec['loss'])],atol=1.e-12)
                if method in ('orth','paired_copy') and mask=='av':
                    assert float(rec['rms'])==0. and float(rec['changed'])==0.
    pairs=read(root/'paired.csv')
    assert len(pairs)==60
    for row in pairs:
        def scores(name):
            mode,method=name.split('/') if '/' in name else ('hx',name)
            return actors[mode,method,row['mask']]
        k=0 if row['metric']=='accuracy_pp' else 1
        diff=(scores(row['first'])-scores(row['second']))[:,k]*(100 if k==0 else -1)
        np.testing.assert_allclose(diff.mean(),float(row['mean']),atol=1.e-10)
    return lock


def compare(root,lock,out):
    x,y,a=data(root)
    x,y,a=x[:767],y[:767],a[:767]
    rows=[]
    for mode in MODES:
        settings=next(r for r in lock if r['mode']==mode and r['method']=='capped')
        pen,gain=float(settings['pen']),float(settings['gain'])
        for seed in SEEDS:
            z,t,stream,query,_,_=prepare(x,y,a,seed,slice(575,767),mode)
            assert np.linalg.matrix_rank(z)==2*R
            w=initial(z,t,pen)
            # Alter every unavailable value and check that all inputs remain identical.
            mix=np.random.default_rng(seed).permutation(np.unique(a[:575]))
            poison=x.copy()
            for j,group in enumerate(mix[24:].reshape(8,3)):
                ix=np.flatnonzero(np.isin(a,group))
                poison[ix,:,slice(10,20) if j%2==0 else slice(0,10)]=np.nan
            z2,t2,stream2,query2,_,_=prepare(poison,y,a,seed,slice(575,767),mode)
            np.testing.assert_array_equal(z,z2)
            for p,q in zip(stream,stream2):
                np.testing.assert_array_equal(p[1],q[1])
            np.testing.assert_array_equal(query[0],query2[0])
            np.testing.assert_array_equal(query[1],query2[1])
            for rev in ORDERS:
                full=Editor('capped',z,t,w,pen,gain)
                small=Profiled(z,t,w,pen,gain)
                durations=[[],[]];errs=[]
                for j,(m,b,l) in enumerate(stream[::-1] if rev else stream):
                    for k in ((0,1) if j%2==0 else (1,0)):
                        model=(full,small)[k]
                        tick=clock()
                        model.edit(m,b,l)
                        durations[k].append((clock()-tick)*1.e3)
                    errs.append(float(np.max(abs(full.w-small.w))))
                    np.testing.assert_allclose(full.w,small.w,atol=1.e-9,rtol=0)
                    np.testing.assert_allclose(full.dual,small.dual,atol=1.e-7,rtol=1.e-10)
                rows.append(dict(mode=mode,seed=seed,reverse=int(rev),initial=len(z),updates=sum(len(x[1]) for x in stream),
                         rank=np.linalg.matrix_rank(z),max_weight_delta=max(errs),
                         full_bytes=full.bytes(),profile_bytes=small.bytes(),
                         full8_ms=sum(durations[0]),profile8_ms=sum(durations[1])))
    save(out/'profile.csv',rows)
    for mode in MODES:
        data0=[r for r in rows if r['mode']==mode]
        print(mode,'max coefficient deviation',max(r['max_weight_delta'] for r in data0),
              'median ms',*[np.median([r[k] for r in data0]) for k in ('full8_ms','profile8_ms')])


def counterexample():
    # One old positive, three new negatives, unit ridge. A shared sign must flip.
    x=np.ones((4,1));y=np.array([[1.],[-1.],[-1.],[-1.]])
    old=initial(x[:1],y[:1],1.)
    current=initial(x,y,1.)
    np.testing.assert_allclose(old,.5)
    np.testing.assert_allclose(current,-.4)
    objective=lambda w: np.sum((x@w-y)**2)+np.sum(w*w)
    assert objective(current)<objective(old)
    assert (1-current[0,0])**2>(1-old[0,0])**2
    def prox(a,b):
        return (a/2+b)/2
    assert prox(1,-1)==-.25 and prox(-1,1)==.25
    # A loose constraint must produce the unconstrained ridge solution.
    rng=np.random.default_rng(7128)
    x=rng.normal(size=(128,2*R))
    y=rng.normal(size=(128,4))
    a=x.T@x+np.eye(2*R)
    b=x.T@y
    w=solve(a,b)
    c=x.T@x/len(x)
    z,eta=trust(a,b,c,w,radius=1.)
    np.testing.assert_allclose(z,w,atol=1.e-10)
    assert eta==0.


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--out',type=Path,default=OUT)
    args=p.parse_args()
    counterexample()
    lock=check_tables(args.out)
    compare(args.root,lock,args.out)
