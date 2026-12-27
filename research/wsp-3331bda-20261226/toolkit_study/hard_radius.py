"""Certify BF16 storage error without a floating-point tolerance. No model calls."""
import numpy as np
from math import isqrt
DEN=1<<20

def decode(bits):
    assert bits.dtype==np.uint16
    return (bits.astype('<u4')<<16).view('<f4').astype('d')

def encode(x):
    """Round fp64 -> fp32 -> bf16. Nonfinite writes are forbidden."""
    v=np.ascontiguousarray(x,dtype='<f4')
    assert np.isfinite(v).all()
    w=v.view('<u4')
    q=((w+np.uint32(32767)+((w>>16)&1))>>16).astype('<u2')
    assert not np.any((q&0x7f80)==0x7f80)
    return q

def parts(x):
    assert x.dtype==np.uint16 and x.size<1<<33
    w=x.ravel().astype('i4')
    b=(w>>7)&255
    assert (b!=255).all()
    m=((w&127)+128*(b!=0))*(1-2*(w>>15))
    # All BF16 values are integers times 2**-133. No hidden bit on subnormals.
    return m,np.maximum(b,1)-1

def product(a,b):
    x,e=a;y,f=b
    # Bin sums use binary64 but all factors and every possible partial sum are
    # integers of magnitude below 2**49. Accumulation is exact for this bound.
    hist=np.bincount(e+f,weights=(x*y))
    return sum(int(w)<<j for j,w in enumerate(hist))

def squared(base,trial):
    assert base.shape==trial.shape
    u,v=parts(base),parts(trial)
    b=product(u,u)
    s=b+product(v,v)-2*product(u,v)
    assert s>=0 and b>0
    return s,b

def f32_squared(x):
    """Exact squared norm in units 2**-298. Split mantissas into 12-bit digits."""
    assert x.dtype==np.float32 and x.size<1<<28
    w=x.ravel().view('<u4')
    e=((w>>23)&255).astype('i4')
    assert (e!=255).all()
    m=(w&0x7fffff).astype('i4')+(1<<23)*(e!=0)
    h=np.maximum(e,1)-1
    a=(m&4095,h)
    b=(m>>12,h)
    return product(a,a)+(product(a,b)<<13)+(product(b,b)<<24)

def certify(base,direction,radius,den=DEN):
    assert den>0 and (den&(den-1))==0
    assert direction.dtype==np.float32 and base.dtype==np.uint16 and direction.shape==base.shape
    x=decode(base)
    d=direction.astype('d')
    mag=float(np.sqrt(np.einsum('i,i->',d.ravel(),d.ravel())))
    assert np.isfinite(d).all() and 0<mag and radius>0
    # Check the requested binary64 radius AND the exact relative budget.
    exact=f32_squared(direction)
    p,q=radius.as_integer_ratio()
    a=parts(base)
    parent=product(a,a)
    del a
    limit=min(den,isqrt(((p*p*den*den)<<298)//(q*q*exact)),
                    isqrt(((parent*den*den)<<32)//(2500*exact)))
    def words(k):
        return encode(x+d*(k/den))
    def test(k):
        err=(decode(words(k))-x).ravel()
        return 2500*np.dot(err,err)<=reference
    reference=np.dot(x.ravel(),x.ravel())
    lo,hi=0,limit+1
    searches=0
    while hi-lo>1:
        searches+=1
        mid=(lo+hi)//2
        if test(mid):lo=mid
        else:hi=mid
    final=words(lo)
    s,b=squared(base,final)
    assert 2500*s<=b
    m=hi if hi<=limit else None
    next_s=None
    if m is not None:
        next_s,bb=squared(base,words(m))
        assert b==bb and 2500*next_s>b
    return final,dict(numerator=lo,denominator=den,ceiling=limit,relative_norm=(s/b)**.5,
                      base_squared=b,raw_squared=exact,delta_squared=s,following_squared=next_s,searches=searches)
