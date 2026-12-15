"""Exact rational rank, crossing of compressed features, unit-cost receiver assumptions."""
from packed import *
from sympy.polys.matrices import DomainMatrix
from sympy import Matrix

def rank(x):
    # Lower via a prime. Upper checked by all integer row relations after exact elimination.
    p=1000003
    z=x.astype(np.int64).copy()
    rank=0
    for j in range(z.shape[1]):
        cand=np.flatnonzero(z[rank:,j])
        if not len(cand):continue
        u=rank+int(cand[0])
        z[[u,rank]]=z[[rank,u]]
        z[rank]=z[rank]*pow(int(z[rank,j]),-1,p)%p
        z[rank+1:]=(z[rank+1:]-z[rank+1:,j,None]*z[rank])%p
        rank+=1
    basis=DomainMatrix.from_Matrix(Matrix(x.tolist())).nullspace()
    ns=basis.to_Matrix()
    assert ns.cols==x.shape[1] and ns.rows+rank==x.shape[1]
    if ns.rows:
        assert rank_small(np.array(ns.tolist(),dtype=object),p)==ns.rows
        assert (np.array(ns.tolist(),dtype=object)@x.T==0).all()
    return rank

def rank_small(z,p):
    z=(z%p).astype(np.int64)
    n=0
    for j in range(z.shape[1]):
        idx=np.flatnonzero(z[n:,j])
        if not len(idx):continue
        i=n+idx[0]
        z[[n,i]]=z[[i,n]]
        z[n]=z[n]*pow(int(z[n,j]),-1,p)%p
        z[n+1:]=(z[n+1:]-z[n+1:,j,None]*z[n])%p
        n+=1
    return n

def audit(tau):
    x,y,s,q,t,ids=corpus(tau)
    # The Gram of the distinct rows has exactly the same row dependencies.
    uniq=np.unique(x,axis=0)
    truerank=rank(uniq@uniq.T)
    y6=target(np.arange(6))
    sig=y6[:,[1,2,4]]-y6[:,[0,0,3]]
    assert rank(sig[1:].astype(int)-sig[:1].astype(int))==3
    z=json.loads((D/'packed.json').read_bytes())
    stats={}
    for k in [10,20,30,40,513]:
        idx=z['columns'][:k] if k<513 else list(range(513))
        a=x[:,idx]
        b=q[:,idx]
        seen={r.tobytes() for r in a}
        mask=np.array([r.tobytes() not in seen for r in b])
        matrix=np.rint(UNIT*np.linalg.solve(a.T@a+LAM*np.eye(k),a.T@y)).astype(np.int64)
        msg=decide(b@matrix)
        result=rate(msg,t,ids)
        previous=z['controls']['selected'+str(k) if k<513 else 'all513']
        for key in result:assert result[key]==previous[key]
        # Test oracle over compressed observation, without teacher-side information.
        table=np.asarray(read('intent/evidence/table.json'))
        _,label=np.unique(b,axis=0,return_inverse=True)
        max_count=0
        best=0
        for g in np.unique(label):
            rows=label==g
            max_count+=int(max(np.bincount(t[rows])))
            best+=int(table[ids[rows],0,:,1].sum(0).max())
        stats[k]=dict(observed=int(sum(~mask)),unseen=int(sum(mask)),
            unique_test=len(np.unique(b,axis=0)),unique_train=len(seen),
            upper_both=max_count,upper_clean=best,novel=rate(msg[mask],t[mask],ids[mask]))
    return dict(distinct=len(uniq),rank=truerank,min_dimension=3*truerank,
                residual=14*10,methods=stats)

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
