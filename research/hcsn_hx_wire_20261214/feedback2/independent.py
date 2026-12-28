"""Independent finite-difference solution in remaining maturity and log distance.

Only the post-switch formulas and constants are shared. No pre-switch hitting
integrals, convolutions, Green functions, or weighted pasting equation are used.
"""
import numpy as np
from scipy.linalg.lapack import dgttrf, dgttrs
from scipy.linalg import solve_banded
from scipy.optimize import brentq
from equilibrium import Contract


class FiniteDifference:
    def __init__(self,dx=.01,dt=.01,L=6.,c=Contract()):
        self.c,self.dx,self.dt = c,dx,dt
        self.x = np.arange(round(L/dx)+1)*dx
        self.t = np.arange(round(c.m/dt)+1)*dt
        self.lo = c.A/dx**2-c.mu/(2*dx)
        self.hi = c.A/dx**2+c.mu/(2*dx)
        # Exclude x=0. Impose a flat Neumann tail via a mirrored last point.
        n = len(self.x)-1
        self.lower = np.full(n-1,self.lo)
        self.lower[-1] += self.hi
        self.upper = np.full(n-1,self.hi)
        self.diagonal = -self.lo-self.hi
        self.bond_factor = self.factor(c.Q)
        self.risk_factor = self.factor(c.rate)

    def factor(self,q):
        # Two backward Euler half steps and subsequent Crank-Nicolson use
        # the same tridiagonal matrix.
        h = self.dt*.5
        args = dgttrf(-h*self.lower,np.full(len(self.x)-1,1-h*(self.diagonal-q)),-h*self.upper)
        if args[-1]:
            raise ArithmeticError('LAPACK factorization failed')
        return args[:-1]

    def post_source(self,B,panic=False):
        c = self.c
        y = self.x[None,1:]+np.log(B/c.B1)
        t = self.t[1:,None]
        fn = (lambda t:c.H(y,0.,t)[0]) if panic else (lambda t:c.debt1(y,t)[0])
        return c.rate*fn(t), c.rate*fn(self.dt*.5).ravel()

    def march(self,boundary,inflow,post,panic=False):
        c,h = self.c,self.dt*.5
        q = c.rate if panic else c.Q
        f = self.risk_factor if panic else self.bond_factor
        def solve(v):
            u,info = dgttrs(*f,v,overwrite_b=1)
            if info:
                raise ArithmeticError('LAPACK solve failed')
            return u
        s,half = post
        b = np.zeros(len(self.x)-1)+inflow
        b[0] += self.lo*boundary
        u = np.full_like(b,0. if panic else c.p)
        u = solve(u+h*(b+half))
        u = solve(u+h*(b+s[0]))
        for n in range(1,len(s)):
            v = (1+h*(self.diagonal-q))*u+h*(2*b+s[n-1]+s[n])
            v[1:] += h*self.lower*u[:-1]
            v[:-1] += h*self.upper*u[1:]
            u = solve(v)
        return np.r_[boundary,u]

    def compute(self,B,gain):
        c,x,dx = self.c,self.x,self.dx
        post = self.post_source(B)
        d = np.full_like(x,c.p)
        for i in range(120):
            new = self.march(c.b*B,(c.C+gain*c.psi(d[1:]))/c.m,post)
            if np.max(np.abs(d-new))<5.e-13:
                d = new
                break
            d = new
        else:
            raise ArithmeticError('CN nonlinear iteration failed')
        e1 = c.equity1_bounded(x+np.log(B/c.B1))[0]+B*np.exp(x)
        g = d-c.p-c.q*(c.C+gain*c.psi(d))+c.rate*e1
        f = g+c.delta*B*np.exp(x)
        upper = B*np.exp(x[-1])+(g[-1]-c.rate*B*np.exp(x[-1]))/c.rho
        M = np.array([np.full(len(x)-2,v) for v in (-self.hi,c.rho-self.diagonal,-self.lo)])
        rhs = f[1:-1].copy()
        rhs[-1] += self.hi*upper
        E = np.r_[0.,solve_banded((1,1),M,rhs),upper]
        return d,E,(4*E[1]-E[2])/(2*dx)

    def solve(self,gain=.4):
        c = self.c
        B = brentq(lambda b:self.compute(b,gain)[2],c.B1,2.15,xtol=2.e-13)
        d,E,res = self.compute(B,gain)
        F = self.march(1.,0.,self.post_source(B,True),True)
        return dict(B=B,d=d,E=E,F=F,A=E/(B+E),P=F*(2-F),slope=res)
