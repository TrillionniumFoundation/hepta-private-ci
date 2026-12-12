"""Conservative population evolution and its exact discrete-time adjoint."""
import numpy as np
from scipy.linalg import solve_banded

D=.001
RESET=.65
HOLD=.05

def bern(z):
    small=abs(z)<.003
    value=np.empty_like(z);deriv=value.copy()
    x=z[small];value[small]=1-x/2+x*x/12-x**4/720;deriv[small]=-.5+x/6-x**3/180
    x=z[~small];d=np.expm1(x)
    value[~small]=x/d
    deriv[~small]=(d-x*(d+1))/d**2
    return value,deriv

def rates(H,u,h):
    pe=(u-H)*h/D
    a,ap=bern(-pe);b,bp=bern(pe)
    up=D/h**2*a;down=D/h**2*b
    du=-ap/h;dd=bp/h
    up[-1]=du[-1]=0.
    return up,down,du,dd

def system(up,down,dt):
    a=np.zeros((3,len(up)))
    a[1]=1+dt*(up+down)
    a[0,1:]=-dt*down[1:]
    a[2,:-1]=-dt*up[:-1]
    return a

def forward(H,u,dt,h,keep=False):
    n=len(H);steps=len(u);delay=round(HOLD/dt)
    assert abs(delay*dt-HOLD)<1e-12
    index=round(RESET/h)-1
    assert abs((index+1)*h-RESET)<1e-12
    p=np.zeros(n);p[index]=1.
    raw=np.zeros((steps,n)) if keep else None
    exits=np.zeros(steps);cons=0.;small=1.;ceiling=0.
    for j,val in enumerate(u):
        up,down,_,_=rates(H,val,h)
        p=solve_banded((1,1),system(up,down,dt),p,check_finite=False)
        if keep:raw[j]=p
        exits[j]=dt*down[0]*p[0]
        if j>=delay:p[index]+=exits[j-delay]
        # The pending queue holds the most recent 'delay' increments, all not yet returned.
        pending=sum(exits[max(0,j-delay+1):j+1]) if delay else 0.
        cons=max(cons,abs(p.sum()+pending-1.))
        small=min(small,p.min());ceiling=max(ceiling,p[-1])
    return exits,raw,dict(mass_max_error=cons,min_mass=small,max_upper_node_mass=ceiling)

def backward(H,u,dt,h,raw,reward,track_reentry=True):
    n=len(H);steps=len(u);delay=round(HOLD/dt);reset=round(RESET/h)-1
    pbar=np.zeros(n);mbar=np.copy(reward);drive=np.zeros(steps)
    for j in range(steps-1,-1,-1):
        if j>=delay and track_reentry:mbar[j-delay]+=pbar[reset]
        up,down,du,dd=rates(H,u[j],h)
        # Transpose the two off-diagonals of the implicit Euler system.
        a=system(up,down,dt);at=np.zeros_like(a)
        at[1]=a[1];at[0,1:]=a[2,:-1];at[2,:-1]=a[0,1:]
        pbar[0]+=mbar[j]*dt*down[0]
        adj=solve_banded((1,1),at,pbar,check_finite=False)
        right=np.r_[adj[1:]-adj[:-1],0.]
        left=np.r_[-adj[0],adj[:-1]-adj[1:]]
        drive[j]=dt*(raw[j]@(du*right+dd*left)+mbar[j]*dd[0]*raw[j,0])
        pbar=adj
    return drive

def network(force,theta=(.035,.65,.495),n=320,dt=.0125,xmax=1.3,derivative=False,improper=False):
    amp,gamma,second=theta;beta=.35;T=42.
    x=xmax*np.arange(1,n+1)/n;h=xmax/n;H=force(x)
    t=(np.arange(round(T/dt))+.5)*dt
    pulse=np.sin(2*np.pi*t/14)+.5*np.cos(2*np.pi*t/5.25)
    first=.495+amp*pulse
    m1,raw1,q1=forward(H,first,dt,h,derivative)
    decay=np.exp(-beta*dt);prop=-np.expm1(-beta*dt)/(beta*dt)
    b=np.zeros(len(t)+1)
    for j in range(len(t)):b[j+1]=decay*b[j]+(gamma*prop*m1[j-1] if j>0 else 0.)
    wall=np.exp(b)
    # Only the positive transmitted values are consumed by the downstream cell.
    dlog=np.diff(np.log(wall))/dt
    nextdrive=second+.008*np.sin(2*np.pi*t/10.5)-dlog
    m2,raw2,q2=forward(H,nextdrive,dt,h,derivative)
    weight=.9+.5*np.sin(2*np.pi*t/11)+.2*t/T
    out=dict(objective=float(weight@m2),event_counts=[m1.sum(),m2.sum()],max_wall=wall.max(),min_wall=wall.min(),
        population_invariants=[q1,q2],first_by_six_time_units=m1.reshape(7,-1).sum(1).tolist(),
        second_by_six_time_units=m2.reshape(7,-1).sum(1).tolist(),base_theta=list(theta))
    if derivative:
        g2=backward(H,nextdrive,dt,h,raw2,weight,not improper)
        bbar=np.r_[g2/dt,0.]-np.r_[0.,g2/dt]
        g_gamma=0.;first_reward=np.zeros(len(t))
        for j in range(len(t)-1,-1,-1):
            if j>0:
                g_gamma+=bbar[j+1]*prop*m1[j-1]
                first_reward[j-1]+=bbar[j+1]*gamma*prop
            bbar[j]+=decay*bbar[j+1]
        g1=backward(H,first,dt,h,raw1,first_reward,not improper)
        out['gradient']=[float(g1@pulse),float(g_gamma),float(g2.sum())]
    return out
