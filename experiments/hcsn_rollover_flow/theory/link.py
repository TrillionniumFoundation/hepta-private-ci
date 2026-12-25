"""Scalar moving-boundary link for the matched two-state oscillator.

A single boundary is sent twice. The receiver can set its own initial
displacement from closed-form inequalities and backpropagate through both
finite-time oscillators. The sampled link uses a local stationary quote.
"""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from .return_map import candidate,ReturnMap


def write_rule(lo=.01,hi=.025,x_lo=.018,x_hi=.050,cap=.09):
    """Return the geometric midpoint for the admissible squared half-scale."""
    a=(cap/x_lo-1)*lo**2
    b=(cap/x_hi-1)*hi**2
    if not (0<lo<hi and 0<x_lo<x_hi<cap and 0<a<b):
        raise ValueError("No strict guard interval")
    return np.sqrt(a*b)


def oscillator_step(tab,state,gain,dt,jac=False):
    """RK4 with optional exact discrete Jacobian for (x,h,gain)."""
    o=tab.o
    def f(s):
        x,h=s
        k,y,kx,yx=tab.local(x)
        r=y/o.gain
        rx=yx/o.gain
        value=np.array([-k*(x-o.b)-gain*r+h,o.eps*(gain*r-h)])
        if not jac:
            return value
        return value,np.array([[-k-kx*(x-o.b)-gain*rx,1.,-r],
                               [o.eps*gain*rx,-o.eps,o.eps*r]])
    if not jac:
        a=f(state)
        b=f(state+.5*dt*a)
        c=f(state+.5*dt*b)
        d=f(state+dt*c)
        return state+dt*(a+2*b+2*c+d)/6
    I=np.eye(3)
    def chain(j,k):
        return j+k*j[:,:2]@last
    a,last=f(state)
    A=last
    b,local=f(state+dt*a/2)
    B=last=chain(local,.5*dt)
    c,local=f(state+dt*b/2)
    C=last=chain(local,.5*dt)
    d,local=f(state+dt*c)
    D=chain(local,dt)
    return state+dt*(a+2*b+2*c+d)/6,I[:2]+dt*(A+2*B+2*C+D)/6


def path(tab,state,gain,end,dt,jac):
    tape=[]
    for _ in range(round(end/dt)):
        trial=oscillator_step(tab,state,gain,dt,jac)
        if jac:
            state,j=trial
            tape.append(j)
        else:
            state=trial
    return state,tape


def pull(tape,w):
    dg=0.
    for j in reversed(tape):
        dx,dh,step_g=w@j
        w=np.array([dx,dh])
        dg+=step_g
    return w,dg


def link(tab,parameters,dt=.1,jac=True):
    x,h,g,s,v,z=parameters
    state=np.array([x,h])
    up,tape=path(tab,state,g,18.,dt,jac)
    # B/B0 = exp(exp(s)*(x-b)). Compute log ratio directly for stability.
    a=np.array([x,up[0]])-tab.o.b
    ell=np.exp(s)*a
    energy=(ell@ell)/2
    tau2=np.exp(v)
    displacement=.09*energy/(tau2+energy)
    initial=tab.o.equilibrium()[0]+[displacement,0.]
    down,other=path(tab,initial,z,7.,dt,jac)
    w=np.array([.7,-.3])
    loss=w@down
    if not jac:
        return loss
    grad,dz=pull(other,w)
    q=grad[0]*.09*tau2/(tau2+energy)**2
    da=q*np.exp(s)*ell
    upstream,dg=pull(tape,np.array([da[1],0.]))
    return loss,np.r_[upstream+[da[0],0.],dg,2*q*energy,-q*energy,dz]


def gradient(tab):
    o=tab.o
    params=np.r_[o.equilibrium()[0]+[.04,0.],o.gain,0.,np.log(write_rule()),o.gain]
    loss,grad=link(tab,params)
    fd=[]
    for v in np.eye(6)*1.e-5:
        fd.append((link(tab,params-2*v,jac=False)-8*link(tab,params-v,jac=False)
                  +8*link(tab,params+v,jac=False)-link(tab,params+2*v,jac=False))/1.2e-4)
    delta=np.max(abs(grad-fd))
    assert delta<1.e-6
    _,refined=link(tab,params,dt=.05)
    return dict(loss=loss,order=["x0","h0","up_gain","log_scale","log_tau2","down_gain"],
                adjoint=grad.tolist(),fd=fd,max_error=delta,refinement=np.max(abs(refined-grad)))


def phases():
    o=candidate()
    direct=ReturnMap(o,n=0)
    report=json.loads((Path(__file__).parent/"validation.json").read_text())["bistability"]
    def crossing(t,y):
        return y[1]-direct.h0
    data={}
    for name in ["inner","outer"]:
        r=report[name]
        T=r["period"]
        out=solve_ivp(direct.rhs,(0,T),[o.b,direct.h0+r["offset"],0.],method="DOP853",
                      events=crossing,atol=1.e-12,rtol=1.e-10,max_step=.25,dense_output=True)
        assert out.success
        data[name+"_x_at_h0"]=out.y_events[0][:,0].tolist()
    n=65536
    t=np.arange(n)*T/n
    a=out.sol(t)[0]-o.b
    def envelope(delay):
        b=out.sol((t+delay)%T)[0]-o.b
        r=np.sqrt((a*a+b*b)/2)
        return [float(np.min(r)),float(np.max(r))]
    data["phase_count"]=n
    data["rms"]={str(d):envelope(d) for d in [1.,9.,17.9,18.,18.1,30.]}
    tau2=write_rule()
    def write(a):
        return .09*a*a/(tau2+a*a)
    data["tau2"]=tau2
    data["guarded_kicks"]=write(.01),write(.025)
    assert min(data["rms"][str(t)][0] for t in [17.9,18.,18.1])>.035
    assert write(.01)<.018<data["inner_x_at_h0"][0]-o.b<.05<write(.025)
    # Independent causal receiver: no access to donor's hidden h.
    tab=ReturnMap(o,n=16384)
    s=np.linspace(0.,write(.01),33)
    f=np.linspace(write(.025),.09,65)
    x=np.r_[s,f]+o.b
    h=np.zeros_like(x)+direct.h0
    state=np.stack([x,h])
    for dt in [.2,.1]:
        cur=state.copy()
        low=np.full(x.shape,np.inf)
        high=-low
        for j in range(round(360./dt)):
            cur=oscillator_step(tab,cur,o.gain,dt)
            if (j+1)*dt>=260.:
                low=np.minimum(low,cur[0])
                high=np.maximum(high,cur[0])
        assert np.min(low[:len(s)])>0 and np.max(low[len(s):])<0
        data["receiver_dt_"+str(dt)]=dict(rest_count=len(s),pulse_count=len(f),
              rest_lowest=np.min(low[:len(s)]),pulse_worst_trough=np.max(low[len(s):]),
              pulse_worst_peak=np.min(high[len(s):]))
    data["backprop"]=gradient(tab)
    return data


if __name__=="__main__":
    print(json.dumps(phases(),indent=2,allow_nan=False))
