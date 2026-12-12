"""History-only causal Volterra operator for the reflected model.

Each row maps initial cohort masses and earlier J values to current J,W,C,N.
The event equation is solved causally. Coefficients rely on current and past
wall coordinates. Local complex-step partials avoid differencing trajectories.
"""
from dataclasses import dataclass
import numpy as np
from scipy.special import erf,expit

COHORTS=np.array([.05,.10,.15])
DEFAULT_MASS=np.array([.04,.06,.08])
T=.8
EYE=np.eye(12)
OBS_NAMES=('J','waiting','C','N')
MAX=2.


def barrier(q):
    u=expit(q)
    return -.35+.6*u,.6*u*(1-u)


def row(i,dt,p,b,hist):
    """Coefficients on (active_0, wait_0[3], J_1,...,J_{i-1})."""
    D,r,c,L,a,d=p[:6]
    k=np.sqrt(r/D)
    eta=np.exp(-r*d)
    t=dt*i
    start=t-np.r_[0.,COHORTS]
    def phi(x):return np.cosh(k*(L-x))
    def g(x):return (x-c+np.sinh(k*(L-x))/k)/r
    def heat(x,y,time):
        u=4*D*time
        return (np.exp(-(x-y)**2/u)+np.exp(-(2*L-x-y)**2/u))/np.sqrt(np.pi*u)
    def released(time):
        v=np.zeros_like(time,dtype=np.result_type(p,b,hist,float))
        take=time.real>1.e-12
        v[take]=heat(b,a,time[take])
        return v
    def free(x,time):
        # Before release the discounted reset value persists. At zero the
        # free and unreleased values coincide for a launch from a.
        z=L-x
        u=2*np.sqrt(D*time)
        arg=z/u
        m=L-c-z*erf(arg)-u/np.sqrt(np.pi)*np.exp(-arg**2)
        A=k*z
        v=.5*np.exp(r*time)*(np.exp(A)*erf(arg+.5*k*u)+np.exp(-A)*erf(-arg+.5*k*u))
        return (m+v/k)/r
    def cohort(time):
        v=np.array(np.exp(r*time)*g(a),dtype=np.result_type(p,b,hist,float))
        take=time.real>1.e-12
        v[take]=free(a,time[take])
        return v
    pa=phi(a)
    den=phi(b)-eta*pa
    alpha=-np.tanh(.5*k*(L-b))/(r*k)
    Ub=g(b)+alpha*phi(b)
    z0=np.exp(r*start)*pa
    g0=cohort(start)
    w0=(start< -1.e-12).astype(float)
    if i==0:return np.stack((np.zeros(4),w0,g0+alpha*z0-Ub,z0/den))
    lag=np.arange(i-1,0,-1)*dt
    u,v=np.sqrt(np.arange(1,i+1)),np.sqrt(np.arange(i))
    left=2/3*(u-v)**2*(u+2*v)*np.sqrt(dt)
    right=2*(u-v)*np.sqrt(dt)-left
    diag=right[0]/np.sqrt(4*np.pi*D)
    old=heat(b,hist,lag)*np.sqrt(lag)*(left[:-1]+right[1:])[::-1]
    event=np.r_[released(start),dt*released(lag-d)-old]/diag
    # Waiting mass is the exact integral of the linear J interpolant on
    # [max(0,t-d),t]. Its derivative includes movement of the lower limit.
    wt=np.zeros(i+1,dtype=np.result_type(p,float))
    wt[1:i]=dt
    wt[0]=wt[-1]=.5*dt
    if t>d.real:
        j=int(np.floor((t-d.real)/dt))
        rem=t-d-j*dt
        wt[:j]=0.
        wt[j]=.5*dt-rem+rem**2/(2*dt)
        wt[j+1]-=rem**2/(2*dt)
    wait=np.r_[w0,wt[1:i]]+wt[-1]*event
    z=np.r_[z0,-dt*np.exp(r*lag)*(phi(hist)-eta*pa)]-.5*dt*den*event
    whole=np.r_[g0,dt*(cohort(lag-d)-free(hist,lag))]+.5*dt*(eta*g(a)-g(b))*event
    cost=whole+alpha*z
    cost[:4]-=Ub
    return np.stack((event,wait,cost,z/den))


def local(i,dt,p,b,hist,source):
    M=row(i,dt,p,b,hist)
    outputs=M@source
    h=1.e-27
    # Distinct old wall positions appear in disjoint columns of M.
    # Their simultaneous imaginary perturbations recover all local
    # derivatives, because they do not perturb this row's wall b.
    hist_grad=(row(i,dt,p,b,hist+1j*h).imag[:,4:]/h)*source[4:]
    own=(row(i,dt,p,b+1j*h,hist).imag/h)@source
    param=np.stack([(row(i,dt,p+1j*h*x,b,hist).imag/h)@source for x in EYE[:6]],axis=1)
    return outputs,(M[:,1:4]-M[:,[0]],M[:,4:],hist_grad,own,param)


@dataclass
class Trace:
    y:np.ndarray
    q:np.ndarray
    db:np.ndarray
    coeff:list
    rule:list
    prescribed:bool

    def jvp(self,p,w,q0,x):
        dq=np.zeros_like(self.q)
        dq[0]=q0
        dy=np.zeros_like(self.y)
        for i,(cohort,event,past,now,par) in enumerate(self.coeff):
            dy[i]=cohort@w+event@dy[1:i,0]+past@(self.db[1:i]*dq[1:i])
            dy[i]+=now*(self.db[i]*dq[i])+par@p[:6]
            if i==len(self.rule):continue
            if self.prescribed:
                dq[i+1]=x[i]
            else:
                a,u,g,c=self.rule[i]
                dq[i+1]=a*dq[i]+u@dy[i]+g@p+c*x[i]
        return dy,dq

    def vjp(self,by,bq,*,drop_events=False):
        by=by.copy()
        bq=bq.copy()
        p=np.zeros(12)
        w=np.zeros(3)
        x=np.zeros(len(self.rule))
        for i in range(len(self.rule),-1,-1):
            if i<len(self.rule):
                v=bq[i+1]
                if self.prescribed:
                    x[i]=v
                else:
                    a,u,g,c=self.rule[i]
                    x[i]=c*v
                    by[i]+=u*v
                    bq[i]+=a*v
                    p+=g*v
            cohort,event,past,now,par=self.coeff[i]
            w+=by[i]@cohort
            if not drop_events:by[1:i,0]+=by[i]@event
            bq[1:i]+=(by[i]@past)*self.db[1:i]
            bq[i]+=(by[i]@now)*self.db[i]
            p[:6]+=by[i]@par
        return p,w,bq[0],x


def simulate(p,w,q0,x,*,prescribed=False,derivative=True):
    n=len(x)
    dt=T/n
    D,r,c,L,a,d,tau,beta,gb,gC,gN,gJ=p
    if not (.25<a<L and D>0 and r>0 and d>COHORTS.max() and tau>0 and
            min(w)>=0. and sum(w)<=1. and d>dt):
        raise ValueError('domain')
    if derivative and abs(d/dt-round(d/dt))<1.e-9:
        raise ValueError('off-grid d required for derivatives')
    alpha=np.exp(-dt/tau)
    u=np.array([gJ,0.,gC,gN])
    q=np.zeros(n+1)
    q[0]=q0
    y=np.zeros((n+1,4))
    b=np.zeros_like(q)
    db=np.zeros_like(q)
    init=np.r_[1.-sum(w),w]
    coeff=[]
    rule=[]
    for i in range(n+1):
        b[i],db[i]=barrier(q[i])
        source=np.r_[init,y[1:i,0]]
        hist=b[1:i]
        if derivative:
            y[i],op=local(i,dt,p,b[i],hist,source)
            coeff.append(op)
        else:y[i]=row(i,dt,p,b[i],hist)@source
        if i==n:continue
        if prescribed:
            q[i+1]=x[i]
            rule.append(None)
            continue
        R=x[i]+beta+(gb-1)*b[i]+u@y[i]
        target=MAX*np.tanh(R/MAX)
        q[i+1]=alpha*q[i]+(1-alpha)*target
        gain=(1-alpha)*(1-(target/MAX)**2)
        g=np.zeros(12)
        g[6]=(q[i]-target)*alpha*dt/tau**2
        g[7:]=gain*np.r_[1.,b[i],y[i,[2,3,0]]]
        rule.append((alpha+gain*(gb-1)*db[i],gain*u,g,gain))
    return Trace(y,q,db,coeff,rule,prescribed)

