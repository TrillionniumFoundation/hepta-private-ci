"""Stationary He-Xiong kernel for HCSN, vectorized reference in float64.

See DERIVATION.md. x is the signed log-margin log(V / B). No numerical ODE
solve, quadrature or differentiation is used by the closed-form reference.
"""
from dataclasses import dataclass
import numpy as np
from scipy.special import log_ndtr


@dataclass(frozen=True)
class HX:
    m: float = 3.0
    r: float = 0.08
    delta: float = 0.02
    sigma: float = 0.23
    xi: float = 1.
    k: float = 0.01
    C: float = 6.
    P: float = 60.
    alpha: float = 0.6
    tax: float = 0.27

    def __post_init__(self):
        if (not all(np.isfinite(v) for v in vars(self).values())
            or min(self.m, self.r, self.delta, self.sigma, self.P) <= 0
            or min(self.xi, self.k, self.C) < 0
            or not (0 <= self.alpha <= 1 and 0 <= self.tax < 1)):
            raise ValueError("Invalid HX parameters")
        put = lambda key, value: object.__setattr__(self, key, value)
        q = self.r + self.xi*self.k
        a = (self.r - self.delta)/self.sigma**2 - 0.5
        z, h = np.sqrt(a*a + 2*np.array([self.r, q])/self.sigma**2)
        # Rationalize the small roots for the drift-dominated cases.
        g = z+a if a >= 0 else 2*self.r/(self.sigma**2*(z-a))
        l1 = 2*self.delta/(self.sigma**2*(g+1))
        eta = 1+l1
        u = self.sigma*np.sqrt(self.m)
        p = self.P/self.m
        w = self.C/(self.m*q)
        D = np.exp(-q*self.m)*(p-w)
        L = (1-self.tax)*self.C - np.expm1(-q*self.m)*(p-w)
        for key,val in dict(q=q,a=a,z=z,h=h,g=g,eta=eta,u=u,p=p,w=w,D=D,L=L).items():
            put(key,val)
        zero = np.float64(0.)
        U = self._pair(a, zero)
        T = self._pair(h, zero)
        den = self.delta/l1 + self.alpha/self.m*T[2]
        # B=bC*C+bP*P. Expose the exact derivatives.
        bP = (-np.expm1(-q*self.m)/eta + np.exp(-q*self.m)*U[2])/(self.m*den)
        bC = ((1-self.tax)/eta + T[2]/(self.m*q))/den - bP/q
        B = bP*self.P + bC*self.C
        if not np.isfinite(B) or B <= 0:
            raise ValueError("No positive stationary free-boundary candidate")
        J = w-self.alpha*B/self.m
        f0 = self.delta*B - (1-self.tax)*self.C + self.alpha*B/self.m - p
        f1 = self.delta*B - D*U[1] - J*T[1]
        E2 = -2*f0/self.sigma**2
        E3 = -2*a*E2 - 2*f1/self.sigma**2
        for key,val in dict(bP=bP,bC=bC,B=B,J=J,l1=l1,U0=U[3],T0=T[3],
                            E2=E2,E3=E3).items():
            put(key,val)

    def _pair(self, y, x, root=None):
        # h_y, derivative, and the two one-sided Green integrals.
        u, z, a = self.u, self.z if root is None else root, self.a
        gauss = np.exp(-a*x-.5*((x/u)**2+(y*u)**2))/np.sqrt(2*np.pi)
        def v(s):
            return np.exp((s-a)*x + log_ndtr(-x/u-s*u))
        vp, vm = v(y), v(-y)
        slope = (y-a)*vp + (-y-a)*vm - 2*gauss/u
        def lap(t):
            # Stable divided difference of exp((s-a)x+s²u²/2) Phi(-x/u-su).
            wt = np.exp((t-a)*x+.5*((t-y)*(t+y))*u**2 + log_ndtr(-x/u-t*u))
            def term(s, vs):
                d = t-s
                if abs(d)*max(1.,u) > 1.e-5:
                    return (vs-wt)/d
                # Includes q=r exactly. Cubic Taylor near coalescence.
                w = x+s*u*u
                k1 = w*vs-u*gauss
                k2 = u*u*vs+w*k1
                k3 = 2*u*u*k1+w*k2
                return -(k1+d*(.5*k2+d*k3/6))
            return term(y,vp)+term(-y,vm)
        return vp+vm, slope, lap(z), lap(-z)

    def raw(self, x):
        """Return E, E_x, F, F_x, G, G_x, d, d_x. At zero use right derivatives."""
        x = np.asarray(x,dtype=np.float64)
        if not np.all(np.isfinite(x)) or np.any(x>650):
            raise ValueError("Expected finite log-margin x <= 650")
        t = np.maximum(x,0)
        F, Fx, U, Ub = self._pair(self.a, t)
        G, Gx, T, Tb = self._pair(self.h, t)
        d = self.w + self.D*(1-F) - self.J*G
        dx = -self.D*Fx - self.J*Gx
        decay = np.exp(-self.g*t)
        cash = self.delta*self.B
        forward = (cash*np.exp(t)/self.l1 - self.L/self.eta
                   - self.D*U - self.J*T)
        backward = (cash*(np.expm1(t)-np.expm1(-self.g*t))/(1+self.g)
                    + self.L*np.expm1(-self.g*t)/self.g
                    - self.D*(decay*self.U0-Ub) - self.J*(decay*self.T0-Tb))
        norm = self.z*self.sigma**2
        E = (forward+backward)/norm
        Ex = (self.eta*forward-self.g*backward)/norm
        # Near the double zero avoid subtracting large opposite amounts.
        tiny = t < 1.e-5*min(1.,self.u,1/self.g,1/self.eta)
        E = np.where(tiny,t*t*(self.E2/2+t*self.E3/6),E)
        Ex = np.where(tiny,t*(self.E2+t*self.E3/2),Ex)
        return (E, Ex, np.where(t==0,1.,F), np.where(x<0,0.,Fx),
                np.where(t==0,1.,G), np.where(x<0,0.,Gx),
                np.where(t==0,self.alpha*self.B/self.m,d), np.where(x<0,0.,dx))

    def channels(self, x, risk="first_passage"):
        """C1 channels A, R and their log-margin derivatives Ax, Rx.

        Risk is the transformed first-hit probability or transformed
        normalized rollover credit loss. Raw F and loss are available in raw().
        """
        E, Ex, F, Fx, G, Gx, d, dx = self.raw(x)
        if risk=="shortfall":
            if (self.D+self.J <= 0 or min(self.p,self.w) < self.alpha*self.B/self.m):
                raise ValueError("Shortfall risk requires p,w >= recovery and d0>recovery")
            F, Fx = ((self.D*F+self.J*G)/(self.D+self.J),-dx/(self.D+self.J))
        elif risk!="first_passage":
            raise ValueError("Unknown risk mapping")
        return E/self.B, F*(2-F), Ex/self.B, 2*(1-F)*Fx
