"""Conditional adversarial decision gap on each replayed teacher row."""
from .run import *
from .run import here,base

def inspect(path):
    cfg=json.loads((here/'SOURCE_MANIFEST.json').read_bytes())
    for p,h in cfg['files'].items():assert digest(base/p)==h,p
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    raw,y,g=data(path,cfg)
    Z=raw.reshape(len(raw),96)
    cell=Lean()
    m=Relay(cell)
    report=json.loads((here/'RESULT.json').read_bytes())
    checks=hashlib.sha256()
    result=dict(source=digest(here/'RESULT.json'),script=digest(Path(__file__)),protocol=digest(here/'WORST_PROTOCOL.md'),
                threshold=1.e-10,tests={})
    for fold,idx in enumerate(itertools.combinations(range(8),4)):
        mask=np.isin(g,idx)
        labels=y[mask]
        X,Q=standardized(Z[mask],Z[~mask])
        P=encode(X,labels)[1]
        X,Q=unit(X@P),unit(Q@P)
        C=unit(grouped(X,labels))
        gamma=.5/np.median(pdist(X,'cosine'))
        d=gamma*cdist(Q,C,'cosine')
        K=np.exp(-gamma*cdist(X,C,'cosine'))
        G=np.exp(-gamma*cdist(C,C,'cosine'))
        W=np.linalg.solve(K.T@K/N+.001*G,K.T@targets(cell,labels)/N)
        teacher=(np.exp(-d)@W).argmax(1)
        checks.update(teacher.astype('u1').tobytes())
        D=W.T[teacher,None,:]-W.T[None,:,:]
        plus=np.maximum(D,0)
        minus=np.minimum(D,0)
        for mode in ('range','scaled'):
            obs=x0+d/alpha
            e=x0+2*gamma/alpha
            if mode=='range':
                B=m.emit(obs,'pair')[0]
                zero=m.emit(np.array([e]),'pair')[0][0]
                decode=m.decode
            else:
                B=affine_emit(m,obs)[0]
                zero=m.B0+(m.B1-m.B0)*np.exp(-2*gamma)
                decode=m.normalized
            step=m.B1-zero
            z=(B-zero)/step
            for bits in (0,8,16,20):
                def receive(v):
                    u=np.clip(v,0.,1.)
                    if bits:
                        n=2**bits
                        u=(np.minimum(np.floor(n*u),n-1)+.5)/n
                    return decode(zero+step*u)
                for rad in (0.,3.8e-7,1.e-6,.001,.01):
                    L=receive(z-rad)
                    H=receive(z+rad)
                    assert np.all(L<=H+1.e-12)
                    gap=np.einsum('ijk,ik->ij',plus,L)+np.einsum('ijk,ik->ij',minus,H)
                    gap[np.arange(N),teacher]=np.inf
                    rival=gap.argmin(1)
                    margin=gap.min(1)
                    sign=np.sign(W.T[rival]-W.T[teacher])
                    witness=receive(z+sign*rad)@W
                    measured=witness[np.arange(N),teacher]-witness[np.arange(N),rival]
                    assert mx(measured-margin)<1.e-10
                    flips=witness.argmax(1)!=teacher
                    assert flips[margin>1.e-10].sum()==0 and flips[margin<-1.e-10].all()
                    test=f'{mode}_{bits}_{rad:g}'
                    obj=result['tests'].setdefault(test,dict(safe=0,witness=0,indeterminate=0,min_gap=1.e20,counts=[]))
                    obj['safe']+=int((margin>1.e-10).sum())
                    obj['witness']+=int((margin<-1.e-10).sum())
                    obj['indeterminate']+=int((np.abs(margin)<=1.e-10).sum())
                    obj['min_gap']=min(obj['min_gap'],float(margin.min()))
                    obj['counts'].append(int(flips.sum()))
        if fold%20==0:print(fold,flush=True)
    assert checks.hexdigest()==report['teacher']['winner_hash']
    for mode in ('range','scaled'):
        for bits in (0,8,16):
            assert result['tests'][f'{mode}_{bits}_0']['counts']==report['results'][f'norm_0_{bits}'][mode]['flips']
    return result

if __name__=='__main__':
    out=inspect(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(out,f,allow_nan=False,separators=(',',':'))
