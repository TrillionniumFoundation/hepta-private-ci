"""External high precision and exact-rational tests of the enclosure arithmetic."""
from decimal import Decimal,localcontext
from fractions import Fraction as F
from itertools import product
from fluid_interval import I, Groups, LN2, np


def platform():
    tiny=np.nextafter(np.float64(0.),np.inf)
    if not (np.finfo(np.float64).nmant==52 and float(tiny).hex()=="0x0.0000000000001p-1022" and
            tiny+tiny==2*tiny and tiny+tiny>tiny and 1.+np.float64(2.)**-53==1.):
        raise ArithmeticError("binary64 mode")


def tested():
    platform()
    rng=np.random.default_rng(941873)
    x=np.r_[rng.uniform(-1.e6,1.e6,2000),0.,1.,-1.,np.nextafter(0.,1.)]
    y=rng.uniform(.5,2.,len(x))
    f,g=I(x),I(y)
    z=[f+g,f-g,f*g,f/g,f.sq()]
    for j,(a,b) in enumerate(zip(x,y)):
        s,t=F(float(a)),F(float(b))
        for outcome,answer in zip(z,(s+t,s-t,s*t,s/t,s*s),strict=True):
            if not F(float(outcome.l[j]))<=answer<=F(float(outcome.h[j])):
                raise ArithmeticError("rational enclosure")
    for groups in (1,2,5,199):
        tag=rng.integers(groups,size=len(x))
        tag[:groups]=np.arange(groups)
        k=Groups(tag)
        v=k.mean(I(x))
        for j in range(groups):
            terms=x[tag==j]
            actual=sum(F(float(a)) for a in terms)/len(terms)
            if not F(float(v.l[j]))<=actual<=F(float(v.h[j])):
                raise ArithmeticError("conditional sum")
    q=np.r_[1.,2.,.125,.99,np.nextafter(1.,0.),np.nextafter(1.,2.),np.finfo(float).tiny,
            np.nextafter(0.,1.),np.finfo(float).max,np.exp(rng.uniform(-550.,550.,1500))]
    h=I(q).sqrt()
    l=I(q).log()
    with localcontext() as ctx:
        ctx.prec=100
        for j,t in enumerate(q):
            a=Decimal.from_float(float(t))
            for op,expected in [(h,a.sqrt()),(l,a.ln())]:
                if not Decimal.from_float(float(op.l[j]))<=expected<=Decimal.from_float(float(op.h[j])):
                    raise ArithmeticError("transcendental")
    print("enclosure checks",len(x)*5,1+2+5+199,2*len(q),LN2.l,LN2.h)


if __name__=="__main__":
    tested()
