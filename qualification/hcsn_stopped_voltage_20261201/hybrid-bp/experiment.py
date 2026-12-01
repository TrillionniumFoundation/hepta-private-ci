"""Hybrid event sensitivities for two He-Xiong cells with a continuous receiver wall."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"contract-edit"))
from contract_edit import smooth_contract, prices

RESET=.65
REFRACTORY=.05
PARAMETERS=np.array([.44,.45,.15,.45])
END=16.

def native_field():
    contract,_=smooth_contract(.60,premium=.08)
    def h(x):
        e,l=prices(contract,x)
        return x+.1*e+.6*l*l/(l*l+.03**2)
    return h

def interpolation(n=1025):
    h=native_field()
    grid=np.linspace(0,1,n);left=np.linspace(-.15,0,(n-1)//8+1)
    curves=[CubicSpline(v,[h(x) for x in v]) for v in (left,grid)]
    error=max(abs(float(curves[1](x))-h(x)) for x in ((grid[1:]+grid[:-1])/2)[::4])
    def field(x,derivative=0):return float(curves[int(x>=0)](x,derivative))
    return field,error

def velocity(y,p,active,field,linearize):
    x1,x2,z,_,_=y
    u1,u2,g,tau=p
    a,b=active
    s=np.tanh(3*x1)
    dz=(s-z)/tau
    f=np.array([u1-field(x1) if a else 0.,u2-field(x2)-g*dz if b else 0.,dz,
                0. if a else -1.,0. if b else -1.])
    if not linearize:return f
    jy=np.zeros((5,5));jp=np.zeros((5,4))
    jy[2,0]=3*(1-s*s)/tau;jy[2,2]=-1/tau;jp[2,3]=-dz/tau
    if a:jy[0,0]=-field(x1,1);jp[0,0]=1.
    if b:
        jy[1]=-g*jy[2];jy[1,1]-=field(x2,1)
        jp[1]=-g*jp[2];jp[1,1]=1.;jp[1,2]-=dz
    return f,jy,jp

def simulate(p,field,with_grad=False,detach=False,method="DOP853",end=END):
    y=np.array([RESET,RESET,np.tanh(3*RESET),0,0])
    S=np.zeros((5,4));active=[True,True];t=0.;hits=[];transitions=[]
    while t<end:
        guards=[]
        for j,on in enumerate(active):
            k=j if on else 3+j
            def guard(t,state,k=k):return state[k]
            guard.terminal=True;guard.direction=-1
            guards.append(guard)
        def ode(t,state):
            if not with_grad:return velocity(state,p,active,field,False)
            f,jy,jp=velocity(state[:5],p,active,field,True)
            return np.r_[f,(jy@state[5:].reshape(5,4)+jp).ravel()]
        start=np.r_[y,S.ravel()] if with_grad else y
        sol=solve_ivp(ode,(t,end),start,events=guards,method=method,rtol=3e-11,atol=2e-13,max_step=.12)
        if not sol.success:raise ValueError(sol.message)
        t=float(sol.t[-1]);y=sol.y[:5,-1].copy()
        if with_grad:S=sol.y[5:,-1].reshape(5,4).copy()
        events=[j for j,row in enumerate(sol.t_events) if len(row)]
        if not events:break
        if len(events)!=1:raise ArithmeticError("Simultaneous events")
        j=events[0];on=active[j];k=j if on else 3+j
        before=velocity(y,p,active,field,False)
        if abs(before[k])<1e-8:raise ArithmeticError("Non-transverse guard")
        derivative=-S[k]/before[k] if with_grad else None
        if on:hits.append((t,j,None if derivative is None else derivative.tolist()))
        dr=np.eye(5);wall=float(np.exp(p[2]*y[2]))
        if on:
            y[j]=RESET;y[3+j]=REFRACTORY
            dr[j]=0;dr[3+j]=0
        else:y[3+j]=0;dr[3+j]=0
        active[j]=not on
        after=velocity(y,p,active,field,False)
        if with_grad:
            salt=dr.copy()
            if not detach:salt[:,k]+=(after-dr@before)/before[k]
            S=salt@S
        transitions.append(dict(t=t,layer=j+1,kind="hit" if on else "release",guard_speed=float(before[k]),
                                receiver_wall_jump=float(np.exp(p[2]*y[2])-wall)))
    return hits,transitions

def run():
    field,error=interpolation()
    center,events=simulate(PARAMETERS,field,True)
    selected=[n for n,(_,j,_) in enumerate(center) if j==1]
    if not selected:raise ArithmeticError("No downstream hit")
    ix=selected[min(2,len(selected)-1)]
    seq=[j for _,j,_ in center]
    def objective(p,method="DOP853",pricing=field):
        h,_=simulate(p,pricing,method=method)
        if [j for _,j,_ in h]!=seq:raise ArithmeticError("Event order changed")
        return h[ix][0]
    a=np.array(center[ix][2]);rows=[]
    for delta in (1e-4,1e-5,1e-6):
        fd=np.array([(objective(PARAMETERS+delta*d)-objective(PARAMETERS-delta*d))/(2*delta) for d in np.eye(4)])
        rows.append(dict(step=delta,derivative=fd.tolist(),relative_disagreement=float(max(abs(a-fd)/np.maximum(1,abs(a))))))
    detached,_=simulate(PARAMETERS,field,True,True)
    ab=np.array(detached[ix][2])
    target=center[ix][0]-.04
    g=(center[ix][0]-target)*a
    new=PARAMETERS-g/(a@a);adjusted=objective(new)
    independent=objective(PARAMETERS,method="RK45",pricing=native_field())
    assert rows[1]["relative_disagreement"]<1e-4
    return dict(parameters=PARAMETERS.tolist(),time_horizon=END,interpolation_max_abs_offgrid=error,
        hit_times=[[t,j+1] for t,j,_ in center],transitions=events,
        downstream_hit_ordinal=min(3,len(selected)),downstream_hit_count=len(selected),t=center[ix][0],
        direct_prices_RK45=independent,sensitivity=a.tolist(),finite_differences=rows,
        detach_reset_timing_sensitivity=ab.tolist(),detach_relative_error=float(max(abs(a-ab)/np.maximum(1,abs(a)))),
        one_step=dict(target=target,before=center[ix][0],after=adjusted,parameters=new.tolist(),
            before_squared_error=(center[ix][0]-target)**2,after_squared_error=(adjusted-target)**2))
if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
