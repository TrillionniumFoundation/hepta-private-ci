"""Small independent checks, including a counterexample with rational ground truth."""
from fractions import Fraction
from channel import moments,select
from quant import local,bounded
from learn import *

def reversed_order():
    codes=(0,0,3,4,5,6)
    x=csr_matrix(np.array([[1,c//4,(c//2)%2] for c in codes],float))
    y=np.eye(2)[[c%2 for c in codes]]
    g,c=stats(x,y);a=factor(plus(g,2));w=apply(a,c)
    found=np.asarray([solve_gate(x,y,x[:,i].toarray().ravel()>0,g,c,a,w)[3:5] for i in (1,2)])
    rates=[[Fraction(515149,8155323),Fraction(76312,1200717)],
           [Fraction(1026239,16310646),Fraction(232600,3644487)]]
    assert rates[0][0]>rates[1][0] and rates[0][1]<rates[1][1]
    assert np.max(abs(np.asarray(rates,float)-found))<1e-12

def test_shards(seed):
    rng=np.random.default_rng(seed)
    x=csr_matrix(rng.integers(0,2,(37,7)).astype(float))
    t=rng.integers(0,K-1,len(x.toarray()))
    y=np.eye(K)[t]
    g,c=stats(x,y);w=apply(factor(plus(g,2)),c)
    err=y-x@w
    bits=x.toarray()>0
    full=score(x,err,bits,g)
    l=np.linalg.cholesky(plus(g,32))
    parts=np.array_split(rng.permutation(len(t)),3)
    local_a=[local(x[r],err[r],bits[r]) for r in parts]
    q=[moments(x[r],err[r],bits[r],l) for r in parts]
    for k in (0,2,7):
        assert select(q,k)[0]==full.argmax()
    assert bounded(local_a,g)[0]==full.argmax()

def corner_cases():
    z=np.zeros((4,3,K));z[0,0,0]=1;z[1,0,0]=1
    g=np.eye(3)
    assert bounded([z,z,z],g)[0]==0
    assert bounded([z,-z,0*z],g)[0]==0
    assert select([z,-z,0*z],1)[0]==0
    # Unit masses can cancel on selected candidates.
    a=z.copy();a[0]*=-1
    assert select([z,a,0*z],0)[0]==1
    assert bounded([z,a,0*z],g)[0]==1

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    reversed_order()
    for seed in range(48):test_shards(seed)
    corner_cases()
    print('PASS 48 partition trials, ranking reversal, ties, zero columns and cancellation')
