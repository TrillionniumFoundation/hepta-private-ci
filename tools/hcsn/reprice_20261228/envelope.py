"""Post-hoc sign check for the same hidden state. No replay or policy selection."""
from fractions import Fraction as F


def line(x,w):
    terms = [F(float(k))*F(float(v)) for k,v in zip(x,w,strict=True)]
    if max(v.denominator for v in terms)>2**90 or sum(map(abs,terms))>=2**15:
        raise ValueError("range")
    return sum(terms),sum(map(abs,terms))


def enclosure(z,total,n):
    bound = F(n,2**24-n)*total
    if total>=2**16 or max(z.denominator,total.denominator)>2**120:
        raise ValueError("fixed observation range")
    return dict(exact=str(z),approx=float(z),sum_abs=float(total),bound=float(bound),
                uncertain=abs(z)<=bound,exact_positive=z>0)


def replay(x,w,original,delta):
    # x includes the constant 1. Before final rounding, input products are exact dyadics.
    candidate,scale = line(x,w)
    act,sa = line(x,original[1])
    pred,sp = line(x,original[2])
    a,b = (F(float(d)) for d in delta)
    if max(a.denominator,b.denominator)>2**25 or max(abs(a),abs(b))>1:
        raise ValueError("gain")
    return dict(physical=enclosure(candidate,scale,len(x)+1),
                external=enclosure(act+a*(pred-F(1,2))+b,sa+abs(a)*(sp+F(1,2))+abs(b),len(x)+6))
