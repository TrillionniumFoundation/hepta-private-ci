"""Exact integer rounding and rational error envelopes for the NDU baseline."""
from fractions import Fraction as F

def multiply(a,b,scale):
    product=a*b; q,r=divmod(abs(product),scale)
    q+=int(2*r>scale or (2*r==scale and q%2==1))
    return -q if product<0 else q

def compare_path(instants,discounts,terminal,lower,upper,scale):
    assert len(instants)==len(discounts) and 1<=len(instants)<=512
    assert lower<upper and lower<=terminal<=upper
    assert all(lower<=c<=upper for c in instants)
    assert all(0<=d<=scale for d in discounts)
    raw=terminal; real=F(terminal,scale); envelope=F(0)
    records=[]; projections=0
    for c,d in reversed(list(zip(instants,discounts))):
        unprojected=c+multiply(d,raw,scale)
        next_raw=max(lower,min(upper,unprojected)); projections+=unprojected!=next_raw
        real=max(F(lower,scale),min(F(upper,scale),F(c,scale)+F(d,scale)*real))
        envelope=F(d,scale)*envelope+F(1,2*scale)
        error=abs(F(next_raw,scale)-real)
        assert error<=envelope and envelope<=F(len(records)+1,2*scale)
        records.append((next_raw,real,envelope,error)); raw=next_raw
    return {"raw":raw,"real":real,"envelope":envelope,"error":records[-1][3],
            "values":[r[0] for r in reversed(records)]+[terminal],"projections":projections}
