"""Rational interval checks of the limiting coefficients and explicitly budgeted errors."""
from fractions import Fraction as F
import struct,sys,json,hashlib
from pathlib import Path

def check(x):
    if not x:raise ArithmeticError('invalid bound')

def exponential(x):
    x=F(x)
    if x<0:
        lo,hi=exponential(-x)
        return 1/hi,1/lo
    total=term=F(1)
    for k in range(1,81):
        term*=x/k
        total+=term
    return total,total+term*x/81/(1-x/82)

def bound(x,low,high):
    a,b=exponential(x)
    check(F(low)<a<=b<F(high))
    return F(low),F(high)

def run(path):
    lo,d=bound('-.75','.47236655','.47236656')
    a=d*d
    _,bl=bound('-.5','.60653065','.60653066')
    g=(d-lo*lo)/4
    delta=F(11,24)
    gain=(1-d)*delta
    check(gain>F('.2418'))
    check(d*F(7,48)+(1-lo)*delta<F('.311'))
    check((1-bl)*F(2,3)>F('.262')and
          (1-F('.60653065'))*F(2,3)+bl/6<F('.364'))
    check(a*F('.364')<F(1,6) and
          d*(F('.311')-F('.262')*(1-d)/4)<F(7,48))
    check(F('.2418')-F('.251')*F('.364')>F('.149')>d*F('.311'))
    clean=3*delta*(1-2*d)
    # Per-coordinate route-independent local perturbation of 1e-5 plus arithmetic budget.
    E=F('1e-5')+F('1e-13')
    ea=E/(1-bl)
    eb=(E+g*ea)/(1-d)
    noisy=clean-6*256*eb-F('1e-8')
    check(noisy>F('.03'))
    _,r=bound('-1.9','.149','.15')
    _,j=bound('.15','1.161','1.162')
    theta=3*(gain-g*F(2,3)/(1-a)-2*d*delta*(r+j-1))-F('1e-5')
    check(theta>F('.10'))
    cases=[]
    for k in range(2,33):
        lower=lo**(k-2)*(F('.2418')-F('.364')*(1-lo**(k-2))/4)
        upper=d**(k-1)*(F('.311')-F('.262')*(1-d**(k-1))/4)
        cases.append((float(lower),float(upper)))
    return dict(noise_floor=float(noisy),ideal_floor=float(clean),
        theta_floor=float(theta),period_bounds=cases)

def audit(base,path):
    sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(base).resolve())]
    import aut_core as c
    values=run(path)
    intervals=values.pop('period_bounds')
    certified=[]
    for k,(lower,upper)in enumerate(intervals,2):
        # Outward absolute padding dominates float conversion of these small fractions.
        th=F(float(c.oscillator(k).model.readout[c.START,-1]))
        margin=min(3*(F(lower)-F('1e-16'))-th,th-3*(F(upper)+F('1e-16')))
        check(margin>F('1.1e-12')+F('1e-12'))
        certified.append(float(margin))
    values['min_margin_stored_threshold']=min(certified)
    values['min_k']=2+certified.index(min(certified))
    out=Path(path);out.mkdir(exist_ok=True)
    raw=(json.dumps(values,indent=2,sort_keys=True)+'\n').encode()
    (out/'aut_bounds.json').write_bytes(raw)
    print(hashlib.sha256(raw).hexdigest(),values)
if __name__=='__main__':audit(*sys.argv[1:])
