"""Exact residual-form audit, without importing the optimizer or stop helper."""
from fractions import Fraction
import math
import numpy as np

def f(x):return Fraction.from_float(float(x))
def q(x):return Fraction(int(x['numerator']),int(x['denominator']))
def lift(array):
    shape=array.shape;pairs=[float(v).as_integer_ratio() for v in array.flat]
    exponent=max(den.bit_length()-1 for num,den in pairs)
    result=np.array([num*(1<<(exponent-(den.bit_length()-1))) for num,den in pairs],dtype=object).reshape(shape)
    return result,exponent

def sqrt_box(value):
    assert value>=0
    integer=math.isqrt((value.numerator<<384)//value.denominator)
    lo=Fraction(integer,1<<192);hi=lo if lo*lo==value else Fraction(integer+1,1<<192)
    assert lo*lo<=value<=hi*hi
    return lo,hi

def display_sqrt_upper(value):
    unused,hi=sqrt_box(value);out=float(hi)
    if f(out)<hi:out=math.nextafter(out,math.inf)
    assert f(out)**2>=value
    return out

def prepare(H,T):
    h,he=lift(H);t,te=lift(T);n=len(H)
    gg=h.T@h;nn=t.T@h
    gram2=sum(Fraction(int(v),n*(1<<(2*he)))**2 for v in gg.flat)
    norms=[sum(Fraction(int(v),n*(1<<(te+he)))**2 for v in row) for row in nn]
    return h,he,t,te,n,gram2,norms

def audit_state(bank,W,D,rows,R,eta,claimed):
    h,he,t,te,n,gram2,norms=bank;di,de=lift(D)
    width=D.shape[1];r=f(R);rate=f(eta);d=[[f(v) for v in row] for row in D]
    common=max(he+de,te)
    residual=(h@di.T)*(1<<(common-he-de))-t[:,list(rows)]*(1<<(common-te))
    numerator=residual.T@h
    g=[[Fraction(int(v),n*(1<<(common+he))) for v in row] for row in numerator]
    g2=sum(v*v for row in g for v in row);d2=sum(v*v for row in d for v in row)
    frozen=[i for i in range(t.shape[1]) if i not in rows]
    objective=Fraction(sum(int(v)**2 for v in residual.flat),2*n*(1<<(2*common)))
    objective+=Fraction(sum(int(v)**2 for v in t[:,frozen].flat),2*n*(1<<(2*te)))
    scalar=claimed['scalars'];multiplier=q(scalar['lambda']);assert multiplier>0
    assert g2==q(scalar['exact_gradient_norm2']) and d2==q(scalar['exact_D_norm2'])
    assert objective==q(scalar['exact_objective'])
    assert (r*(1-Fraction(1,1<<34)))**2<=d2<=r*r
    radial=multiplier*(r*r-d2)/2
    stationarity=sum((g[a][j]+multiplier*d[a][j])**2 for a in range(len(rows)) for j in range(width))/(2*multiplier)
    assert radial==q(scalar['radius_slack_term']) and stationarity==q(scalar['stationarity_term'])
    assert radial+stationarity==q(scalar['bound'])
    assert rate>0 and gram2>0 and rate*rate*gram2<=1
    assert sum(norms[i] for i in rows)>=4*r*r*gram2
    gamma_lo,unused=sqrt_box(gram2);contraction=2/(2+rate*gamma_lo)
    proposal=[[d[a][j]-rate*g[a][j] for j in range(width)] for a in range(len(rows))]
    proposal2=sum(v*v for row in proposal for v in row)
    inner=sum(d[a][j]*proposal[a][j] for a in range(len(rows)) for j in range(width))
    if proposal2<=r*r:residual2=rate*rate*g2
    else:
        lo,hi=sqrt_box(proposal2);denominator=hi if inner>=0 else lo
        assert denominator>0;residual2=d2+r*r-2*r*inner/denominator
    distance2=residual2/(1-contraction)**2
    assert distance2==q(claimed['distance']['distance2_upper'])
    assert contraction==q(claimed['distance']['q_upper'])
    edited=W.copy();edited[list(rows)]=(W[list(rows)].astype(np.float64)+D).astype(np.float32)
    error1=Fraction(1,1<<53)*r+Fraction(1,1<<1074)
    margins=[];passed=True
    for a,index in enumerate(rows):
        for j in range(width):
            word=edited[index,j];prev=np.nextafter(word,np.float32(-np.inf));nxt=np.nextafter(word,np.float32(np.inf))
            assert np.isfinite(prev) and np.isfinite(nxt)
            lo=(f(prev)+f(word))/2;hi=(f(word)+f(nxt))/2
            if word==0:
                if np.signbit(word):hi=Fraction(0)
                else:lo=Fraction(0)
            center=f(W[index,j])+d[a][j]
            assert abs(f(W[index,j]))+r+error1<Fraction(1<<1023)
            error2=Fraction(1,1<<53)*(abs(f(W[index,j]))+r+error1)+Fraction(1,1<<1074)
            margin=min(center-lo,hi-center)-error1-error2;margins.append(margin)
            passed=bool(passed and margin>0 and distance2<margin*margin)
    assert min(margins)==q(claimed['cells']['minimum_margin_after_two_F64_roundings'])
    assert passed==claimed['cells']['all_editable_cells_proved']==claimed['stop_proved']
    return {'objective':objective,'gap_upper':radial+stationarity,'distance2_upper':distance2,
            'minimum_margin':min(margins),'passed':passed,'edited':edited,
            'physical_norm2':sum((f(edited[i,j])-f(W[i,j]))**2 for i in rows for j in range(width))}
