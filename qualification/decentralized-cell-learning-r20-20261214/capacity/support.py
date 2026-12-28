"""Rational support inequalities on the exact stored QR constants, with rounding slack."""
from codes import np,Path,sys,json,WIDTH
from core import Tiny,ALL,device_math
from fractions import Fraction as F
from sympy import Matrix
from sympy.polys.matrices import DomainMatrix
GAIN=2**-10
DELTA=1<<(WIDTH-1)

def rational(a):
    return np.vectorize(lambda x:F(float(x)),otypes=[object])(a)

def gram(kept):
    unit=max(F(float(x)).denominator for x in kept.ravel())
    w=rational(kept)
    scale=len(w)*unit
    center=w.sum(0)/len(w)
    x=np.vectorize(int,otypes=[object])(scale*(w-center))
    assert np.array_equal(x,scale*(w-center))
    z=x.T@x
    adj,d=DomainMatrix.from_Matrix(Matrix(z.tolist())).inv_den()
    q=np.vectorize(int,otypes=[object])(adj.to_Matrix().tolist())
    assert np.array_equal(z@q,int(d)*np.eye(32,dtype=object))
    coefficients=(x@q)*F(scale,int(d))
    return center,coefficients

def prep(model):
    g,n,truth,base=device_math(model)
    kept=np.delete(model.embedding,ALL,0)
    mid=kept.mean(0).astype('<f4').astype(float)
    return g,n,truth,base,kept,mid

def proof(model):
    gg,nn,t,b,kept,mid=prep(model)
    mu,u=gram(kept)
    g,n,truth,base,ref=map(rational,[gg,nn,t,b,mid])
    # Each coefficient vector has infinity norm at most 1. Error envelope for
    # computation of the ideal affine map + one cast to binary32.
    a=F(GAIN)
    unit=F(1,2**24)
    inner=F(32,2**53-32)
    eps=unit+inner*(1+unit)
    bound=abs(ref)+a*(abs(base).max(axis=1)+abs(n).sum(1))
    err=bound*eps+F(1,2**140)
    assert max(bound)<1 and max(abs(base).ravel())<100
    # Barycentric coefficient lower bound for each possible column.
    origin=u@(ref-mu)+F(1,len(kept))
    slope=(u@base).min(1)
    radius=abs(u@n).sum(1)
    pad=abs(u)@err
    minimum=min(np.minimum(origin,origin+a*(slope-radius)-pad))
    # Evaluate all coordinates of both orthogonal blocks.
    def readback(basis,target,offset):
        nominal=abs(basis.T@base-target).max(1)+abs(basis.T@n-offset).sum(1)
        nominal+=abs(basis.T)@(err/a)
        # Product and sum in double, exact binary32 operands when subtracting.
        # Allow credit for neither cancellation nor sparsity.
        mag=abs(basis.T)@((bound+err+abs(ref))/a)
        return max(nominal+mag*F(96,2**53-96)+F(1,2**128))
    device=readback(g,truth,np.zeros((22,10),dtype=object))
    lexical=readback(n,np.zeros((10,14),dtype=object),np.eye(10,dtype=object))
    print(model.arm,float(minimum),float(device),float(lexical),float(lexical*DELTA),file=sys.stderr,flush=True)
    assert minimum>0 and device<F(1,4) and lexical*DELTA<F(1,2)
    def upper(x):return -((-x*10**12)//1)
    return dict(minimum_barycentric=int((minimum*10**12)//1),device_error=upper(device),
                lexical_error=upper(lexical),word_error=upper(lexical*DELTA),denominator=10**12,
                universal_bits=140*WIDTH)
if __name__=='__main__':
    print(json.dumps({a:proof(Tiny(Path(sys.argv[1]),a)) for a in ('parent','candidate')},indent=2,sort_keys=True))
