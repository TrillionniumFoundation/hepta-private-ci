"""Exact toy examples, directional derivative, conditioning and selection priorities."""
from fit import *

def check():
    Y=np.array([0,2,6,3,1,0])
    z=np.array([[0.,2.,2.,1.,-1.,3.,-5.],
                [3.,-2.,4.,-1.,1.,1.,-1.],
                [0.,0.,0.,0.,0.,0.,0.],
                [2.,0.,2.,-1.,0.,1.,0.],
                [2.,-1.,0.,1.,1.,1.,0.],
                [1.,-1.,-1.,0.,0.,0.,0.]])
    for name,rows in SETS.items():
        r=projection(z,Y,rows)
        out=z.copy()
        out[:,rows]+=r
        gaps=correction_hinge(out,Y,rows)
        assert gaps.max()<1.e-12
        if name=='all':
            assert np.max(np.abs(r.sum(1)))<1.e-12
            for i,label in enumerate(Y):
                for k in range(7):
                    if k!=label and r[i,k]!=0:
                        assert r[i,k]<0 and abs(gaps[i,k])<1.e-12
        else:
            assert np.array_equal(r.ravel(),[-2.,0.,-1.,4.,-3.,0.])
    rng=np.random.default_rng(511)
    X=rng.normal(size=(43,11))
    B=rng.normal(size=(11,7))
    A=X.T@X+3.e-6*np.eye(11)
    expected=np.linalg.solve(A,B)
    actual,info=fitting(A,B,'cg')
    np.testing.assert_allclose(expected,actual,rtol=1.e-8,atol=1.e-10)
    X=rng.normal(size=(len(z),129))
    X[:,-1]=1.
    for name,rows in SETS.items():
        p=correction_hinge(z,Y,rows)
        ids=np.flatnonzero(p>0)
        gs=group_terms(ids,Y,rows,X,np.eye(129))
        q=(16.,p.ravel()[ids],gs)
        u=rng.normal(size=len(rows)*129)*.03
        f,g=objective(u,*q)
        D=np.zeros_like(z)
        D[:,rows]=X@u.reshape(len(rows),-1).T
        assert abs(f-.5*(16*(u@u)+np.square(np.maximum(0.,correction_hinge(z+D,Y,rows).ravel()[ids])).sum()))<1.e-7
        for i in range(12):
            e=rng.normal(size=len(u))*1.e-7
            diff=objective(u+e,*q)[0]-objective(u-e,*q)[0]
            assert np.isclose(diff,2*e@g,atol=1.e-10,rtol=1.e-6)
    def stat(n,o):return dict(new=dict(correct=n,slots=10-n),old=dict(slots=o))
    choices=[dict(id=0,dev=stat(10,1),change=1.),dict(id=1,dev=stat(9,0),change=2.)]
    assert choose(choices,stat(9,0))==dict(open=0,guard=1,deploy=-1)
    assert choose(choices,stat(8,0))==dict(open=0,guard=1,deploy=1)
    print('verified projection KKT conditions, PCG, hinge objective directional derivatives and selection')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    check()
