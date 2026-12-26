"""Two independent checks on variable-rate valuation and the contact condition."""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.linalg import solve_banded
from scipy.linalg.lapack import dgttrf,dgttrs
from scipy.optimize import brentq
from continuous import Model


class Nonuniform:
    """Different grid, direct maturity PDE, and one-sided equity contact slope."""
    def __init__(self,n=640,L=6.4,nt=200,c=Model()):
        self.c = c
        self.x = x = L*np.sinh(1.6*np.linspace(0.,1.,n+1))/np.sinh(1.6)
        self.nt,self.dt = nt,c.m/nt
        dl = np.diff(x)
        dr = np.r_[dl[1:],dl[-1]]
        self.a = a = (2*c.A-c.mu*dr)/(dl*(dl+dr))
        self.b = b = (2*c.A+c.mu*dl)/(dr*(dl+dr))
        self.lower = a[1:].copy()
        self.lower[-1] += b[-1]
        self.upper = b[:-1]
        self.diag = -a-b-c.Q(x[1:])
        tm = self.dt*.5
        fac = dgttrf(-tm*self.lower,1-tm*self.diag,-tm*self.upper)
        if fac[-1]:
            raise ArithmeticError('Tridiagonal factorization failed')
        self.factor = fac[:-1]
        self.w = np.linalg.solve((x[:4]/x[1])**np.arange(4.)[:,None],np.array([0.,1./x[1],0.,0.]))
        self.E_mat = np.stack([np.r_[0.,-b[:-2]],(a+b)[:-1]+c.rho(x[1:-1]),np.r_[-a[1:-1],0.]])

    def bond(self,B,coupon,p):
        t = self.dt*.5
        u = np.full_like(self.x[1:],p)
        s = coupon[1:]/self.c.m
        s[0] += self.a[0]*self.c.b*B
        def solve(z):
            new,flag = dgttrs(*self.factor,z,overwrite_b=1)
            if flag:
                raise ArithmeticError('Linear solve failed')
            return new
        u = solve(u+t*s)
        u = solve(u+t*s)
        for _ in range(self.nt-1):
            rhs = (1+t*self.diag)*u+2*t*s
            rhs[1:] += t*self.lower*u[:-1]
            rhs[:-1] += t*self.upper*u[1:]
            u = solve(rhs)
        return np.r_[self.c.b*B,u]

    def value(self,B,p,C,gain=0.):
        c,x = self.c,self.x
        d = np.full_like(x,p)
        for _ in range(100):
            coupon = C+gain*c.psi(d)
            new = self.bond(B,coupon,p)
            if gain==0. or np.max(np.abs(new-d))<1.e-12:
                d = new
                break
            d = new
        else:
            raise ArithmeticError('Feedback iteration failed')
        g = d-p-c.q*coupon
        rhs = (c.delta(x)*B*np.exp(x)+g)[1:-1]
        end = B*np.exp(x[-1])+g[-1]/c.rho(x[-1])
        rhs[-1] += self.b[-2]*end
        E = np.r_[0.,solve_banded((1,1),self.E_mat,rhs),end]
        return self.w@E[:4],E,d

    def solve(self,gain=.4):
        c = self.c
        B = brentq(lambda B:self.value(B,c.p,c.C_plus,gain)[0],.45,1.6,xtol=2.e-13)
        zero,one = (self.value(B,p,c.C_minus)[0] for p in [0.,1.])
        p2 = zero/(zero-one)
        _,E,d = self.value(B,c.p,c.C_plus,gain)
        _,E2,d2 = self.value(B,p2,c.C_minus)
        return dict(B=B,p2=p2,d=d,E=E,d2=d2,E2=E2)


def physical_residual(s,o,h=.0025):
    """Differentiate in the physical coordinates log(V), Y, and remaining maturity."""
    c,x,B = s.c,s.x,o['B']
    E = CubicSpline(x,np.stack([o['E'],o['E2']],axis=-1))
    C = np.stack([o['C'],np.full_like(x,c.C_minus)],axis=-1)
    d = np.stack([o['d'],o['d2']],axis=-1)
    g = CubicSpline(x,d-np.array([c.p,o['p2']])-c.q*C)
    coupon = CubicSpline(x,C)
    t = 1.35
    cash = {}
    for dt in (-h,0.,h):
        cash[dt] = CubicSpline(x,np.stack([
            s.op.at_horizon(t+dt,B,p,C[:,j]) for j,p in enumerate([c.p,o['p2']])],axis=-1))
    eql = []
    debt = []
    dropped = []
    for px in [.095,.185,.32,.64,1.16]:
        for y in [-1.,-.32,0.,.57,1.]:
            ell = np.log(B*np.cosh(y))+px
            v = c.v(px)
            t0 = np.tanh(y)
            def val(fn,dl=0.,dy=0.):
                a = y+dy
                q = ell+dl-np.log(B*np.cosh(a))
                return np.dot(np.exp([a,-a])/2,fn(q))
            def L(fn,mix=True):
                u = val(fn)
                dl = (val(fn,h)-val(fn,-h))/(2*h)
                dll = (val(fn,h)-2*u+val(fn,-h))/h**2
                dyy = (val(fn,0.,h)-2*u+val(fn,0.,-h))/h**2
                dly = (val(fn,h,h)-val(fn,h,-h)-val(fn,-h,h)+val(fn,-h,-h))/(4*h*h)
                return ((c.mu+v*(1-t0*t0))*dl+(c.A+v*t0*t0)*dll
                        +2*v*t0*dly*mix+v*dyy)
            eql.append(L(E)-c.r*val(E)+c.delta(px)*np.exp(ell)+val(g))
            dropped.append(L(E,False)-c.r*val(E)+c.delta(px)*np.exp(ell)+val(g))
            dt = (val(cash[h])-val(cash[-h]))/(2*h)
            debt.append(L(cash[0])-(c.r+c.liquidity)*val(cash[0])+val(coupon)/c.m-dt)
    return dict(n_points=len(eql),step=h,max_abs_equity=np.max(np.abs(eql)),
                max_abs_bond=np.max(np.abs(debt)),missing_mixed_term=np.max(np.abs(dropped)))


class Bridge:
    """Poisson product for the variable discount and exact segment survival."""
    def __init__(self,c=Model(),seed=20261214):
        self.c = c
        self.rng = np.random.default_rng(seed)

    def samples(self,x0,t):
        c,rng = self.c,self.rng
        # For X>0 the rate in excess of its tail limit is eps*(1-tanh X).
        count = rng.poisson(c.eps*t)
        y = np.empty_like(t)
        wt = np.empty_like(t)
        for k in range(count.max()+1):
            ids = np.flatnonzero(count==k)
            if not len(ids):
                continue
            u = t[ids]
            events = np.sort(rng.random((k,len(ids))),axis=0)*u
            v = np.full_like(u,x0)
            prev = np.zeros_like(u)
            factor = np.ones_like(u)
            for j,next_time in enumerate([*events,u]):
                h = next_time-prev
                z = v+c.mu*h+c.sigma*np.sqrt(h)*rng.standard_normal(len(ids))
                area = np.maximum(v,0.)*np.maximum(z,0.)/(c.A*h)
                factor *= -np.expm1(-area)
                if j<k:
                    factor *= np.tanh(np.maximum(z,0.))
                v,prev = z,next_time
            y[ids],wt[ids] = np.maximum(v,0.),factor
        return y,wt

    def verify(self,s,o,x0=.32,N=500000):
        # Interpolate the candidate continuous functions only at sampled endpoints.
        # Every path starts at x0. No transition matrix or spectral weights are used.
        c,rng,B = self.c,self.rng,o['B']
        recovery = c.b*B
        Q0 = c.r+c.liquidity-c.v0-c.eps
        r0 = c.r-c.v0-c.eps
        z = CubicSpline(s.x,np.stack([o[k] for k in ('C','g','g2')],axis=-1))
        grid = int(round(x0/s.dx))
        assert abs(s.x[grid]-x0)<1.e-12
        u = c.m*rng.random(N)
        end,weight = self.samples(x0,u)
        at_m,surv = self.samples(x0,np.full(N,c.m))
        wc = (c.m*np.exp(-Q0*u)*weight)[:,None]
        cup = np.stack([z(np.minimum(end,s.x[-1]))[:,0],np.full(N,c.C_minus)],axis=-1)
        price = (recovery+(np.exp(-Q0*c.m)*surv)[:,None]*(np.array([c.p,o['p2']])-recovery)
                 +wc*(cup/c.m-recovery*c.Q(end)[:,None]))
        t = rng.exponential(1/r0,N)
        y,w = self.samples(x0,t)
        bounded = z(np.minimum(y,s.x[-1]))[:,1:]
        E = B*np.expm1(x0)+w[:,None]*(bounded+B*c.rho(y)[:,None])/r0
        stats = {}
        for j,k in enumerate(('d','d2','E','E2')):
            a = (price if j<2 else E)[:,j%2]
            target = o[k][grid]
            se = a.std(ddof=1)/np.sqrt(N)
            stats[k] = dict(mean=a.mean(),reference=target,standard_error=se,z=(a.mean()-target)/se)
        return dict(n=N,x=x0,stats=stats,above_grid_equity=int(np.sum(y>s.x[-1])),
                    above_grid_coupon=int(np.sum(end>s.x[-1])))
