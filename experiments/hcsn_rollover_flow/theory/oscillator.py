"""Smooth two-state HCSN dynamics driven by the stationary He-Xiong channels."""
from dataclasses import dataclass, field
import numpy as np
from scipy.integrate import solve_ivp
from .hx import HX
from .contact import contact_channels, debt


@dataclass(frozen=True)
class Oscillator:
    kernel: HX = field(default_factory=HX)
    b: float = .28
    c: float = .25
    gain: float = .95
    eps: float = .03
    risk: str = "first_passage"

    def __post_init__(self):
        p = self.kernel
        if (min(self.b, self.gain, self.eps)<=0 or self.c<0
                or min(p.p,p.w) < p.alpha*p.B/p.m):
            raise ValueError("Oscillator requires positive scales and an admissible HX kernel")

    def channels(self,x):
        if self.risk=="aggregate":
            return contact_channels(self.kernel,x)
        return self.kernel.channels(x,self.risk)

    def terms(self, x):
        A, R, Ax, Rx = self.channels(x)
        k = 1+self.c*A/(1+A)
        kx = self.c*Ax/(1+A)**2
        return k, self.gain*R, kx, self.gain*Rx

    def rhs(self, t, state):
        x, h = state[:2]
        k, y, kx, yx = self.terms(x)
        return np.array([-k*(x-self.b)-y+h,self.eps*(y-h)])

    def jacobian(self,x):
        k, _, kx, yx = self.terms(x)
        return np.array([[-k-kx*(x-self.b)-yx, 1],[self.eps*yx, -self.eps]])

    def equilibrium(self):
        k, y, _, yx = self.terms(self.b)
        return np.array([self.b,y]),self.jacobian(self.b),-self.gain*(k+self.eps)/yx

    def simulate(self, end=320., initial=None, rtol=1e-8, atol=1e-10):
        if initial is None:
            initial = self.equilibrium()[0]+[.01,0.]
        def crossing(t,s):
            return s[0]-self.b
        crossing.direction=1.
        def threshold(t,s):
            return s[0]
        out = solve_ivp(self.rhs, (0.,end), initial, method="DOP853",
                        dense_output=True, events=(crossing,threshold),
                        rtol=rtol,atol=atol,max_step=.5)
        if not out.success:
            raise RuntimeError(out.message)
        return out

    def measure(self, out, samples=8192):
        """Diagnostics on the last upward b-to-b return, not a cycle proof."""
        if len(out.t_events[0])<3:
            raise ValueError("Too few full returns")
        a,b = out.t_events[0][-2:]
        t = np.linspace(a,b,samples+1)
        x,h = out.sol(t)
        k,y,kx,yx = self.terms(x)
        divergence = -k-kx*(x-self.b)-yx-self.eps
        log_multiplier = (b-a)*(divergence[:-1]+divergence[1:]).mean()/2
        return dict(period=b-a,period_change=(b-a)-(a-out.t_events[0][-3]),
                    x_min=x.min(),x_max=x.max(),h_min=h.min(),h_max=h.max(),
                    section_error=abs(h[-1]-h[0]), log_multiplier=log_multiplier,
                    risk_min=y.min()/self.gain,risk_max=y.max()/self.gain,
                    threshold_crossings=int(((out.t_events[1]>=a)&(out.t_events[1]<b)).sum()))

    def hopf(self):
        """Local derivatives at x=b. Lyapunov coefficient in physical time."""
        p = self.kernel
        x = self.b
        A,R,Ax,Rx = self.channels(x)
        E,Ex,F,Fx,G,Gx,d,dx = p.raw(x)
        Exx = (2*(p.r*E - p.delta*p.B*np.exp(x)
                  +(1-p.tax)*p.C+p.p-d)/p.sigma**2 - 2*p.a*Ex)
        Exxx = (2*(p.r*Ex-p.delta*p.B*np.exp(x)-dx)/p.sigma**2-2*p.a*Exx)
        k = 1+self.c*A/(1+A)
        kx = self.c*Ax/(1+A)**2
        kxx = self.c*(Exx/p.B/(1+A)**2 - 2*Ax**2/(1+A)**3)
        kxxx = self.c*(Exxx/p.B/(1+A)**2 - 6*Ax*Exx/p.B/(1+A)**3
                        +6*Ax**3/(1+A)**4)
        def partials(y):
            from scipy.special import log_ndtr
            s=np.array([y,-y])
            z = np.exp((s-p.a)*x+log_ndtr(-x/p.u-s*p.u))
            g = np.exp(-p.a*x-.5*((x/p.u)**2+(y*p.u)**2))/(p.u*np.sqrt(2*np.pi))
            h = p.a+x/p.u**2
            z1=(s-p.a)*z-g
            z2=(s-p.a)*z1+h*g
            z3=(s-p.a)*z2+(1/p.u**2-h*h)*g
            return np.array([z.sum(),z1.sum(),z2.sum(),z3.sum()])
        v = partials(p.a)
        if self.risk=="shortfall":
            v=(p.D*v+p.J*partials(p.h))/(p.D+p.J)
        H,H1,H2,H3 = v
        Rxx=2*((1-H)*H2-H1**2)
        Rxxx=2*((1-H)*H3-3*H1*H2)
        if self.risk=="aggregate":
            V,Vx,Vinf=debt(p,x)
            Vxx=2*(p.q*V-p.C-p.p+d)/p.sigma**2-2*p.a*Vx
            Vxxx=2*(p.q*Vx+dx)/p.sigma**2-2*p.a*Vxx
            Rxx,Rxxx=-Vxx/Vinf,-Vxxx/Vinf
        gc=-(k+self.eps)/Rx
        d1=2*kx+gc*Rxx
        d2=3*kxx+gc*Rxxx
        l1=(-d2+d1*2*kx/k)/16
        return dict(gain_critical=gc,omega=np.sqrt(self.eps*k),
                    trace_slope=-Rx,lyapunov=l1,
                    k2=kxx,k3=kxxx,r2=Rxx,r3=Rxxx)
