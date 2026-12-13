"""An independent binary64 midpoint implementation and checks without CUDA or lookup."""
import numpy as np
from sequence.quote import KAPPA, CENTER, GAIN
from moving.kernel import Moving

family = Moving(kappa=KAPPA)
eps=.0135
initial=GAIN*family.channels(CENTER)[1]


def run(u,dt,rho,upstream):
    def rhs(s,h):
        a,r,da,dr=family.channels(CENTER+s)
        k=1+.25*a/(1+a)
        r=GAIN*r
        force=-s*k-r*rho+h+current
        return force,r*rho-h,(s,k+.25*s*da/(1+a)**2,r,GAIN*dr,force)
    s,h=dt*0,rho*initial
    cache=[]
    score=0.
    for current,g in zip(u,upstream):
        f,p,first=rhs(s,h)
        fm,pm,second=rhs(s+.5*dt*f,h+.5*eps*p)
        s,h=s+dt*fm,h+eps*pm
        score+=np.dot(np.expm1(s),g)
        cache.append((first,second,g*np.exp(s)))
    # Pull each of the two vector-field evaluations back separately.
    a,b,dd,dp=0.,0.,0.,0.
    grad=[]
    for first,second,direct in cache[::-1]:
        a=a+direct
        _,k,r,dr,f=second
        dd+=a*f
        z=dt*a
        dh=z-eps*b
        dp-=dh*r
        ds=-k*z-dh*rho*dr
        _,k,r,dr,f=first
        dd+=.5*ds*f
        q=.5*dt*ds
        w=q-.5*eps*dh
        dp-=w*r
        a=a+ds-q*k-w*rho*dr
        b=b+dh+w
        grad.append(z+q)
    return score,(np.array(grad[::-1]),dd,dp+b*initial)


def check():
    # Pack independent directions into parallel lanes to keep the check small.
    rng=np.random.default_rng(501731)
    x=(rng.uniform(-.65,.65,(72,24)),rng.uniform(.23,.70,24),
       np.r_[np.full(8,.6),np.ones(8),rng.uniform(.4,1.05,8)])
    upstream=rng.normal(size=x[0].shape)/np.sqrt(x[0].size)
    all_x,all_g=[],[]
    for i in range(4):
        v=[rng.normal(size=a.shape) if j==i or i==3 else a*0 for j,a in enumerate(x)]
        args=[tuple(a+q*b for a,b in zip(x,v)) for q in (-2e-6,-1e-6,1e-6,2e-6)]
        all_x+=args
        all_g.append(v)
    _,g=run(*x,upstream)
    # Independently vectorize the forward-only finite differences.
    U,d,r=map(lambda a:np.stack(a),zip(*all_x))
    s=d*0
    h=r*initial
    out=np.zeros(len(d))
    def step(y,z):
        a,risk,_,_=family.channels(y+CENTER)
        return d*(u-y*(1+.25*a/(1+a))-r*(GAIN*risk)+z),eps*(r*(GAIN*risk)-z)
    for u,z in zip(U.swapaxes(0,1),upstream):
        f,p=step(s,h)
        f,p=step(s+f/2,h+p/2)
        s,h=s+f,h+p
        out+=np.expm1(s)@z
    diff=out.reshape(4,4)@np.array([1,-8,8,-1])/12.e-6
    adj=np.array([sum(np.sum(d*v) for d,v in zip(g,vs)) for vs in all_g])
    err=np.abs(diff-adj)/(1+np.abs(adj))
    print("Midpoint scaled central differences, drive / step / gain / mixed",err)
    assert np.max(err)<3.e-6


if __name__=="__main__":
    check()
