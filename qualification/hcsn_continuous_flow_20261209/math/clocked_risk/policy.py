"""Independent policy valuation on the active moving domain with delayed reset."""
import numpy as np
from scipy.linalg import solve_banded
from .model import schedule


def policy(t,T,shift):
    b,v=schedule(t)
    return b+shift*np.sin(np.pi*t/T)**2,v+np.pi/T*shift*np.sin(2*np.pi*t/T)


def solve(m,n,T=.8,shift=0.,skip_velocity=False):
    steps=5*n
    dt=T/steps
    delay=int(round(m.d/dt))
    assert delay>0 and abs(m.d-delay*dt)<1.e-12
    half=.5*dt
    clock=np.arange(steps+1)*dt
    nodes=np.arange(n+1)/n
    def frame(t):
        b,v=schedule(t)
        lo,speed=policy(t,T,shift)
        Z=m.L-lo
        y=lo+Z*nodes
        a=m.D*(n/Z)**2
        d=speed*(1-nodes[1:])*n/(2*Z)
        lower=a+d
        upper=a-d
        lower[-1]=2*a
        upper[-1]=0.
        diag=-2*a-m.r
        f=m.evaluate(b,y[1:],0. if skip_velocity else v)[3]
        return y,lower,diag,upper,f

    def interpolate(x,y,f):
        return np.array([np.interp(x,y,g) for g in f.T])
    reset=np.empty((steps+1,2))
    reset[-1]=m.reset
    b,v=schedule(T)
    ny,nl,nd,nu,nf=frame(T)
    ahead=m.evaluate(b,ny,v)[0]
    for i in range(steps-1,-1,-1):
        y,lo,dg,up,f=frame(clock[i])
        future=reset[i+delay] if i+delay<=steps else m.reset
        boundary=m.jump+m.eta*future
        rhs=(1+half*nd)*ahead[1:]+half*(nf+f+nl[:,None]*ahead[:-1])
        rhs[:-1]+=half*nu[:-1,None]*ahead[2:]
        rhs[0]+=half*lo[0]*boundary
        op=np.zeros((3,n))
        op[0,1:]=-half*up[:-1]
        op[1]=1-half*dg
        op[2,:-1]=-half*lo[1:]
        ahead=np.vstack((boundary,solve_banded((1,1),op,rhs)))
        reset[i]=interpolate(m.a,y,ahead)
        ny,nl,nd,nu,nf=y,lo,dg,up,f
    start=interpolate(.20,ny,ahead)
    b,v=schedule(0.)
    expected=m.evaluate(b,ny,v)[0]
    errors=np.max(abs(ahead-expected),axis=0)
    return dict(shift=shift,omit_velocity=skip_velocity,
                intervals=n,steps=steps,delay=delay,initial=start.tolist(),
                max_error=errors.tolist(),reset_at_zero=reset[0].tolist(),
                reset_max_gap=np.max(abs(reset-m.reset),axis=0).tolist())

