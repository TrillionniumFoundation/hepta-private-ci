"""Six independent cycle design targets with time-domain verification."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.integrate import solve_ivp
from orbit_fit.fit import TAU, Price, compare

# inner and outer section radii, outer period, outer transverse multiplier, v/w
GOALS = np.array([[.014,.42,6.4,.10,.20],[.018,.46,6.,.04,-.12],
                  [.012,.49,7.,.15,.35],[.020,.43,5.2,.03,.00],
                  [.017,.44,7.5,.08,-.25],[.013,.47,6.8,.12,.15]])
FILE = Path(__file__).with_name("design.json")


def terms(p,r,x,eta):
    P,D = p.probe(r,x,eta)
    cr,mr = p.table(r,1).T
    u = p.angular(x)
    ux = -(1-u**2)*np.where(x>0,p.table(np.maximum(x,0.),1)[...,1],np.exp(x))
    L = np.expm1(r)+np.expm1(-p.p.g*r)/p.p.g
    dL = np.exp(r)-np.exp(-p.p.g*r)
    dr = cr-eta*(np.tanh(x)*dL+(x/r)*(1-np.tanh(x)**2)*L)
    return P,D,mr+np.exp(-r),dr,u,ux


def initialize(p):
    lo,hi,T,M,s = GOALS.T
    P1,C1 = p.probe(lo,lo,0.)
    P2,C2,dp,dc,_,_ = terms(p,hi,hi,0.)
    ratio = (P2-P1)/(C2-C1)
    a = np.log(M)/(T*hi*(dp-ratio*dc))
    b,d = a*ratio,a*(P1-ratio*C1)
    phi = np.arange(8192)*TAU/8192
    w = TAU*np.mean(1/(1+s[:,None]*p.angular(hi[:,None]*np.cos(phi))),axis=1)/T
    values = np.column_stack((a,b,d,w))
    assert np.min(values)>0
    return np.log(values)


def residual(p,logpars,n):
    # Each group includes independent Jacobian probes for its four log parameters.
    length = logpars.shape[1]
    params = np.exp(logpars.reshape(-1,4))
    targets = np.repeat(GOALS,length,axis=0)
    lo,hi,T,M,s = targets.T
    a,b,d,w = np.tile(params,(2,1)).T
    v = w*np.tile(s,2)
    y0 = np.log(np.r_[lo,hi])
    def rate(phi,state):
        r = np.exp(state[0])
        x = r*np.cos(phi)
        P,D,pr,dr,u,ux = terms(p,r,x,.05)
        G = a*P-b*D-d
        omega = w+v*u
        Q = G/omega
        return np.array([Q,1/omega,(r*(a*pr-b*dr)-Q*v*ux*x)/omega])
    z = np.array([y0,np.zeros_like(y0),np.zeros_like(y0)])
    h = TAU/n
    for i in range(n):
        k1 = rate(i*h,z)
        k2 = rate((i+.5)*h,z+.5*h*k1)
        k3 = rate((i+.5)*h,z+.5*h*k2)
        k4 = rate((i+1)*h,z+h*k3)
        z += h*(k1+2*k2+2*k3+k4)/6
    left,right = np.split(z[0]-y0,2)
    count = len(lo)
    rows = np.column_stack((left,right,np.log(z[1,count:]/T),z[2,count:]-np.log(M)))
    return rows.reshape(logpars.shape)


def solve(p):
    z = initialize(p)
    initial = residual(p,z[:,None,:],256)[:,0,:]
    # Shared time grid only. Six simultaneous 4 by 4 systems, no shared parameters.
    h = 2e-5
    probes = np.vstack((np.zeros((1,4)),h*np.eye(4),-h*np.eye(4)))
    for n in (128,128,128,256,512):
        matrix = residual(p,z[:,None,:]+probes,n)
        jac = ((matrix[:,1:5]-matrix[:,5:])/(2*h)).transpose(0,2,1)
        z -= np.linalg.solve(jac,matrix[:,0,:,None])[...,0]
    values = np.exp(z)
    return np.column_stack((values,values[:,3]*GOALS[:,4])),initial,np.linalg.cond(jac)


def validate(p,pars,r0):
    """Independent Cartesian return. Use divergence rather than angular derivative."""
    a,b,d,w,v = pars
    def rhs(t,Y):
        x,z,_ = Y
        r = np.hypot(x,z)
        P,D,pr,dr,u,ux = terms(p,r,x,.05)
        G = a*P-b*D-d
        omega = w+v*u
        return [x*G-z*omega,z*G+x*omega,2*G+r*(a*pr-b*dr)-z*v*ux]
    def cross(t,Y):
        return Y[1]
    cross.direction=1
    cross.terminal=2
    ans = solve_ivp(rhs,(0.,TAU/(w-abs(v))+.5),[r0,0.,0.],events=cross,
                    method="DOP853",rtol=1e-12,atol=1e-14,max_step=.04)
    assert ans.success and len(ans.t_events[0])==2
    r1 = ans.y[0,-1]
    # A return map away from a fixed point also has the ratio of normal speeds.
    rate = lambda r:r*(w+v*p.angular(r))
    logmult = ans.y[2,-1]+np.log(rate(r0)/rate(r1))
    return np.log(r1/r0),ans.t[-1],logmult


def run():
    p = Price("active")
    pars,res,cond = solve(p)
    rows = []
    for x,t,r,k in zip(pars,GOALS,res,cond,strict=True):
        lo,hi,T,M,s = t
        e0,_,m0 = validate(p,x,lo)
        e1,actual,m1 = validate(p,x,hi)
        err = np.array([e0,e1,np.log(actual/T),m1-np.log(M),x[-1]/x[-2]-s])
        assert np.max(abs(err)) < 5e-8 and m0>0>m1
        rows.append(dict(goals=t.tolist(),parameters=x.tolist(),initial=float(max(abs(r))),
                         verified=err.tolist(),inner_multiplier=float(np.exp(m0)),condition=float(k)))
    return rows


if __name__=="__main__":
    assert __debug__
    output = run()
    if "--write" in sys.argv:
        FILE.write_text(json.dumps(output,indent=2,allow_nan=False)+"\n")
    compare(output,json.loads(FILE.read_text()))
    print("active target max |log residual|",max(max(map(abs,r["verified"])) for r in output))
