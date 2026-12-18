"""Small independent exhaustive checks. Run with python3 -B test_gates.py."""
from cubes import *
from replay import ceiling,validate
from support import hull,projector,check


def small_cube(n=8):
    z=np.arange(2**n,dtype='u8')
    return inputs(((z[:,None]&BITS)>0).astype(float))

def test_schur():
    rng=np.random.default_rng(7323)
    for fractional in (False,True):
        H=rng.integers(0,5,size=(23,14)).astype(float)
        if fractional:H/=7.
        H[:,13]=H[:,0]
        y=rng.normal(size=(23,7))
        C=np.eye(14)
        empty=(np.empty((14,0)),np.empty((0,7)))
        A,B=select(*empty,C,H,y,7)
        kept=[]
        for i in range(7):
            def brute(j):
                h=H[:,kept+[j]]
                # Solve explicitly augmented ridge least squares, independent of Cholesky code.
                X=np.vstack([h,np.eye(i+1)])
                Y=np.vstack([y,np.zeros((i+1,7))])
                v=np.linalg.lstsq(X,Y,rcond=None)[0]
                return np.linalg.norm(X@v-Y)**2
            kept.append(min([j for j in range(13) if j not in kept],key=brute))
            assert np.argmax(A[:,i])==kept[i]
        assert np.allclose(H@A@B,H[:,kept]@read(H[:,kept],y,1.))

def test_exact():
    u=small_cube()
    for n in (1,23,127,255,256):
        rng=np.random.default_rng(6711+n)
        old=np.r_[rng.choice(len(u),size=n,replace=False),0,0]
        tree=Cover(u[old])
        previous=np.ones(len(u),bool)
        def fake(width):
            return q24((rng.normal(size=(62,width))/4,rng.normal(size=(62+width,4))/8))
        g,h=fake(48),fake(96)
        prior=qscore(u,g)
        teacher=qscore(u,h)
        for k in (1,5,16,64,'exact'):
            leaves,nodes=tree.expand(k)
            a=neural_match(u,literal(leaves))
            assert np.array_equal(a,tree.route(u,nodes))
            assert a[old].all() and (a<=previous).all()
            actual=gated(u,g,~a)+gated(u,h,a)
            assert np.array_equal(actual,np.where(a[:,None],prior,teacher))
            previous=a
        assert np.array_equal(a,np.isin(np.arange(len(u)),old))
        r=point_repair(u,old,prior,teacher)
        assert r['units']==2*len(np.unique(old))

def test_conflicts():
    x=small_cube()
    # Deliberate old overlap, new conflicting labels and copy multiplicity.
    rows=np.r_[np.arange(100),5,5,7,105,105,105,106,106,107]
    y=np.r_[np.zeros(100,int),1,0,1,0,2,2,1,1,2]
    old=np.arange(100)
    new=np.arange(100,len(rows))
    x=x[rows]
    base=(np.zeros((62,48)),np.zeros((110,3)))
    t=np.eye(3)[y]
    upper=ceiling(x,y,base,old,new)
    assert upper['upper']==6 and upper['shared_hits']==1 and upper['novel_hits']==5
    for name in ('multi','full','point'):
        m=grow(x[old],x[new],t[new],base,name)
        validate(x[old],base,m)
        pred=score(x[new],m).argmax(1)
        assert sum(pred==y[new])<=6
        if name=='point':assert sum(pred==y[new])==6
    C=hull(x[old],x[new],y[new])
    assert (x[old]@C<=0).all()
    for name in ('hull','warm1','cold4'):
        m=projector(x[old],x[new],t[new],base,name)
        z=q24(m,x[old])
        check(z,q24(base),x[old])
        assert (qscore(x[old],z)==0).all()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    test_schur()
    test_exact()
    test_conflicts()
    print('PASS: exhaustive cube, explicit least squares, conflicts and Q24 invariants')
