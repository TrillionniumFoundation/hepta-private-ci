"""Independent F32 and Q29 execution of the first paired HCSN step."""
from fractions import Fraction
from math import factorial
import numpy as np

Q=1<<29


def boundary(d,t):
    """Recorded F32 instruction order for the first step, both initial states equal to 1/2."""
    dist = .825-d
    x = np.maximum(dist,0.)
    z = np.exp(-x)
    ctrl = -np.expm1(-x)
    p = (469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z)
    call = np.clip(ctrl**2*p + (640/3711)*(x*z**4-ctrl),0,1)
    put = np.clip((1+3*x)*np.exp(-3*x),0,1)
    h = np.where(d<=.825,(.625+.5*x)*z*z,1-.375*np.exp(2*np.minimum(dist,0)))
    dt = .05+.95/(1+np.exp(-t))
    lam = .5+h
    z0 = .5/lam
    step = (lam-.75)*dt
    close = abs(step)<1e-4
    quotient = -np.expm1(-step)/np.where(close,1.,step)
    approx = 1+step*(-.5+step*(1/6-step/24))
    decay = np.exp(-.75*dt)
    interp = .1875*h*dt*decay*np.where(close,approx,quotient)
    target = (3*call+9*put+4*z0*h)/16
    add = -np.expm1(-.75*dt)*target-interp*z0
    return 6*(.5*decay+.5*interp+add-.375)


def pair(d,t):
    z = boundary(d,t)
    return z[...,0]-z[...,1]


def f29(num,den):
    return round(Fraction(num,den)*Q)


def rounded(a,b):
    return np.right_shift(a*b+Q//2,29)


def series(x):
    # Degree ten minimises duplication with the assembly's literal coefficients.
    y = f29(1,factorial(11))
    for k in range(10,0,-1):
        y = f29(1,factorial(k))-rounded(x,y)
    return y


def decay29(magnitude):
    a = (magnitude+8)>>4
    value = Q-rounded(a,series(a))
    for _ in range(4):
        value = rounded(value,value)
    return value


def compute29(d,t):
    # Integer arithmetic rederived from the first-step equations, using rational coefficients.
    v = f29(33,40)-np.rint(d.astype(float)*Q).astype(np.int64)
    b = np.rint(t.astype(float)*Q).astype(np.int64)
    mul = rounded
    positive = v>=0
    y = np.maximum(v,0)
    e = decay29(abs(v))
    u = mul(e,e)
    hit = np.where(positive,mul(f29(5,8)+mul(y,Q//2),u),Q-mul(f29(3,8),u))
    e = np.where(positive,e,Q)
    u = np.where(positive,u,Q)
    gap = Q-e
    part = mul(2*Q+e,f29(469,2474))+mul(3*Q+2*e+u,f29(2944,11133))
    call = mul(part,mul(gap,gap))+mul(f29(640,3711),mul(y,mul(u,u))-gap)
    put = np.minimum(Q,mul(mul(e,u),Q+3*y))
    level = Q*Q//(Q+decay29(abs(b)))
    dt = f29(1,20)+mul(f29(19,20),np.where(b<0,Q-level,level))
    steady = (Q*Q//2)//(hit+Q//2)
    target = (3*np.clip(call,0,Q)+9*put+4*mul(hit,steady))//16
    decay = decay29(mul(dt,f29(3,4)))
    mix = mul(f29(3,16),hit)
    for factor in [dt,decay,series(mul(dt,hit-Q//4))]:
        mix = mul(mix,factor)
    response = 3*(mix+decay)+6*(mul(Q-decay,target)-mul(mix,steady))-f29(9,4)
    return response[...,0]-response[...,1]


