"""Exact lower bounds by modular elimination and upper bounds by missing columns."""
from data import *

P=1000003


def reduce(matrix,columns):
    m=matrix.astype(np.int64)%P
    r=0
    for j in range(columns):
        idx=np.flatnonzero(m[r:,j])
        if not len(idx):continue
        z=r+idx[0]
        m[[r,z]]=m[[z,r]]
        m[r]=(m[r]*pow(int(m[r,j]),-1,P))%P
        value=m[:,j].copy()
        value[r]=0
        m=(m-value[:,None]*m[r])%P
        r+=1
    return m,r


def part(rows):
    a=X[rows].astype(np.int64)
    t=Y[rows].astype(np.int64)
    g=a.T@a+4*np.eye(62,dtype=np.int64)
    b=a.T@t
    m,r=reduce(np.column_stack([g,b]),62)
    assert r==62 and np.array_equal(m[:,:62],np.eye(62))
    assert not ((g@m[:,62:]-b)%P).any()
    return m[:,62:],int((b[-1,:]>0).sum()),g,b


def study():
    assert all(P%q for q in range(2,1001))
    result=[]
    for f,groups,_ in folds():
        a,b=map(part,groups)
        both=np.column_stack([a[0],b[0]])
        low=[reduce(q,q.shape[1])[1] for q in (a[0],b[0],both)]
        high=[a[1],b[1],a[1]+b[1]]
        exact=low.copy()
        if low!=high:
            # When the label bound is loose, verify the missing upper
            # bound by rational elimination on the corresponding matrix.
            from sympy import Matrix
            u,v=[Matrix(g.tolist()).inv()*Matrix(t.tolist()) for _,_,g,t in [a,b]]
            for i,m in enumerate((u,v,u.row_join(v))):
                if low[i]!=high[i]:
                    # Modular rank gives a minor. Compute rank over Q
                    # independently via a common integer denominator.
                    from sympy.polys.matrices import DomainMatrix
                    exact[i]=DomainMatrix.from_Matrix(m).rank()
        assert all(x<=z<=y for x,z,y in zip(low,exact,high))
        result.append(dict(fold=f,modulo=low,active_columns=high,exact=exact,
                           intersection=exact[0]+exact[1]-exact[2]))
    return json.dumps(dict(prime=P,folds=result),indent=2,sort_keys=True)+'\n'


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    text=study()
    path=HERE/'rank.json'
    if '--write' in sys.argv:path.write_text(text)
    else:assert path.read_text()==text
    print('checked exact shared rank on 20 full outer-training folds')
