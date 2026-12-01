"""Outward interval arithmetic, including explicit normal-CDF Taylor remainders."""
import json
from decimal import Decimal
from math import factorial, nextafter
from mpmath import iv
from scipy.optimize import brentq
from native import inverse, loss

iv.dps=55
nterm=100
I=iv.mpf
ONE=I(1)
RATE=I('.08')
Q=I('.09')
P=I('61.68')
C=I('6.39')
A=C/Q
B=I('67.44151539060368')
R=I('.6')*B
SQRT2PI=iv.sqrt(2*iv.pi)
coef=[(-1)**k*ONE/(factorial(k)*(2*k+1)) for k in range(nterm+1)]

def numeric_bounds(x):
    return [nextafter(float(x.a),float('-inf')),nextafter(float(x.b),float('inf'))]

def phi_point(z):
    """Integrate the Gaussian Taylor polynomial at a point interval."""
    assert abs(z)<6
    y=z*z/2
    poly=coef[-1]
    for coefficient in reversed(coef[:-1]):
        poly=coefficient+y*poly
    value=ONE/2+z*poly/SQRT2PI
    # Integral Taylor theorem, since every derivative of exp(-y) has |.|<=1 for y>=0.
    error=abs(z)*y**(nterm+1)/(factorial(nterm+1)*(2*nterm+3)*SQRT2PI)
    return value+I([-error.b,error.b])

def normal(z):
    return I([phi_point(z.a).a,phi_point(z.b).b])

def interval_parts(t,u,w):
    v=iv.sqrt(w*w+2*Q)
    root=iv.sqrt(t)
    f=normal((-u-w*t)/root)+iv.exp(-2*u*w)*normal((-u+w*t)/root)
    g=iv.exp((v-w)*u)*normal((-u-v*t)/root)+iv.exp((-v-w)*u)*normal((-u+v*t)/root)
    return iv.exp(-Q*t)*(P-A)*f+(A-R)*g

def tax(w,sigma):
    # The transformed Laplace integrals use remaining maturity one.
    h=iv.sqrt(w*w+2*RATE)
    eta=(h-w)/sigma
    def integral(s):
        z=iv.sqrt(w*w+2*s)
        common=iv.exp(RATE-s)*normal(-h)
        return sigma*((normal(-z)-common)*(h+z)/(2*(RATE-s))+(normal(z)-common)/(h+z))
    cash=A+iv.exp(-Q)*(P-A)-P
    equity_integral=B*(sigma*sigma*(eta+1)/2+sigma*w)+cash/eta
    equity_integral-=iv.exp(-Q)*(P-A)*integral(I(0))
    equity_integral+=(R-A)*integral(Q)
    return 1-eta*equity_integral/C

def noise_bound():
    t1,t2=I('.35'),I(1)
    center=[interval_parts(t,I('.75'),I('.14')) for t in (t1,t2)]
    noise=P/10000
    ends=[]
    for sign in [-1,1]:
        y1=center[0]+sign*noise
        y2=center[1]-sign*noise
        f1=loss(.35,.75,.14)+sign*61.68/10000
        f2=loss(1.,.75,.14)-sign*61.68/10000
        _,guess=inverse(.35,f1,1.,f2)
        ws=[format(guess+d,'.13f') for d in [-2e-7,2e-7]]
        margin=[]
        diff=[]
        for point in ws:
            w=I(point)
            est=brentq(lambda u:loss(.35,u,float(point))-f1,.2,1.4,xtol=1e-14)
            low=I(format(est-1e-10,'.14f'))
            high=I(format(est+1e-10,'.14f'))
            assert interval_parts(t1,low,w)>y1 and interval_parts(t1,high,w)<y1
            margin+=numeric_bounds(I([low.a,high.b]))
            diff.append(interval_parts(t2,I([low.a,high.b]),w)-y2)
        assert diff[0]>I(0) and diff[1]<I(0)
        ends.append(dict(sign_of_first_quote_error=sign,margin=[min(margin),max(margin)],drift=ws))
    return dict(per_quote_absolute_error=.006168,nominal=[.75,.14],opposite_corner_enclosures=ends,
        margin_enclosure=[min(e['margin'][0] for e in ends),max(e['margin'][1] for e in ends)],
        drift_enclosure=[min(float(e['drift'][0]) for e in ends),max(float(e['drift'][1]) for e in ends)])

def check():
    hull=[]
    for k in range(120):
        lo=Decimal('.08')+Decimal(k)/1000
        hi=lo+Decimal('.001')
        v=tax(I([str(lo),str(hi)]),I('.23'))
        assert v>I(0) and v<I(1),numeric_bounds(v)
        hull.append(numeric_bounds(v))
    # Choose the first physical state as an exact finite decimal, not a numerically fitted root.
    u1,w1=I('.45368295075'),I(-3)
    t1,t2=I('.35'),I(1)
    y1=interval_parts(t1,u1,w1)
    y2=interval_parts(t2,u1,w1)
    ref=loss(.35,.45368295075,-3)
    endpoints=['-2.44455','-2.44453']
    differences=[]
    ux=[]
    for point in endpoints:
        w=I(point)
        guess=brentq(lambda u:loss(.35,u,float(point))-ref,.1,1.,xtol=1e-14)
        low=I(format(guess-1e-10,'.14f'))
        high=I(format(guess+1e-10,'.14f'))
        assert interval_parts(t1,low,w)>y1 and interval_parts(t1,high,w)<y1
        box=I([low.a,high.b])
        ux.append(numeric_bounds(box))
        diff=interval_parts(t2,box,w)-y2
        differences.append(diff)
    assert differences[0]>I(0) and differences[1]<I(0)
    tx1=tax(w1,I('.10'))
    tx2=tax(I(endpoints),I('.10'))
    for o in (tx1,tx2):
        assert o>I(0) and o<I(1)
    return dict(quote_error_propagation=noise_bound(),positive_drift_compact=dict(w=[.08,.20],sigma=.23,boxes=120,
        tax_enclosure=[min(v[0] for v in hull),max(v[1] for v in hull)]),
        noninjectivity=dict(t=[.35,1.],u1='.45368295075',w1=-3.,first_loss=numeric_bounds(y1),
        second_loss=numeric_bounds(y2),tax1=numeric_bounds(tx1),second_drift_bracket=endpoints,
        lower_upper_endpoint_implied_margin_bounds=ux,endpoint_second_quote_minus_target=[numeric_bounds(v) for v in differences],
        tax_entire_second_bracket=numeric_bounds(tx2)),precision_decimal_digits=iv.dps,normal_taylor_degree=nterm)

if __name__=='__main__':
    print(json.dumps(check(),indent=2))
