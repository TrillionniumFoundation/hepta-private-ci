"""Joint contact of equity and actual new-debt shortfall on a stochastic interface.

Mixtures, conventions and the equity Green function follow ../feedback3/.
The scalar coupon-elimination step generalizes ../debt_put/.
"""
from dataclasses import dataclass
import numpy as np
from scipy.integrate import solve_ivp, simpson, cumulative_simpson
from scipy.special import ndtr
from scipy.signal import fftconvolve


@dataclass(frozen=True)
class Model:
    r: float = .08
    sigma: float = .30
    mu: float = -.005
    v0: float = .010
    eps: float = .005
    alpha: float = .80
    m: float = 5.
    Q: float = .11
    q: float = .73
    P: float = 1.

    def __post_init__(self):
        A = self.sigma**2/2
        for k,v in dict(A=A,a=self.mu/(2*A),b=self.alpha/self.m,p=self.P/self.m).items():
            object.__setattr__(self,k,v)

    def rho(self,x):
        return self.r-self.v0-self.eps*np.tanh(x)

    @staticmethod
    def psi(d):
        return d/(1+2*d)

    @staticmethod
    def psi_d(d):
        return 1/(1+2*d)**2

    def H(self,x,q,t=None):
        t = self.m if t is None else t
        s = self.sigma*np.sqrt(t)
        z = np.sqrt(self.a**2+q/self.A)
        u = np.exp(-(self.a+z)*x)*ndtr(z*s-x/s)
        v = np.exp(-(self.a-z)*x)*ndtr(-z*s-x/s)
        density = np.exp(-q*t-.5*((x+self.mu*t)/s)**2)/(s*np.sqrt(2*np.pi))
        return u+v,-(self.a+z)*u-(self.a-z)*v-2*density


class Kernels:
    """Killed (K), unrestricted minus killed (R), and contact derivative."""
    def __init__(self,c,x):
        self.c,self.x,self.dx = c,x,x[1]
        self.n = n = len(x)-1
        if n%2:
            raise ValueError('Simpson rule needs an even number of subintervals')
        self.F,self.Fx = c.H(x,0.)
        self.H,self.Hx = c.H(x,c.Q)
        self.D = np.exp(-c.Q*c.m)*(1-self.F)
        self.S = (1-self.H-self.D)/(c.Q*c.m)
        self.h = -self.Hx[0]
        self.z = np.exp(-c.Q*c.m)*(-self.Fx[0])/self.h
        self.t = (1-self.z)/(c.Q*c.m)
        self.drift = np.exp(c.a*x)
        y = np.arange(2*n+1)*self.dx
        z = np.sqrt(c.a*c.a+c.Q/c.A)
        s = c.sigma*np.sqrt(c.m)
        u = np.exp(-z*y)*ndtr(z*s-y/s)
        v = np.exp(z*y)*ndtr(-z*s-y/s)
        self.J = (u-v)/(c.sigma**2*c.m*z)
        self.Jn = (u+v)/(c.sigma**2*c.m)+c.a*self.J
        self.Jsym = np.r_[self.J[:0:-1],self.J]
        self.sw = np.ones_like(x)*2
        self.sw[1::2] = 4
        self.sw[[0,-1]] = 1
        self.sw *= self.dx/3
        self.K_mass = self._odd(np.ones_like(x))
        self.gamma_mass = self._average(np.ones_like(x),np.ones_like(x))

    def _odd(self,u):
        v = self.drift*u
        v[-1] *= .5
        conv = fftconvolve(np.r_[-v[:0:-1],0.,v[1:]],self.Jsym)
        return self.dx*conv[3*self.n:4*self.n+1]/self.drift

    def K(self,u):
        # The kernel has a derivative jump on x=y. Integrate constants exactly.
        y = (self._odd(u)+(self.S-self.K_mass)*u
             +self.dx**2*self.H*(u[0]-u)/(12*self.c.A*self.c.m))
        y[0] = 0.
        return y

    def _even(self,pos,neg):
        return self.sw*(pos*self.drift+neg/self.drift)

    def _average(self,pos,neg):
        return self.Jn[:self.n+1] @ self._even(pos,neg)

    def average(self,pos,neg):
        return self._average(pos,neg)/self.gamma_mass

    def R(self,pos,neg):
        # R is the free-minus-killed normalized coupon operator.
        v = self._even(pos,neg)[::-1]
        def action(kernel):
            return fftconvolve(v,kernel)[self.n:2*self.n+1]/self.drift
        return action(self.J),-action(self.Jn)


class Solver:
    def __init__(self,dx=.005,L=10.,c=Model()):
        self.c,self.dx = c,dx
        self.x = x = np.arange(round(L/dx)+1)*dx
        self.k = k = Kernels(c,x)
        r0 = c.r-c.v0-c.eps
        kend = (c.mu+np.sqrt(c.mu*c.mu+4*c.A*r0))/(2*c.A)
        self.eta = kend-c.mu/c.A
        def backward(t,y):
            z = y[0]
            return [z*z-c.mu*z/c.A-c.rho(t)/c.A,-z]
        ivp = solve_ivp(backward,(x[-1],0.),[kend,0.],t_eval=x[::-1],
                        method='DOP853',rtol=2.e-13,atol=3.e-15)
        if not ivp.success:
            raise ArithmeticError(ivp.message)
        self.kappa,r = ivp.y[:,::-1]
        self.phi = np.exp(r-r[0])
        self.w = np.exp(c.mu*x/c.A)*self.phi
        self.mass = self.integral(np.ones_like(x))
        self.a = c.A*(1+self.kappa[0])/self.mass
        self.U = self.a+c.b*self.mean(k.H)
        self.W = self.mean(k.S)
        self.Z = self.W-c.q
        self.denom = k.t*self.U/c.b+self.Z
        self.C0 = c.p*(1-self.mean(k.D)-k.z*self.U/c.b)/self.denom
        self.beta0 = k.z*c.p+k.t*self.C0
        self.B0 = self.beta0/c.b
        self.d0 = c.p*k.D+self.beta0*k.H+self.C0*k.S
        self.dneg0 = self.beta0*np.exp(-x)

    def integral(self,u):
        return simpson(self.w*u,dx=self.dx)+self.w[-1]*u[-1]/self.eta

    def mean(self,u):
        return self.integral(u)/self.mass

    def equity(self,B,g):
        right = (cumulative_simpson((self.w*g)[::-1],dx=self.dx,initial=0.)[::-1]
                 +self.w[-1]*g[-1]/self.eta)
        raw = cumulative_simpson(right/(self.c.A*self.w*self.phi),dx=self.dx,initial=0.)
        E = B*(np.exp(self.x)-self.phi)+self.phi*raw
        Ex = (B*(np.exp(self.x)+self.kappa*self.phi)-self.kappa*self.phi*raw
              +right/(self.c.A*self.w))
        return E,Ex

    def T(self,g,neg,local=False):
        # Linear response after eliminating both coupon and boundary constraints.
        k,c = self.k,self.c
        avg = g[0] if local else k.average(g,neg)
        kg = k.K(g)
        cap = -(self.mean(kg-c.q*g)-self.Z*avg)/self.denom
        b = k.t*cap
        C = cap-avg
        return b*k.H+C*k.S+kg,b*np.exp(-self.x),b,C

    def quote(self,gain,local=False):
        c = self.c
        u,v = self.d0,self.dneg0
        for j in range(100):
            r,t,_,_ = self.T(c.psi(u),c.psi(v),local)
            un,vn = self.d0+gain*r,self.dneg0+gain*t
            if max(np.max(abs(un-u)),np.max(abs(vn-v)))<1.e-14:
                return un,vn,j+1
            u,v = un,vn
        raise ArithmeticError('Quote fixed point failed')

    def tangent(self,u,v,gain,local=False):
        c = self.c
        a,b = np.zeros_like(u),np.zeros_like(v)
        for _ in range(100):
            g,gn = c.psi(u)+gain*c.psi_d(u)*a,c.psi(v)+gain*c.psi_d(v)*b
            du,dv,db,dC = self.T(g,gn,local)
            if max(np.max(abs(du-a)),np.max(abs(dv-b)))<1.e-14:
                return du,dv,db,dC,g,gn
            a,b = du,dv
        raise ArithmeticError('Tangent fixed point failed')

    def loss(self,p,beta,C,g,gn):
        c,k = self.c,self.k
        D = (p-C/(c.Q*c.m))*np.exp(-c.Q*c.m)
        V = beta-C/(c.Q*c.m)
        r,rx = k.R(g,gn)
        return D*k.F-V*k.H+r,D*k.Fx-V*k.Hx+rx

    def solve(self,gain=.1,local=False):
        if not 0<=gain<=.12:
            raise ValueError('Use gain in [0,.12]')
        k,c = self.k,self.c
        d,dn,n = self.quote(gain,local)
        f,fn = c.psi(d),c.psi(dn)
        _,_,b1,C1 = self.T(f,fn,local)
        beta = self.beta0+gain*b1
        C = self.C0+gain*C1
        B = beta/c.b
        ratio = B/self.B0
        d2 = self.d0*ratio
        C2 = self.C0*ratio
        p2 = c.p*ratio
        g = d-c.p-c.q*(C+gain*f)
        g2 = d2-p2-c.q*C2
        E,Ex = self.equity(B,g)
        E2,E2x = self.equity(B,g2)
        L,Lx = self.loss(c.p,beta,C,gain*f,gain*fn)
        L2,L2x = self.loss(p2,beta,C2,0.*f,0.*fn)
        dg,dng,betag,Cg,source,sourcen = self.tangent(d,dn,gain,local)
        Bg = betag/c.b
        Eg = self.equity(Bg,dg-c.q*(Cg+source))[0]
        Lg = self.loss(0.,betag,Cg,source,sourcen)[0]
        return dict(gain=gain,B=B,Bg=Bg,C=C,Cg=Cg,p2=p2,C2=C2,beta=beta,
                    d=d,dn=dn,d2=d2,E=E,Ex=Ex,E2=E2,E2x=E2x,L=L,Lx=Lx,L2=L2,
                    L2x=L2x,Eg=Eg,E2g=E2*Bg/B,Lg=Lg,L2g=L2*Bg/B,
                    f=f,fn=fn,avg=k.average(f,fn),iterations=n)


def mix(o,y):
    """At fixed Y, return arrays and Jacobians on the solver's margin grid."""
    t = np.tanh(y)
    a = (1+t)/2
    def blend(u,v):
        return a*o[u]+(1-a)*o[v]
    B,Bg = o['B'],o['Bg']
    e,ex,eg = blend('E','E2'),blend('Ex','E2x'),blend('Eg','E2g')
    l,lx,lg = blend('L','L2'),blend('Lx','L2x'),blend('Lg','L2g')
    ey = .5*(1-t*t)*(o['E']-o['E2'])
    ly = .5*(1-t*t)*(o['L']-o['L2'])
    A = e/(B+e)
    P = l/l[0]
    Ax = B*ex/(B+e)**2
    Px = lx/l[0]
    return dict(A=A,P=P,Ax=Ax,Px=Px,Ay=B*ey/(B+e)**2-t*Ax,
                Py=(ly-P*ly[0])/l[0]-t*Px,
                Ag=(B*eg-Bg*e)/(B+e)**2-Ax*Bg/B,
                Pg=(lg-P*lg[0])/l[0]-Px*Bg/B)
