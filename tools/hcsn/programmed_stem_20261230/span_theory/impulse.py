"""Independently enclose signs by alternating series, repeated squaring, and direct lags."""
from fractions import Fraction
from pathlib import Path
import sys,json,hashlib,importlib.util
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'span_cell'
UNIT=10**94


def divup(n,d):return -((-n)//d)


class Bounds:
    def __init__(self,l,r):
        if not isinstance(l,int) or not isinstance(r,int) or l>r:raise ArithmeticError()
        self.l,self.r=l,r
    def __neg__(self):return Bounds(-self.r,-self.l)
    def __add__(self,y):
        y=exact(y)
        return Bounds(self.l+y.l,self.r+y.r)
    __radd__=__add__
    def __sub__(self,y):return self+(-exact(y))
    def __rsub__(self,y):return exact(y)+(-self)
    def __mul__(self,y):
        y=exact(y)
        products=[x*v for x in (self.l,self.r) for v in (y.l,y.r)]
        return Bounds(min(products)//UNIT,divup(max(products),UNIT))
    __rmul__=__mul__
    def __truediv__(self,y):
        y=exact(y)
        if y.l<=0:raise ArithmeticError()
        return self*Bounds(UNIT*UNIT//y.r,divup(UNIT*UNIT,y.l))
    def __rtruediv__(self,y):return exact(y)/self
    def pair(self):return [self.l,self.r]
    def middle(self):return (self.l+self.r)/(2*UNIT)


def exact(n,d=1):
    if isinstance(n,Bounds):return n
    return Bounds(n*UNIT//d,divup(n*UNIT,d))


def eneg(x):
    """At x/128 <= 1, the 63rd and 64th partial sums bound exp(-x/128)."""
    x=exact(x)
    assert 0<=x.l<=x.r<=128*UNIT
    h=x/128
    term=exact(1)
    total=exact(1)
    for j in range(1,65):
        term=(term*h)/j
        total=total-term if j%2 else total+term
        if j==63:lower=total.l
    b=Bounds(lower,total.r)
    assert b.l>0
    for _ in range(7):b=b*b
    return b


T=exact(27,100)
GAMMA=exact(3,4)


def initial(u):
    # Solve for the first interval by integrating the constant forcing
    # separately from the exponential relaxation of availability.
    x=exact(33,40) if u==0 else exact(0)
    e=eneg(x)
    d=1-e
    call=(exact(469,2474)*(2+e)+exact(2944,11133)*(3+2*e+e*e))*d*d
    call=call+exact(640,3711)*(x*eneg(4*x)-d)
    put=(1+3*x)*eneg(3*x)
    h=(exact(5,8)+x/2)*eneg(2*x) if not u else 1-exact(3,8)*eneg(exact(7,20))
    l=h+exact(1,2)
    fixed=1/(2*l)
    p,q=eneg(GAMMA*T),eneg(l*T)
    integral=(1-p)/GAMMA
    z=(q-p)/(GAMMA-l) if not u else (p-q)/(l-GAMMA)
    a=fixed+(1-fixed)*q
    b=exact(3,8)*p+exact(3,64)*(3*call+9*put)*integral
    b+=exact(3,16)*h*(fixed*integral+(1-fixed)*z)
    return a,b,h,l


def reference():
    # Run the four-file review's pure arithmetic function only.
    spec=importlib.util.spec_from_file_location('parent_impulse_enclosure',OLD/'sign.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check()


def inside(y,bounds,den):
    assert bounds[0]*UNIT<=y.l*den and y.r*den<=bounds[1]*UNIT


def run():
    original=reference()
    scale=original['scale']
    kfast=json.loads((OLD/'BASIS.json').read_bytes())['basis'][1]
    a0,b0,h,l=initial(0)
    a1,b1,_,_=initial(1)
    A=a1-a0
    B=b1-b0
    C=-3*h*A/(16*(GAMMA-l))
    assert 0<l.l<l.r<GAMMA.l and A.r<0 and 0<B.l<=B.r<C.l
    for value,key in [(l,'baseline_rate'),(A,'ready_delta'),(B,'boundary_delta'),(C,'C'),(C/B,'C_over_B')]:
        inside(value,original[key],scale)
    rb=C/(B+C)
    rf=(C-B)/(B+C)
    rp=rb*(1-eneg(l*T))/(1-eneg(GAMMA*T))
    def ratio(k):return eneg((GAMMA-l)*T*k)
    for limit,offset in [(rb,48),(rf,232),(rp,53)]:
        assert ratio(offset-1).l>limit.r
        assert ratio(offset).r<limit.l
    samples={}
    previous=None
    mismatches=[]
    for i in range(257):
        # Re-evaluate both exponentials for every integer lag without carrying
        # rounded values between steps. The signs use the independent ratio test.
        t=i*T
        p,q=eneg(GAMMA*t),eneg(l*t)
        delta=A*q
        b=B*p+exact(3,16)*h*A*(q-p)/(GAMMA-l)
        f=(b/B+(-delta)/(-A))/2
        assert (b.l>0 if i<48 else b.r<0)
        assert (f.l>0 if i<232 else f.r<0)
        if previous is not None:
            assert (b.r<previous.l if i<=53 else b.l>previous.r)
        previous=b
        if i<=128:
            lower=(2*f.l*4096+UNIT)//(2*UNIT)
            upper=(2*f.r*4096+UNIT)//(2*UNIT)
            assert lower==upper and 2*f.l*4096>(2*lower-1)*UNIT and 2*f.r*4096<(2*lower+1)*UNIT
            if lower!=kfast[i]:mismatches.append([i,lower,kfast[i]])
        if i in original['kernel_samples']:
            old=original['kernel_samples'][i]
            inside(4*b,old[0],scale)
            inside(f,old[1],scale)
        if i in (0,1,44,45,47,48,52,53,54,128,231,232,256):
            samples[i]=dict(scaled_boundary=(4*b).pair(),mean=f.pair(),
                            estimates=[(4*b).middle(),f.middle()])
    return dict(scale=UNIT,initial=dict(A=A.pair(),B=B.pair(),C=C.pair(),rate=l.pair()),
            thresholds=dict(boundary=rb.pair(),mean=rf.pair(),step_difference=rp.pair()),
            checked=257,contained_samples=len(original['kernel_samples']),
            boundary_negative=48,boundary_discrete_minimum=53,mean_negative=232,
            fast_first_zero=kfast.index(0),fast_basis_disagreements=mismatches,samples=samples)


if __name__=='__main__':
    assert __debug__
    output=run()
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(output,sort_keys=True,indent=1)+'\n')
