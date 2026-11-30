"""Time-of-flight of a regenerative cell using a finite-maturity equity and a common-wall put."""
from pathlib import Path
import sys
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

HERE=Path(__file__).resolve().parent
upstream=HERE.parents[1]/'hcsn_reachable_rate_20261130'/'state'
if '--repo' in sys.argv:
    upstream=Path(sys.argv[sys.argv.index('--repo')+1])/'qualification/hcsn_reachable_rate_20261130/state'
sys.path.insert(0,str(upstream))
from pricing import Contract, Prices

TRUTH=np.array([.43,.80])
P=Prices(Contract())
NODES,WEIGHTS=leggauss(48)


def quotes(x):
    if x<=0:
        # This absorbed-side continuation only supports event localization.
        return np.array([0.,1+1/P.gamma-np.exp(x)])
    return np.array([P.equity(float(x))/P.boundary,np.exp(-P.gamma*x)/P.gamma])


def quote_slopes(x):
    if x<=0:return np.array([0.,-np.exp(x)])
    low=np.exp(-P.gamma*x)*P.cash_integral(-P.gamma,0.,x)
    high=np.exp(P.eta*x)*P.cash_integral(P.eta,x,np.inf)
    return np.array([(-P.gamma*low+P.eta*high)/(P.speed*P.boundary),-np.exp(-P.gamma*x)])


class Flight:
    """Known radii/drives with reusable fixed-geometry Gauss weights."""
    def __init__(self,radii,drives,kind='dual'):
        self.r=np.asarray(radii,dtype=float)
        self.u=np.broadcast_to(np.asarray(drives,dtype=float),self.r.shape)
        x=self.r[:,None]*(NODES+1)/2
        self.w=self.r[:,None]*WEIGHTS/2
        def read(x):
            e,p=quotes(x)
            return {'dual':(-e,p),'equity_offset':(-e,1.),
                    'put_offset':(p,1.),'linear':(1-x,x)}[kind]
        self.basis=np.array([[read(v) for v in arr] for arr in x])
        self.endpoints=np.array([[read(0.),read(r)] for r in self.r])
        self.kind=kind

    def values(self,params):
        speeds=self.u[:,None]+self.basis@params
        ends=self.u[:,None]+self.endpoints@params
        if min(speeds.min(),ends.min())<=0:
            raise ValueError("Nonpositive speed on requested path")
        time=(self.w/speeds).sum(axis=1)
        grad=-np.einsum('ij,ijk->ik',self.w/(speeds**2),self.basis)
        return time,grad


def rate(x,u,params):
    e,p=quotes(x)
    return u-params[0]*e+params[1]*p


def by_ode(r,u,params):
    def rhs(t,y):
        e,p=quotes(y[0]); de,dp=quote_slopes(y[0])
        f=-u+params[0]*e-params[1]*p
        return np.r_[f,(params[0]*de-params[1]*dp)*y[1:]+[e,-p]]
    def event(t,y):return y[0]
    event.terminal=True;event.direction=-1
    solution=solve_ivp(rhs,(0,9),[r,0,0],method='DOP853',events=event,rtol=4e-12,atol=2e-13)
    if not len(solution.t_events[0]):raise ValueError("No event found")
    T=solution.t_events[0][0];S=solution.y_events[0][0,1:]
    return T,S/rate(0,u,params)


def two_cells(params,pre_u=1.04,r1=.28,r2=.76,slope=.55):
    first,j=Flight([r1],[1.25]).values(params)
    t1=first[0]
    # The downstream force parameters are independent of the upstream parameters.
    before=Flight([r2],[pre_u]).values(TRUTH)[0][0]
    if t1>=before:
        return dict(t1=t1,t2=before,phase_gain=0.,upstream_jacobian=[0.,0.])
    def partial(x):
        return Flight([x],[pre_u]).values(TRUTH)[0][0]
    x2=brentq(lambda x: before-partial(x)-t1,0,r2,xtol=1e-14)
    after=Flight([x2],[pre_u+slope]).values(TRUTH)[0][0]
    gain=1-rate(x2,pre_u,TRUTH)/rate(x2,pre_u+slope,TRUTH)
    return dict(t1=t1,t2=t1+after,margin_at_switch=x2,phase_gain=gain,
                upstream_jacobian=(gain*j[0]).tolist())
