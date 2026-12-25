"""Rational proof on frozen PRICE inputs. No exports of activations or individual parameters."""
from gate import setup, Path, np, softmax, sys, json
from fractions import Fraction as F
from math import isqrt

Q=1<<22
R1=F(4901,100000)
R=F(2083,1000000)
TOL=F(1,100000)
TUBE=F(1,96)
def vector(x):
    assert np.isfinite(x).all() and np.max(abs(x))<=64
    # x is a stored binary64, multiplying by a power of two and flooring is exact.
    return np.floor(x*Q).astype('i8')
def length(x):
    # Every coordinate of x is an integer in Q units here.
    # Python integers for sum of squares to avoid overflow.
    return F(1+isqrt(sum(int(v)**2 for v in x)),Q)
def compute(x,p):
    # Weighted mean in the shifted integer coordinates. All coefficients are rounded down.
    h=np.array([(a*Q).__floor__() for a in p],'i8')
    assert len(h)==len(x)==7 and sum(map(abs,h))<9*Q
    assert int(np.max(abs(x)))<=64*Q and 9*Q*Q*64<2**63
    return (h@x)//Q
def mean(x,p):
    z=compute(x,p)
    # In each coordinate 7*64 coefficient errors, plus one data and one final error.
    # After subtracting a feature use one more unit. sqrt(768)<28.
    eps=F(28*451,Q)
    return length(z)+eps,[length(v-z)+eps for v in x]
def direction(x,p):
    # Signed coefficients. Sum abs(q_j) <= 8, no centering required as sum q_j = 0.
    z=compute(x,p)
    return length(z)+F(28*457,Q)

def prove(c):
    a=c.a
    assert float(R1)>a.r1 and float(R)>a.r3
    p=softmax(a.zp,axis=1)
    H,Z,S=map(vector,(a.H,a.Z,a.S))
    n=length(vector(a.w[:4]))+F(2,Q)
    assert n<F(61,10000)
    arms=(([-4,-4,-2,0,2,4,4],8),([0,0,1,1,1,0,0],1))
    hi=[0]*2
    maxerr=maxshift=0
    for i in range(len(H)):
        ps=[F(float(t)) for t in p[i]]
        assert min(ps)>0
        row=[v/sum(ps) for v in ps]
        _,h=mean(H[i],row)
        z0,z=mean(Z[i],row)
        _,s=mean(S[i],row)
        # Lipschitz constants of GELU and its derivative are bounded by 5/4 and 4/5.
        err=[TOL+(n+R)*R1*(F(5,4)*t+F(4,5)*z0*u) for t,u in zip(z,s)]
        shift=[v+R*t for t,v in zip(h,err)]
        maxerr=max(maxerr,max(err))
        maxshift=max(maxshift,max(shift))
        # exp(s)<=1/(1-s) on 0<=s<1. Rational Taylor majorant.
        assert max(shift)<F(1,8)
        rem=[e+t*t/(2*(1-t)) for e,t in zip(err,shift)]
        den=1-sum(a*b for a,b in zip(row,err))
        assert den>0
        for k,(f,mag) in enumerate(arms):
            m=sum(a*b for a,b in zip(row,f))
            q=[a*(b-m) for a,b in zip(row,f)]
            assert sum(q)==0
            bound=(R*direction(H[i],q)+sum(abs(a)*b for a,b in zip(q,rem)))/den
            hi[k]=max(hi[k],bound)
    ceiling=lambda t: (-(int((-t*10**12).__floor__())))/1e12
    out=dict(inputs=len(H),radius1=float(R1),radius3=float(R),extra_logit_error=float(TOL),
        upper_error=ceiling(maxerr),upper_shift=ceiling(maxshift),max_direction=ceiling(hi[0]),
        max_center=ceiling(hi[1]),inside=bool(hi[0]<8*TUBE and hi[1]<TUBE))
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    _,c,_=setup(Path(sys.argv[1]))
    out=prove(c)
    print(json.dumps(out,indent=1,allow_nan=False))
    assert out['inside']
