"""Stationary pre/post-switch debt, optimal equity stopping and BP sensitivities."""
from dataclasses import dataclass, asdict
import numpy as np
from scipy.special import ndtr, roots_legendre
from scipy.integrate import simpson, cumulative_simpson
from scipy.fft import rfft, irfft, next_fast_len
from scipy.optimize import brentq

@dataclass(frozen=True)
class Contract:
    r: float = .08
    delta: float = .04
    sigma: float = .30
    m: float = 2.
    R: float = .11
    alpha: float = .60
    tax: float = .27
    C1: float = .10
    P1: float = 1.
    C: float = .24
    P: float = 1.30
    rate: float = .07
    scale: float = .50

    def __post_init__(self):
        A = self.sigma**2 / 2
        mu = self.r - self.delta - A
        a = mu / (2*A)
        for k, v in dict(A=A, mu=mu, a=a, q=1-self.tax, Q=self.R+self.rate,
                         rho=self.r+self.rate, p=self.P/self.m, p1=self.P1/self.m,
                         c1=self.C1/self.m, b=self.alpha/self.m).items():
            object.__setattr__(self, k, v)
        k1, eta1 = self.roots(self.r)
        k, eta = self.roots(self.rho)
        # Solve post-switch pasting via weighted first-hit moments.
        D = (self.p1-self.c1/self.R)*np.exp(-self.R*self.m)
        K = self.q*self.C1+(self.p1-self.c1/self.R)*(1-np.exp(-self.R*self.m))
        M0 = self.moment(0.,eta1)
        MR = self.moment(self.R,eta1)
        B1 = (K+D*M0+self.c1/self.R*MR)/(self.delta*eta1/(eta1-1)+self.b*MR)
        for key,v in dict(k1=k1, eta1=eta1, k=k, eta=eta, D=D, K=K, B1=B1).items():
            object.__setattr__(self,key,v)

    def roots(self,q):
        z = np.sqrt(self.a**2+q/self.A)
        return self.a+z,z-self.a

    def moment(self,q,eta):
        # eta * integral exp(-eta x) H_q(x,m) dx, including the resonant case.
        s = self.sigma*np.sqrt(self.m)
        z = np.sqrt(self.a**2+q/self.A)
        ans = 0.
        for w in (z,-z):
            t = eta+self.a+w
            if abs(t)<1.e-10:
                ans += s*(w*s*ndtr(w*s)+np.exp(-.5*(w*s)**2)/np.sqrt(2*np.pi))
            else:
                ans += (ndtr(w*s)-np.exp(.5*(s*t)**2-t*w*s*s)*ndtr((w-t)*s))/t
        return eta*ans

    def H(self,x,q,t=None):
        """First-hit transform and derivative in initial log distance."""
        t = self.m if t is None else t
        s = self.sigma*np.sqrt(t)
        z = np.sqrt(self.a**2+q/self.A)
        u = np.exp(-(self.a+z)*x)*ndtr(z*s-x/s)
        v = np.exp(-(self.a-z)*x)*ndtr(-z*s-x/s)
        w = np.exp(-q*t-.5*((x+self.mu*t)/s)**2)/(s*np.sqrt(2*np.pi))
        return u+v, -(self.a+z)*u-(self.a-z)*v-2*w

    def debt1(self,x,t=None):
        t = self.m if t is None else t
        f,fx = self.H(x,0.,t)
        h,hx = self.H(x,self.R,t)
        c = self.c1/self.R
        D = (self.p1-c)*np.exp(-self.R*t)
        return c+D*(1-f)+(self.b*self.B1-c)*h, -D*fx+(self.b*self.B1-c)*hx

    def equity1_bounded(self,x):
        """Return E1(x) - B1 exp(x) and its derivative. Requires x >= 0, R != r."""
        L = np.exp(-self.k1*x)
        Lx = -self.k1*L
        Hr,Hrx = self.H(x,self.r)
        def J(q):
            H,Hx = self.H(x,q)
            u = np.exp((self.r-q)*self.m)
            return (H+u*(L-Hr)-L)/(self.r-q), (Hx+u*(Lx-Hrx)-Lx)/(self.r-q)
        J0,J0x = J(0.)
        JR,JRx = J(self.R)
        Q = self.b*self.B1-self.c1/self.R
        return (-self.B1*L-self.K*(1-L)/self.r-self.D*J0+Q*JR,
                (self.K/self.r-self.B1)*Lx-self.D*J0x+Q*JRx)

    def psi(self,d):
        return d/(1+d/self.scale)

    def psi_d(self,d):
        return 1/(1+d/self.scale)**2


class Solver:
    """Independent of the repository's lookup tables. Grid in x = log(V/B)."""
    def __init__(self, dx=.005, L=12., nt=180, c=Contract()):
        self.c = c
        self.dx = dx
        self.x = x = np.arange(round(L/dx)+1)*dx
        self.w = np.exp(-c.eta*x)
        self.F,_ = c.H(x,0.)
        self.H,_ = c.H(x,c.Q)
        self.S = (1-self.H-np.exp(-c.Q*c.m)*(1-self.F))/c.Q
        # The killed finite-time resolvent is a free convolution on an odd extension.
        n = len(x)-1
        self.n = n
        self.nfft = next_fast_len(6*n+1)
        z = np.sqrt(c.a**2+c.Q/c.A)
        s = c.sigma*np.sqrt(c.m)
        y = np.abs(np.arange(-2*n,2*n+1))*dx
        U = (np.exp(-z*y)*ndtr(z*s-y/s)-np.exp(z*y)*ndtr(-z*s-y/s))/(z*c.sigma**2)
        self.U = rfft(U,self.nfft)
        self.drift = np.exp(c.a*x)
        self.mass = self._raw(np.ones_like(x))
        # Subtract the t=0 payoff before integrating the hitting-time density.
        t,w = roots_legendre(nt)
        self.t = c.m*((1+t)/2)**2
        self.tw = w*c.m*(1+t)/2

    def _raw(self,u):
        v = u*self.drift
        v = v.copy()
        v[-1] *= .5
        conv = irfft(self.U*rfft(np.r_[-v[:0:-1],0.,v[1:]],self.nfft),self.nfft)
        return self.dx*conv[3*self.n:4*self.n+1]/self.drift

    def K(self,u):
        # Integrate the constant exactly. Euler-Maclaurin correction at the origin.
        v = self.S*u+self._raw(u)-self.mass*u+self.dx**2/12*self.H/self.c.A*(u[0]-u)
        v[0] = 0.
        return v

    def hit_integral(self,q,h0,h,derivative=False):
        c,x,t = self.c,self.x,self.t
        H,Hx = c.H(x,q)
        ans = H*h0
        slope = Hx*h0
        mask = x<4.
        y = x[mask,None]
        density = np.exp(-.5*(y+c.mu*t)**2/(c.sigma**2*t)-q*t)/(np.sqrt(2*np.pi)*c.sigma*t**1.5)
        a = (h-h0)*self.tw
        ans[mask] += (y*density) @ a
        if derivative:
            slope[mask] += (density*(1-y*(y+c.mu*t)/(c.sigma**2*t))) @ a
        return ans,slope

    def base(self,B,grad=False):
        """New debt before feedback and partial B derivative at fixed x."""
        c = self.c
        z = np.log(B/c.B1)
        if z < -1.e-12:
            raise ValueError('Post-switch continuation requires B >= B1')
        y = self.x+z
        rem = c.m-self.t
        post,post_x = c.debt1(y)
        at,at_x = c.debt1(z)
        tail,tail_x = c.debt1(z,rem)
        h = self.hit_integral(c.Q,c.b*B-at,c.b*B-tail)[0]
        D = ((c.p-c.p1)*np.exp(-c.Q*c.m)*(1-self.F)+(c.C-c.C1)*self.S/c.m+post+h)
        if not grad:
            return D
        hB = self.hit_integral(c.Q,c.b-at_x/B,c.b-tail_x/B)[0]
        return D, post_x/B+hB

    def debt(self,base,gain,frozen=False):
        c = self.c
        d = base
        for i in range(120):
            z = c.psi(d)
            new = base+gain/c.m*(self.S*z if frozen else self.K(z))
            if np.max(np.abs(new-d))<3.e-14:
                return new,i+1
            d = new
        raise ArithmeticError('Debt did not converge')

    def tangent(self,d,gain,source):
        c = self.c
        ans = source
        psid = c.psi_d(d)
        for i in range(120):
            new = source+gain/c.m*self.K(psid*ans)
            if np.max(np.abs(new-ans))<3.e-14:
                return new
            ans = new
        raise ArithmeticError('Linearized debt did not converge')

    def moment(self,B,g):
        c = self.c
        return (c.delta+c.rate)*B/(c.eta-1)+simpson(self.w*g,dx=self.dx)

    def residual(self,B,gain,frozen=False):
        c = self.c
        d,_ = self.debt(self.base(B),gain,frozen)
        g = d-c.q*(c.C+gain*c.psi(d))-c.p+c.rate*c.equity1_bounded(self.x+np.log(B/c.B1))[0]
        return self.moment(B,g)

    def equity(self,B,g):
        c,x = self.c,self.x
        left = np.exp(-c.k*x)
        fwd = left*cumulative_simpson(g/left,dx=self.dx,initial=0.)
        bwd = cumulative_simpson((g*self.w)[::-1],dx=self.dx,initial=0.)[::-1]/self.w
        normalizer = c.A*(c.eta+c.k)
        homogeneous = B*(np.exp(x)-left)
        E = homogeneous + (fwd+bwd-left*bwd[0])/normalizer
        Ex = B*(np.exp(x)+c.k*left)+(-c.k*fwd+c.eta*bwd+c.k*left*bwd[0])/normalizer
        return E,Ex

    def panic(self,B):
        c = self.c
        z = np.log(B/c.B1)
        F,Fx = c.H(self.x+z,0.)
        at,at_x = c.H(z,0.)
        tail,tail_x = c.H(z,0.,c.m-self.t)
        h,hx = self.hit_integral(c.rate,1-at,1-tail,True)
        hB = self.hit_integral(c.rate,-at_x/B,-tail_x/B)[0]
        return F+h,Fx+hx,Fx/B+hB

    def solve(self,gain=.4,frozen=False):
        c,x = self.c,self.x
        Bmax = min(c.C/(c.alpha*c.Q),c.P/c.alpha)
        B = brentq(lambda b:self.residual(b,gain,frozen), c.B1,Bmax,xtol=4.e-15)
        base,baseB = self.base(B,True)
        d,steps = self.debt(base,gain,frozen)
        C = c.C+gain*c.psi(d)
        e1,e1x = c.equity1_bounded(x+np.log(B/c.B1))
        g = d-c.q*C-c.p+c.rate*e1
        E,Ex = self.equity(B,g)
        F,Fx,FB = self.panic(B)
        out = dict(B=B,d=d,C=C,E=E,Ex=Ex,F=F,Fx=Fx,A=E/(E+B),P=F*(2-F),
                   F_B=FB,g=g,steps=steps,base=base)
        if frozen:
            return out
        dB = self.tangent(d,gain,baseB)
        dg = self.tangent(d,gain,self.K(c.psi(d))/c.m)
        factor = 1-c.q*gain*c.psi_d(d)
        gB = factor*dB+c.rate*e1x/B
        gg = factor*dg-c.q*c.psi(d)
        I_B,I_g = self.moment(1.,gB),self.moment(0.,gg)
        Bg = -I_g/I_B
        Et = self.equity(Bg,gg+Bg*gB)[0]
        Ax = Ex*B/(B+E)**2
        Px = 2*(1-F)*Fx
        Ag = (B*Et-E*Bg)/(B+E)**2
        Pg = 2*(1-F)*FB*Bg
        out.update(Bg=Bg,I_B=I_B,I_g=I_g,Ax=Ax,Px=Px,Ag=Ag,Pg=Pg,
                   Ag_at_V=Ag-Ax*Bg/B,Pg_at_V=Pg-Px*Bg/B,
                   d_total=dg+Bg*dB, E_total=Et)
        return out
