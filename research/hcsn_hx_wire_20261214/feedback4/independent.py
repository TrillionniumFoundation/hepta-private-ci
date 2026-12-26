"""Independent maturity PDE and direct first-hit quadrature for the four pastes."""
import numpy as np
from scipy.linalg.lapack import dgttrf,dgttrs
from scipy.linalg import solve_banded
from scipy.special import roots_legendre
from scipy.interpolate import CubicSpline
from loss import Model


class TimeStepper:
    """Uniform log-price Crank-Nicolson. Use the full line for the default-free twin."""
    def __init__(self,c,dx,dt,n,killed):
        self.nt = round(c.m/dt)
        self.dt = dt
        self.lo = c.A/dx**2-c.mu/(2*dx)
        self.hi = c.A/dx**2+c.mu/(2*dx)
        self.killed = killed
        self.diag = -self.lo-self.hi-c.Q
        self.a = np.full(n-1,self.lo)
        self.b = np.full(n-1,self.hi)
        self.a[-1] += self.hi
        if not killed:
            self.b[0] += self.lo
        h = dt/2
        fac = dgttrf(-h*self.a,np.full(n,1-h*self.diag),-h*self.b)
        if fac[-1]:
            raise ArithmeticError('Tridiagonal factorization failed')
        self.fac = fac[:-1]

    def __call__(self,p,flow,beta=0.):
        h = self.dt/2
        g = flow[1:].copy() if self.killed else flow
        if self.killed:
            g[0] += beta*self.lo
        v = np.full_like(g,p)
        def solve(w):
            a,info = dgttrs(*self.fac,w,overwrite_b=1)
            if info:
                raise ArithmeticError('Tridiagonal solve failed')
            return a
        v = solve(v+h*g)
        v = solve(v+h*g)
        for _ in range(self.nt-1):
            z = (1+h*self.diag)*v+2*h*g
            z[1:] += h*self.a*v[:-1]
            z[:-1] += h*self.b*v[1:]
            v = solve(z)
        return np.r_[beta,v] if self.killed else v


class Maturity:
    """Solve the two contact slopes directly, without the continuous functionals."""
    def __init__(self,dx=.01,dt=.01,L=8.,c=Model()):
        self.c,self.dx,self.dt = c,dx,dt
        self.n = n = round(L/dx)
        self.x = x = np.arange(n+1)*dx
        self.free = TimeStepper(c,dx,dt,2*n+1,False)
        self.live = TimeStepper(c,dx,dt,n,True)
        self.M = np.stack([np.full(n-1,-self.live.hi),
                           self.live.hi+self.live.lo+c.rho(x[1:-1]),np.full(n-1,-self.live.lo)])
        self.slope = np.array([-11.,18.,-9.,2.])/(6*dx)

    def basis(self,p,B,full):
        c,x = self.c,self.x
        cup = full[self.n:]
        d = self.live(p,cup/c.m,c.b*B)
        twin = self.free(p,full/c.m)[self.n:]
        loss = twin-d
        g = d-p-c.q*cup
        delta = c.rho(x)-c.mu-c.A
        rhs = (delta*B*np.exp(x)+g)[1:-1].copy()
        end = B*np.exp(x[-1])+g[-1]/c.rho(x[-1])
        rhs[-1] += self.live.hi*end
        E = np.r_[0.,solve_banded((1,1),self.M,rhs),end]
        return (np.array([self.slope@E[:4],self.slope@loss[:4]]),
                np.stack([d,loss,E]))

    def solve(self,gain=.10):
        c,x = self.c,self.x
        z = np.zeros(2*self.n+1)
        sP,uP = self.basis(c.p,0.,z)
        sB,uB = self.basis(0.,1.,z)
        sC,uC = self.basis(0.,0.,z+1.)
        M = np.stack([sB,sC],axis=1)
        B0,C0 = np.linalg.solve(M,-sP)
        base = uP+B0*uB+C0*uC
        cur = base
        B = B0
        for i in range(65):
            g = c.psi(np.r_[c.b*B*np.exp(-x[:0:-1]),cur[0]])
            sg,ug = self.basis(0.,0.,g)
            B,C = np.linalg.solve(M,-sP-gain*sg)
            nxt = uP+B*uB+C*uC+gain*ug
            if np.max(np.abs(nxt[0]-cur[0]))<5.e-13:
                break
            cur = nxt
        else:
            raise ArithmeticError('Maturity fixed point failed')
        d,L,E = nxt
        d2,L2,E2 = B/B0*base
        return dict(B=B,C=C,p2=B/B0*c.p,C2=B/B0*C0,d=d,d2=d2,L=L,L2=L2,E=E,E2=E2,
                    iterations=i+1)


def first_hit(s,o,n=180):
    """Evaluate loss as the time-of-default shortfall. No image kernel is used."""
    c = s.c
    x = np.array([0.,.02,.1,.32,.68,1.10,1.9])
    j = np.rint(x/s.dx).astype(int)
    assert np.max(abs(s.x[j]-x))<1.e-10
    u,w = roots_legendre(n)
    theta = np.pi*(1+u)/4
    time = c.m*np.sin(theta)**2
    rem = c.m*np.cos(theta)**2
    weight = (c.m*np.pi/2)*np.sin(theta)*np.cos(theta)*w
    sd = c.sigma*np.sqrt(time)
    spline = CubicSpline(s.x,o['d'])
    def expected_coupon(start):
        mean = start+c.mu*time
        cut = np.clip(-mean/sd,-11.,11.)
        result = np.zeros_like(mean)
        # Split the normal integral at the kink of the reference quote.
        for a,b in ((-11.,cut),(cut,11.)):
            z = (b-a)[:,None]*u[None,:]/2+((b+a)/2)[:,None]
            states = mean[:,None]+sd[:,None]*z
            d = np.where(states<0.,o['beta']*np.exp(states),spline(np.clip(states,0.,s.x[-1])))
            cup = o['C']+o['gain']*c.psi(d)
            result += (b-a)/2*((np.exp(-.5*z*z)*cup)@w)/np.sqrt(2*np.pi)
        return result
    H,Hx = c.H(x,c.Q)
    Hr,Hrx = c.H(x[:,None],c.Q,rem)
    direct = {}
    for suffix,p in [('',c.p),('2',o['p2'])]:
        coupons = (np.stack([expected_coupon(y) for y in x])
                   if not suffix else np.full((len(x),n),o['C2']))
        y = weight*np.exp(-c.Q*time)*(coupons[0]/c.m-c.Q*p)
        L = (p-o['beta'])*H+Hr@y
        Lx = (p-o['beta'])*Hx+Hrx@y
        free = p*np.exp(-c.Q*c.m)+coupons@(weight*np.exp(-c.Q*time))/c.m
        direct['minus' if suffix else 'plus'] = dict(
            L_contact=L[0],Lx_contact=Lx[0],max_L_error=np.max(abs(L-o['L'+suffix][j])),
            max_Lx_error=np.max(abs(Lx-o['L'+suffix+'x'][j])),
            max_debt_error=np.max(abs(free-L-o['d'+suffix][j])))
    return dict(nodes=n,x=x.tolist(),**direct)
