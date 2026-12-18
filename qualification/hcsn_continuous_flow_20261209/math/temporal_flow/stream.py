"""Endogenous wall, full Volterra history and recomputed linear-memory adjoint."""
import numpy as np
from scipy.special import erf
from . import history as H,knot_v2 as K


class Rows:
    """No saved dense Jacobian rows. Read each one at most once per sweep."""
    def __init__(self,p,dt,initial,b,y):
        self.p,self.dt,self.initial,self.b,self.y=p.copy(),dt,initial,b,y

    def __getitem__(self,i):
        if i<0 or i>=len(self.y):raise IndexError(i)
        source=np.r_[self.initial,self.y[1:i,0]]
        return K.local(i,self.dt,self.p,self.b[i],self.b[1:i],source)[1]


def simulate(p,w,q0,x,*,prescribed=False,derivative=True):
    n=len(x)
    dt=H.T/n
    D,r,c,L,a,d,tau,beta,gb,gC,gN,gJ=p
    if not (.25<a<L and D>0 and r>0 and d>H.COHORTS.max() and tau>0 and
            min(w)>=0. and sum(w)<=1. and d>dt):
        raise ValueError('domain')
    alpha=np.exp(-dt/tau)
    u=np.array([gJ,0.,gC,gN])
    k=np.sqrt(r/D)
    eta=np.exp(-r*d)
    pa=np.cosh(k*(L-a))
    ga=(a-c+np.sinh(k*(L-a))/k)/r

    def gaussian_lag(s):
        mask=s>1.e-12
        inv=np.zeros_like(s)
        inv[mask]=1./(4*D*s[mask])
        return inv,np.sqrt(inv/np.pi)

    def released(s):
        out=ga*np.exp(r*s)
        active=s>1.e-12
        use=s[active]
        sig=2*np.sqrt(D*use)
        z=L-a
        arg=z/sig
        m=L-c-z*erf(arg)-sig/np.sqrt(np.pi)*np.exp(-arg**2)
        sh=.5*np.exp(r*use)*(np.exp(k*z)*erf(arg+.5*k*sig)+np.exp(-k*z)*erf(-arg+.5*k*sig))
        out[active]=(m+sh/k)/r
        return out

    # Quantities independent of the path, including the exact release-kink correction.
    init=np.r_[1.-sum(w),w]
    start=dt*np.arange(n+1)[:,None]-np.r_[0.,H.COHORTS]
    Z0=pa*np.exp(r*start)@init
    G0=released(start)@init
    W0=(start< -1e-12)@init
    initial_k,initial_h=gaussian_lag(start)
    initial_h*=init
    h=dt*np.arange(1,n)
    released_k,released_h=gaussian_lag(h-d)
    released_h*=dt
    reset=dt*released(h-d)+K.correction(n,dt,p)[::-1]
    age=d/dt-np.arange(1,n)
    capacity=dt*np.where(age<0,.5*np.maximum(age+1,0)**2,1-.5*np.maximum(1-age,0)**2)
    aa,bb=np.sqrt(np.arange(1,n+1)),np.sqrt(np.arange(n))
    left=2/3*(aa-bb)**2*(aa+2*bb)*np.sqrt(dt)
    right=2*(aa-bb)*np.sqrt(dt)-left
    diagonal=right[0]/np.sqrt(4*np.pi*D)
    inv=1/(4*D*h)
    scale=np.sqrt(4*D*h)
    sqrtpi=np.sqrt(np.pi)
    factor=(left[:-1]+right[1:])/np.sqrt(4*np.pi*D)
    decay=np.exp(r*h)
    offset=.5*k*scale

    q=np.zeros(n+1)
    q[0]=q0
    y=np.zeros((n+1,4))
    b=np.zeros_like(q)
    db=np.zeros_like(q)
    z=np.zeros_like(q)
    exp_own=np.zeros_like(q)
    exp_inv=np.zeros_like(q)
    B=np.zeros_like(q)
    rule=[]

    for i in range(n+1):
        b[i],db[i]=H.barrier(q[i])
        z[i]=L-b[i]
        exp_own[i]=np.exp(k*z[i])
        exp_inv[i]=np.exp(-k*z[i])
        phi=.5*(exp_own[i]+exp_inv[i])
        gb0=(b[i]-c+.5*(exp_own[i]-exp_inv[i])/k)/r
        B[i]=phi-eta*pa
        neg=-np.tanh(.5*k*z[i])/(r*k)
        x1=(b[i]-a)**2
        x2=(2*L-b[i]-a)**2
        f=initial_h[i]@(np.exp(-x1*initial_k[i])+np.exp(-x2*initial_k[i]))
        W=W0[i]
        Z=Z0[i]
        G=G0[i]
        if i>1:
            # Reverse past once as a view. Index 0 of every static array is lag 1.
            old=slice(i-1,0,-1)
            count=i-1
            J=y[old,0]
            old_z=z[old]
            kt=released_k[:count]
            al=inv[:count]
            launched=released_h[:count]*(np.exp(-x1*kt)+np.exp(-x2*kt))
            taken=factor[:count]*(np.exp(-(b[i]-b[old])**2*al)+np.exp(-(z[i]+old_z)**2*al))
            f+=(launched-taken)@J
            W+=capacity[:count]@J
            mult=decay[:count]
            Z-=dt*((B[old]*mult)@J)
            sig=scale[:count]
            arg=old_z/sig
            mean=L-c-old_z*erf(arg)-sig/sqrtpi*np.exp(-arg**2)
            plus=offset[:count]
            sh=.5*mult*(exp_own[old]*erf(arg+plus)+exp_inv[old]*erf(plus-arg))
            free_value=(mean+sh/k)/r
            G+=(reset[:count]-dt*free_value)@J
        rate=f/diagonal
        half=.5*dt*rate
        Z-=half*B[i]
        G+=half*(eta*ga-gb0)
        y[i]=[rate,W+half,G+neg*Z-(gb0+neg*phi),Z/B[i]]
        if i==n:continue
        if prescribed:
            q[i+1]=x[i]
            rule.append(None)
            continue
        R=x[i]+beta+(gb-1)*b[i]+u@y[i]
        target=H.MAX*np.tanh(R/H.MAX)
        q[i+1]=alpha*q[i]+(1-alpha)*target
        gain=(1-alpha)*(1-(target/H.MAX)**2)
        g=np.zeros(12)
        g[6]=(q[i]-target)*alpha*dt/tau**2
        g[7:]=gain*np.r_[1.,b[i],y[i,[2,3,0]]]
        rule.append((alpha+gain*(gb-1)*db[i],gain*u,g,gain))
    coeff=Rows(p,dt,init,b,y) if derivative else []
    return H.Trace(y,q,db,coeff,rule,prescribed)

