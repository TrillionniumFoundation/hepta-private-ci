"""Run reverse-mode BP across resolved hits and releases on the continuous receiver."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from experiment import END, PARAMETERS, REFRACTORY, RESET, interpolation, velocity

def reverse(p):
    field,_=interpolation()
    x=np.array([RESET,RESET,np.tanh(3*RESET),0.,0.]);active=(True,True)
    segments=[];t=0.;downstream=0
    while t<END:
        guards=[]
        for j,on in enumerate(active):
            k=j if on else j+3
            def guard(time,state,k=k):return state[k]
            guard.direction=-1;guard.terminal=True;guards.append(guard)
        sol=solve_ivp(lambda time,y:velocity(y,p,active,field,False),(t,END),x,events=guards,
                      method='DOP853',dense_output=True,rtol=7e-13,atol=5e-15,max_step=.045)
        j=next((j for j,e in enumerate(sol.t_events) if len(e)),None)
        if j is None:raise ValueError('Downstream endpoint not reached')
        on=active[j];k=j if on else j+3
        start=t;t=sol.t[-1];x=sol.y[:,-1].copy()
        f0=velocity(x,p,active,field,False)
        downstream+=int(j==1 and on)
        if downstream==2:
            terminal=np.zeros(9);terminal[k]=-1/f0[k]
            segments.append((start,t,sol.sol,active,None));break
        dr=np.eye(5)
        if on:x[j]=RESET;x[j+3]=REFRACTORY;dr[j]=0;dr[j+3]=0
        else:x[j+3]=0;dr[j+3]=0
        after=list(active);after[j]=not on;after=tuple(after)
        f1=velocity(x,p,after,field,False)
        salt=dr.copy();salt[:,k]+=(f1-dr@f0)/f0[k]
        segments.append((start,t,sol.sol,active,salt));active=after
    for start,stop,path,which,salt in reversed(segments):
        if salt is not None:terminal[:5]=salt.T@terminal[:5]
        def reverse_velocity(time,v):
            _,jy,jp=velocity(path(time),p,which,field,True)
            return -np.r_[jy.T@v[:5],jp.T@v[:5]]
        backward=solve_ivp(reverse_velocity,(stop,start),terminal,method='RK45',
                           rtol=7e-13,atol=5e-15,max_step=.03)
        if not backward.success:raise ValueError(backward.message)
        terminal=backward.y[:,-1].copy()
    return terminal[5:],len(segments),float(t)
if __name__=='__main__':
    p=Path(__file__).with_name('result.json')
    forward=json.loads(p.read_text())
    a,num,t=reverse(PARAMETERS);b=np.array(forward['sensitivity'])
    delta=float(np.max(abs(a-b)/np.maximum(1,abs(b))))
    assert delta<1e-7
    print(json.dumps(dict(terminal_event=2,terminal_time=t,flow_intervals=num,reverse_bp=a.tolist(),
                    forward_tangent=b.tolist(),relative_disagreement=delta),indent=2))
