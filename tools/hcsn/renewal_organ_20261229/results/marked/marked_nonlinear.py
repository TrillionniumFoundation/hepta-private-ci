"""Measured mark fixture, synthetic three-state criterion. Independent rational audit of every Decimal proposal."""
from pathlib import Path
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from math import factorial
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from marked_test import fixture,sqrt_bounds,raw,show
from marked_order import compile_row,certify,moments,check
U=10**28
K=16
L=26
check(2*U<factorial(2*K+2) and 32*U<15*4**(2*L+1),'series tails')
def up(a,b):return (a+b-1)//b

def logcosh_fixed(v):
    check(type(v) is int and abs(v)<=U,'logcosh domain')
    a=b=c=d=U
    for k in range(1,K+1):
        den=U*U*(2*k-1)*(2*k)
        a=a*v*v//den
        b=up(b*v*v,den)
        c+=a
        d+=b
    d+=1
    z0=(c-U)*U//(c+U)
    z1=up((d-U)*U,d+U)
    check(0<=z0<=z1<=U//4,'logcosh argument')
    c=z0;d=z1
    lo=hi=0
    for k in range(L):
        lo+=2*c//(2*k+1)
        hi+=up(2*d,2*k+1)
        c=c*z0*z0//(U*U)
        d=up(d*z1*z1,U*U)
    return F(lo,U),F(hi+1,U)

def propose(v,h,branches):
    # Deliberately not trusted. The audit below uses no Decimal transcendental operations.
    with localcontext() as ctx:
        ctx.prec=46
        def dec(u):return D(u.numerator)/D(u.denominator)
        step=dec(h)
        x,y,z=(D(t)/D(U) for t in v)
        b=G=D(0)
        for (rate,c,s),t in zip(branches,(y,z)):
            m=t-x
            b+=dec(rate)*(m-dec(c))
            G+=dec(rate)*(m*m-2*m*dec(c)+dec(s))
        r=[x+step*max(-D(1)/5,b-(1+G-step*b*b).sqrt()+1),
           y-step/2,z-step]
        out=[]
        for current,rhs in zip([x,y,z],r):
            for _ in range(8):
                p,n=current.exp(),(-current).exp()
                residual=current+step*(2*current+((p+n)/2).ln()/4)-rhs
                derivative=1+step*(2+(p-n)/(4*(p+n)))
                current-=residual/derivative
            out.append(int((current*U).to_integral_value()))
        return out

def certify_step(v,y,h,row):
    check(all(-U<=x<=0 for x in y),'projection')
    x=tuple(F(t,U) for t in v)
    b,G,_=moments(row,x)
    l,u=sqrt_bounds(1+G-h*b*b,40)
    ray=(x[0]+h*(b-u+1),x[0]+h*(b-l+1))
    flat=x[0]-h/5
    boxes=[(max(ray[0],flat),max(ray[1],flat))]+[(t,t) for t in (x[1]-h/2,x[2]-h)]
    # Positive gap means the marked action wins.
    gap=(ray[0]-flat,ray[1]-flat)
    radius=distance=F(0)
    for t,(low,high) in zip(y,boxes):
        a,z=logcosh_fixed(t)
        fixed=(1+2*h)*F(t,U)
        radius=max(radius,abs(fixed+h*a/4-high),abs(fixed+h*z/4-low))
        distance=max(distance,fixed+h*a/4-high,low-fixed-h*z/4)
    return radius,gap,distance

def run(n,branches):
    h=F(1,n)
    row=compile_row(1,1,F(1,2),branches)
    v=[-4*U//5,-U//20,-19*U//20]
    max_err=F(0)
    counts=[0,0,0]
    actions=[]
    for t in range(n):
        y=propose(v,h,branches)
        radius,(a,b),_=certify_step(v,y,h,row)
        check(radius<F(1,10**25),'residual bound')
        # Conservative: the common inverse has slope at most one.
        # Each next argument has previous global sup error at most t*1e-25.
        threshold=F(2*t,10**25)
        flag=1 if a>threshold else 0 if b< -threshold else 2
        counts[flag]+=1
        if not actions or actions[-1][1]!=flag:actions.append([t,flag])
        max_err=max(max_err,radius)
        v=y
    return dict(n=n,fixed=v,display=[show(F(x,U)) for x in v],
                maximum_residual=max_err,strict_error_upper=F(n,10**25),counts=counts,switches=actions)

def main():
    xs,z=fixture()
    check(certify(1,1,F(1,2),z)['all_steps'],'order')
    results=[run(2**i,z) for i in range(1,10)]
    # Fault injection: a deliberate 1e-7 state shift at one backup must fail.
    v=[-4*U//5,-U//20,-19*U//20]
    w=propose(v,F(1,2),z)
    w[0]+=U//10**7
    damaged,_,lower=certify_step(v,w,F(1,2),compile_row(1,1,F(1,2),z))
    check(lower>F(1,10**8),'fault detection')
    return dict(unit=U,states=3,total_time=1,proposals=sum(a['n']*3 for a in results),
                damaged_residual_lower=lower,damaged_residual_upper=damaged,results=results)
if __name__=='__main__':print(raw(main()))
