"""Exact projected-residual and strict rounding-cell bounds; no optimizer."""
from fractions import Fraction
import math
import numpy as np

def f(x):return Fraction.from_float(float(x))
def rational(x):return Fraction(int(x['numerator']),int(x['denominator']))
def norm2(x):return sum(f(v)**2 for v in np.asarray(x).flat)

def sqrt_interval(x,bits=192):
    assert x>=0
    m=math.isqrt((x.numerator<<(2*bits))//x.denominator)
    low=Fraction(m,1<<bits)
    high=low if low*low==x else Fraction(m+1,1<<bits)
    assert low*low<=x<=high*high
    return low,high

def distance_bound(scalars,R,eta,gram_norm2,N_norm2):
    R=f(R);eta=f(eta)
    assert R>0 and eta>0 and gram_norm2>0
    assert eta*eta*gram_norm2<=1
    assert N_norm2>=4*R*R*gram_norm2
    lower_gamma,_=sqrt_interval(gram_norm2)
    assert lower_gamma>0
    q=2/(2+eta*lower_gamma)
    d2=rational(scalars['exact_D_norm2'])
    g2=rational(scalars['exact_gradient_norm2'])
    multiplier=rational(scalars['lambda'])
    B=rational(scalars['bound'])
    dot=B-multiplier*R*R/2-g2/(2*multiplier)
    assert d2<=R*R
    u2=d2-2*eta*dot+eta*eta*g2
    du=d2-eta*dot
    if u2<=R*R:
        residual2=eta*eta*g2
        outside=False
    else:
        lo,hi=sqrt_interval(u2)
        denominator=hi if du>=0 else lo
        assert denominator>0
        residual2=d2+R*R-2*R*du/denominator
        outside=True
    assert residual2>=0 and 0<q<1
    return {'distance2_upper':residual2/(1-q)**2,'projection_residual2_upper':residual2,
            'q_upper':q,'ideal_projection_outside':outside,'exact_D_gradient_inner_product':dot,
            'gamma_lower':lower_gamma,'sqrt_fractional_bits':192}

def rounding_cells(W,D,edited,rows,R,distance2):
    R=f(R);unit=Fraction(1,1<<53);sub=Fraction(1,1<<1074)
    E1=unit*R+sub
    passed=True;minimum=None;worst=None;unsupported=[]
    for a,row in enumerate(rows):
        for j in range(W.shape[1]):
            v=np.float32(edited[row,j])
            prev=np.nextafter(v,np.float32(-np.inf));after=np.nextafter(v,np.float32(np.inf))
            if not np.isfinite(prev) or not np.isfinite(after):
                unsupported.append([row,j]);passed=False;continue
            lo=(f(prev)+f(v))/2;hi=(f(after)+f(v))/2
            if v==0:
                if np.signbit(v):hi=Fraction(0)
                else:lo=Fraction(0)
            center=f(W[row,j])+f(D[a,j])
            assert abs(f(W[row,j]))+R+E1<Fraction(1<<1023)
            E2=unit*(abs(f(W[row,j]))+R+E1)+sub
            margin=min(center-lo,hi-center)-E1-E2
            if minimum is None or margin<minimum:minimum=margin;worst=[row,j]
            passed=bool(passed and margin>0 and distance2<margin*margin)
    return {'all_editable_cells_proved':passed,'minimum_margin_after_two_F64_roundings':minimum,
            'worst_coordinate':worst,'unsupported_neighbor_coordinates':unsupported,
            'rounding':'strict IEEE binary64 round + add, then binary32 round-to-nearest',
            'tie_cases_accepted':False,'signed_zero_sign_preserved':True}
