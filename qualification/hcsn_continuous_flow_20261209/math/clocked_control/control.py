"""One free parameter per sweep. All costs and streams are fixed by family."""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq


def phi(x):return np.cosh(1.-x)


def bump(x):
    """Return g and g''. Smooth, fixed, and zero outside [.05,.55]."""
    q=np.asarray((np.asarray(x)-.05)/.5)
    y=np.zeros_like(q)
    ddy=np.zeros_like(q)
    mask=(q>0.)&(q<1.)
    u=q[mask]
    w=u*(1-u)
    z=1./w
    with np.errstate(under='ignore',over='ignore',invalid='ignore'):
        g=-.0004*np.exp(4.-z)
        d=(1-2*u)**2
        gg=g*(d*z**4-2*z**2-2*d*z**3)/(.5**2)
    y[mask]=g
    ddy[mask]=np.where(z>700.,0.,gg)
    return y,ddy


@dataclass(frozen=True)
class Channel:
    C:float
    scale:float
    K:float
    extra:float=0.

    def u(self,x):
        return self.C+.5*self.scale*(1.-x)**2+self.extra*bump(x)[0]

    def stream(self,x):
        g,ddg=bump(x)
        return self.C+self.scale*(.5*(1.-x)**2-1.)+self.extra*(g-ddg)

    def smooth(self,b):
        if np.max(b)>=.05:raise ValueError('wall outside the certified branch')
        z=1.-b
        return -self.scale*z/np.sinh(z)

    def smooth_prime(self,b):
        z=1.-b
        return self.scale*(np.sinh(z)-z*np.cosh(z))/np.sinh(z)**2

    def continuation(self,x,b):
        return self.u(x)+self.smooth(b)*phi(x)

    def fee(self,b,a,eta):
        return self.continuation(b,b)-eta*self.continuation(a,b)

    def solve(self,a,eta):
        return brentq(lambda b:self.fee(b,a,eta)-self.K,-.65,.049,xtol=1e-14)

    def policy(self,x,b,a,eta):
        """Any prescribed threshold, without imposing smooth fit."""
        y=np.maximum(x,b)
        C=(self.K+eta*self.u(a)-self.u(b))/(phi(b)-eta*phi(a))
        return self.u(y)+C*phi(y)

    def gap(self,x,b_star,b,a,eta):
        if x<max(b_star,b):raise ValueError('evaluation point must be in continuation')
        return phi(x)*(self.continuation(b_star,b_star)-self.continuation(b,b_star))/(phi(b)-eta*phi(a))

    def slopes(self,b,a,eta):
        top=phi(b)-eta*phi(a)
        denom=top*self.smooth_prime(b)
        Va=self.continuation(a,b)
        if not a>.55:raise ValueError('reset must lie above bump')
        space=-self.scale*(1-a)-self.smooth(b)*np.sinh(1-a)
        return np.array([Va/denom,eta*space/denom])

    def curvature(self,x,b,a,eta):
        """Coefficient of squared boundary displacement in policy regret."""
        return phi(x)*self.smooth_prime(b)*(-np.sinh(1-b))/(2*(phi(b)-eta*phi(a)))


def family(name):
    if name=='delay':
        return Channel(2.,1.,.285),Channel(2.6,1.3,1.3*.285,1.)
    if name=='reset':
        return Channel(.5,1.,.014),Channel(2.,1.3,1.3*.014+.2*1.35,1.)
    if name=='cross':
        return tuple(Channel(C,1.,Channel(C,1.,0.).fee(-.2,.72,.8)) for C in (.5,2.))
    raise ValueError(name)


def physical(name,t):
    return (t,.8) if name=='reset' else (.72,t)

