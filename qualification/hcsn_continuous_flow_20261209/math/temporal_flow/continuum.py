"""Heat-kernel Volterra comparison. Independent of the ALE stepping code."""
import numpy as np
from scipy.special import ndtr,expit

DEFAULT=np.array([.35,.4,.9,1.1,.74,.166,-.18,.65])
NAMES=('D','r','c','L','a','d','offset','amplitude')
OUTPUTS=('rate','waiting','events','U','C','N')


def wall(p,t,T):
    q=p[6]+p[7]*(np.sin(2*np.pi*t/T)+.45*np.cos(4*np.pi*t/T))
    return -.35+.6*expit(q)


def emission(p,steps,T):
    D,r,c,L,a,d,offset,amp=p
    assert 0<d and .25<a<L
    time=np.linspace(0.,T,steps+1)
    b=wall(p,time,T)
    h=T/steps
    coef=1/np.sqrt(4*np.pi*D)
    # Integrate each piecewise-linear interpolant against (t-s)^(-1/2).
    # J(0)=0, so its endpoint coefficient is immaterial.
    k=np.arange(steps)
    u,v=np.sqrt(k+1.),np.sqrt(k)
    left=2/3*(u-v)**2*(u+2*v)*np.sqrt(h)
    right=2*(u-v)*np.sqrt(h)-left
    past=np.zeros(steps+1)
    past[1:]=left
    past[1:-1]+=right[1:]
    diagonal=coef*right[0]

    def heat(x,y,s):
        return (np.exp(-((x-y)**2)/(4*D*s))+np.exp(-((2*L-x-y)**2)/(4*D*s)))
    x=b[1:]
    s=time[1:]
    initial=coef/np.sqrt(s)*heat(x,a,s)
    J=np.zeros_like(time)
    for i in range(1,steps+1):
        # Multiply all surviving boundary kernels by sqrt(t_i - t_j).
        lag=time[i:0:-1]
        out=coef*(heat(b[i],b[:i],lag)*past[i:0:-1])@J[:i]
        limit=np.searchsorted(time,time[i]-d,side='left')
        if limit:
            lag2=time[i]-d-time[:limit]
            # This reset contribution vanishes to all orders at its cutoff.
            reset=h*coef*(heat(b[i],a,lag2)/np.sqrt(lag2))@J[:limit]
        else:reset=0.
        J[i]=(initial[i-1]+reset-out)/diagonal
    return time,J


def moments(p,b,y,t):
    """Rows of truncated active mass, U and N for reflected free starts y."""
    D,r,c,L,a,d=p[:6]
    k=np.sqrt(r/D)
    def psi(x):return np.cosh(k*(L-x))/np.cosh(k*(L-b))
    den=1-np.exp(-r*d)*psi(a)
    mid=(b+L)/2
    sd=np.sqrt(2*D*t)
    mass=0.
    U=0.
    N=0.
    for mu in (y,2*L-y):
        lo,hi=(b-mu)/sd,(L-mu)/sd
        P=ndtr(hi)-ndtr(lo)
        X=mu*P+sd/np.sqrt(2*np.pi)*(np.exp(-lo**2/2)-np.exp(-hi**2/2))
        def moment(beta):
            return np.exp(beta*mu+D*t*beta**2)*(ndtr(hi-beta*sd)-ndtr(lo-beta*sd))
        plus,minus=moment(k),moment(-k)
        sh=.5*(np.exp(k*mid)*minus-np.exp(-k*mid)*plus)
        ch=.5*(np.exp(k*L)*minus+np.exp(-k*L)*plus)
        mass+=P
        U+=(X-c*P+sh/(k*np.cosh(k*(L-b)/2)))/r
        N+=ch/(np.cosh(k*(L-b))*den)
    return np.stack((mass,U,N))


def rules(t,lo,hi):
    # Split each linear segment and use sqrt(hi-s) near the upper endpoint.
    x,w=np.polynomial.legendre.leggauss(8)
    knots=np.r_[lo,t[(t>lo)&(t<hi)],hi]
    u=np.sqrt(hi-knots)
    mid=(u[1:]+u[:-1])/2
    half=(u[:-1]-u[1:])/2
    v=mid[:,None]+half[:,None]*x
    wt=2*v*half[:,None]*w
    return hi-v.ravel()**2,wt.ravel(),v.ravel()**2


def terminal(p,steps,T=.8):
    D,r,c,L,a,d=p[:6]
    t,J=emission(p,steps,T)
    b=wall(p,T,T)
    active=moments(p,b,a,T)
    past,weight,dt=rules(t,0.,T)
    active-=moments(p,b,wall(p,past,T),dt)@(weight*np.interp(past,t,J))
    if T>d:
        prior,weight,dt=rules(t,0.,T-d)
        active+=moments(p,b,a,dt)@(weight*np.interp(prior,t,J))
    pending,wt,_=rules(t,max(0.,T-d),T)
    flow=wt*np.interp(pending,t,J)
    waiting=flow.sum()
    deferred=flow@np.exp(-r*(pending+d-T))
    k=np.sqrt(r/D)
    def value(x):
        return (x-c+np.sinh(k*((L+b)/2-x))/(k*np.cosh(k*(L-b)/2)))/r
    ha=np.cosh(k*(L-a))/np.cosh(k*(L-b))
    U=active[1]+deferred*value(a)
    C=U-value(b)*(active[0]+waiting)
    N=active[2]+deferred*ha/(1-np.exp(-r*d)*ha)
    return (np.array([J[-1],waiting,np.trapezoid(J,t),U,C,N]),
            float(active[0]+waiting-1.),float(J.min()))


def spectral(p,T):
    D,r,c,L,a,d=p[:6]
    assert T<d and p[7]==0.
    b=wall(p,0.,T)
    z=L-b
    omega=(np.arange(200)+.5)*np.pi/z
    return 2*D/z*np.sum(omega*np.sin(omega*(a-b))*np.exp(-D*T*omega**2))


def derivative(p,steps,h=2.e-5):
    return np.stack([(terminal(p+h*x,steps)[0]-terminal(p-h*x,steps)[0])/(2*h)
                    for x in np.eye(len(p))],axis=1)

