"""Detect distinct basin boundaries by a scalar Poincare return map."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from .oscillator import Oscillator
from .contact import match


class ReturnMap:
    def __init__(self,o,n=8192):
        self.o=o
        self.h0=o.equilibrium()[0][1]
        self.local=o.terms
        if n:
            x=np.linspace(-3,3,n+1)
            k,r,kx,rx=o.terms(x)
            self.spline=CubicHermiteSpline(x,np.stack([k,r]).T,np.stack([kx,rx]).T,extrapolate=False)
            self.local=self.interp

    def interp(self,x):
        v,d=self.spline(x),self.spline(x,1)
        return v[...,0],v[...,1],d[...,0],d[...,1]

    def rhs(self,t,state):
        x,h,z=state
        k,y,kx,yx=self.local(x)
        f=-k*(x-self.o.b)-y+h
        return [f,self.o.eps*(y-h),-k-kx*(x-self.o.b)-yx-self.o.eps]

    def run(self,offset):
        def turn(t,s):
            return s[0]-self.o.b
        turn.direction=1
        turn.terminal=2
        sol=solve_ivp(self.rhs,(0,150),[self.o.b,self.h0+offset,0.],events=turn,
                      method="DOP853",atol=5.e-12,rtol=5.e-11,max_step=.4,dense_output=True)
        if not sol.success or len(sol.t_events[0])<2:
            raise ValueError("No return within horizon")
        end=sol.t_events[0][-1]
        xx,hh,logmu=sol.y_events[0][-1]
        xx=sol.sol(np.linspace(0,end,4097))[0]
        return dict(offset=offset,return_error=hh-self.h0-offset,period=end,x_min=xx.min(),
                    x_max=xx.max(),return_derivative=np.exp(logmu)*offset/(hh-self.h0))

    def root(self,lo,hi):
        off=brentq(lambda s:self.run(s)["return_error"],lo,hi,xtol=1.e-11)
        return self.run(off)


def candidate():
    return Oscillator(kernel=match(),b=.05,gain=1.62,risk="aggregate")


if __name__=="__main__":
    o=candidate()
    p=ReturnMap(o)
    for x in [.0001,.001,.002,.003,.004,.005,.006,.007,.008,.01,.015,.02,.03,.05,.1,.2,.3,.4,.5]:
        print(p.run(x),flush=True)
