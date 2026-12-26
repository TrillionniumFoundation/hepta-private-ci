"""Nonhomogeneous issuance with a continuously moving stochastic free boundary."""
from dataclasses import dataclass
import numpy as np
from scipy.integrate import solve_ivp, simpson, cumulative_simpson
from scipy.linalg import eigh_tridiagonal
from scipy.optimize import brentq
from scipy.special import ndtr
from scipy.interpolate import CubicSpline


@dataclass(frozen=True)
class Model:
    r: float = .08
    liquidity: float = .03
    sigma: float = .30
    mu: float = -.005
    v0: float = .010
    eps: float = .005
    m: float = 2.
    alpha: float = .60
    q: float = .73
    C_plus: float = .14
    C_minus: float = .45
    P_plus: float = 1.

    def __post_init__(self):
        for k,v in dict(A=self.sigma**2/2,b=self.alpha/self.m,p=self.P_plus/self.m).items():
            object.__setattr__(self,k,v)

    def v(self,x):
        return self.v0+self.eps*np.tanh(x)

    def rho(self,x):
        return self.r-self.v(x)

    def delta(self,x):
        return self.rho(x)-self.mu-self.A

    def Q(self,x):
        return self.rho(x)+self.liquidity

    @staticmethod
    def psi(d):
        return d/(1+2*d)

    @staticmethod
    def psi_d(d):
        return 1/(1+2*d)**2

    def first_hit(self,x):
        s = self.sigma*np.sqrt(self.m)
        u = (-x-self.mu*self.m)/s
        a = self.mu/self.A
        f2 = np.exp(-a*x)*ndtr((-x+self.mu*self.m)/s)
        f = ndtr(u)+f2
        fx = -2*np.exp(-.5*u*u)/(np.sqrt(2*np.pi)*s)-a*f2
        return f,fx


class Spectral:
    """Killed finite-horizon resolvent using a symmetrized birth-death chain."""
    def __init__(self,c,x):
        dx = x[1]-x[0]
        lo = c.A/dx**2-c.mu/(2*dx)
        hi = c.A/dx**2+c.mu/(2*dx)
        self.lo = lo
        self.x = x
        self.c = c
        # Dirichlet at zero, mirrored ghost at x_max.
        lower = np.full(len(x)-2,lo)
        lower[-1] += hi
        diagonal = -lo-hi-c.Q(x[1:])
        self.D = np.r_[1.,np.cumprod(np.sqrt(lower/hi))]
        self.lam,self.U = eigh_tridiagonal(diagonal,np.sqrt(hi*lower))
        self.k = np.expm1(c.m*self.lam)/self.lam
        unit = np.zeros_like(x)
        unit[1] = lo
        self.H = self.K(unit)
        self.H[0] = 1.
        self.S = self.K(np.ones_like(x))/c.m
        self.Debt = self.act(np.ones_like(x),np.exp(c.m*self.lam))

    def act(self,g,spectrum):
        return np.r_[0.,self.D*(self.U@(spectrum*(self.U.T@(g[1:]/self.D))))]

    def K(self,g):
        return self.act(g,self.k)

    def at_horizon(self,t,B,p,coupon):
        """Use constant boundary subtraction, sharing no first-hit decomposition."""
        c,x = self.c,self.x
        pay = np.full_like(x,p-c.b*B)
        net = coupon/c.m-c.b*B*c.Q(x)
        return (c.b*B+self.act(pay,np.exp(t*self.lam))
                +self.act(net,np.expm1(t*self.lam)/self.lam))


class Solver:
    def __init__(self,dx=.005,L=8.,c=Model()):
        self.c = c
        self.dx = dx
        self.x = x = np.arange(round(L/dx)+1)*dx
        self.op = op = Spectral(c,x)
        # kappa = -phi'/phi, where phi is the decaying solution, phi(0)=1.
        self.k_end = (c.mu+np.sqrt(c.mu**2+4*c.A*(c.r-c.v0-c.eps)))/(2*c.A)
        self.eta_end = self.k_end-c.mu/c.A
        def backward(t,y):
            k = y[0]
            return [k*k-c.mu*k/c.A-c.rho(t)/c.A,-k]
        ivp = solve_ivp(backward,(x[-1],0.),[self.k_end,0.],t_eval=x[::-1],
                        method='DOP853',rtol=2.e-13,atol=3.e-15)
        if not ivp.success:
            raise ArithmeticError(ivp.message)
        self.kappa,l = ivp.y[:,::-1]
        self.phi = np.exp(l-l[0])
        self.w = np.exp(c.mu*x/c.A)*self.phi
        self.mass = self.integral(np.ones_like(x))
        self.a = c.A*(1+self.kappa[0])/self.mass
        self.mH,self.mS,self.mD = (self.mean(i) for i in (op.H,op.S,op.Debt))
        self.prescribed = c.p*op.Debt+c.C_plus*op.S

    def integral(self,g):
        return simpson(self.w*g,dx=self.dx)+self.w[-1]*g[-1]/self.eta_end

    def mean(self,g):
        return self.integral(g)/self.mass

    def equity(self,B,g):
        """Solve E=R[delta*B*exp(x)+g] using only the bounded remainder g."""
        tail = self.w[-1]*g[-1]/self.eta_end
        right = cumulative_simpson((self.w*g)[::-1],dx=self.dx,initial=0.)[::-1]+tail
        raw = cumulative_simpson(right/(self.c.A*self.w*self.phi),dx=self.dx,initial=0.)
        E = B*(np.exp(self.x)-self.phi)+self.phi*raw
        Ex = B*(np.exp(self.x)+self.kappa*self.phi)-self.kappa*self.phi*raw+right/(self.c.A*self.w)
        return E,Ex

    def fixed_point(self,base,gain,factor=None):
        c = self.c
        u = base
        for k in range(90):
            z = c.psi(u) if factor is None else factor*u
            v = base+gain*self.op.K(z)/c.m
            if np.max(np.abs(v-u))<2.e-14:
                return v,k+1
            u = v
        raise ArithmeticError('Feedback iteration did not converge')

    def debt_plus(self,B,gain):
        c = self.c
        return self.fixed_point(self.prescribed+c.b*B*self.op.H,gain)

    def contact(self,B,gain):
        c = self.c
        d,_ = self.debt_plus(B,gain)
        return B*self.a+self.mean(d-c.p-c.q*(c.C_plus+gain*c.psi(d)))

    def solve(self,gain=.4):
        if not 0.<=gain<=.6:
            raise ValueError('The certified range is [0,.6]')
        c,op,x = self.c,self.op,self.x
        B = brentq(lambda B:self.contact(B,gain),.45,1.6,xtol=4.e-15)
        d,n = self.debt_plus(B,gain)
        C = c.C_plus+gain*c.psi(d)
        g = d-c.p-c.q*C
        E,Ex = self.equity(B,g)
        # The second principal is a design variable pinned down by smooth fit.
        p2_B = (self.a+c.b*self.mH)/(1-self.mD)
        p2 = p2_B*B+c.C_minus*(self.mS-c.q)/(1-self.mD)
        d2 = p2*op.Debt+c.C_minus*op.S+c.b*B*op.H
        g2 = d2-p2-c.q*c.C_minus
        E2,E2x = self.equity(B,g2)
        f = c.psi_d(d)
        dB = self.fixed_point(c.b*op.H,gain,f)[0]
        dg = self.fixed_point(op.K(c.psi(d))/c.m,gain,f)[0]
        gB = (1-c.q*gain*f)*dB
        gg = (1-c.q*gain*f)*dg-c.q*c.psi(d)
        JB = self.a+self.mean(gB)
        Jg = self.mean(gg)
        Bg = -Jg/JB
        pg = p2_B*Bg
        eg = self.equity(Bg,gg+Bg*gB)[0]
        e2g = self.equity(Bg,(op.Debt-1)*pg+c.b*Bg*op.H)[0]
        return dict(gain=gain,steps=n,B=B,Bg=Bg,JB=JB,Jg=Jg,p2=p2,p2g=pg,d=d,d2=d2,
                    C=C,E=E,Ex=Ex,E2=E2,E2x=E2x,Eg=eg,E2g=e2g,g=g,g2=g2)


def readout(c,B,Bg,x,y,e,ex,eg,e2,e2x,e2g):
    """Values and Jacobian w.r.t. log V, y and gain in original coordinates."""
    t = np.tanh(y)
    s = (1+t)/2
    u = s*e+(1-s)*e2
    ux = s*ex+(1-s)*e2x
    uy = (1-t*t)*(e-e2)/2
    ug = s*eg+(1-s)*e2g
    f,fx = c.first_hit(np.maximum(x,0.))
    active = x>0
    A = np.where(active,u/(B+u),0.)
    P = np.where(active,f*(2-f),1.)
    Ax = np.where(active,B*ux/(B+u)**2,0.)
    Px = np.where(active,2*(1-f)*fx,0.)
    Ay_shape = np.where(active,B*uy/(B+u)**2,0.)
    Ag_shape = np.where(active,(B*ug-Bg*u)/(B+u)**2,0.)
    return dict(A=A,P=P,log_boundary=np.log(B)+np.logaddexp(y,-y)-np.log(2.),
                A_logV=Ax,P_logV=Px,A_y=Ay_shape-t*Ax,P_y=-t*Px,
                A_gain=Ag_shape-Ax*Bg/B,P_gain=-Px*Bg/B,
                A_y_shape=Ay_shape,A_gain_shape=Ag_shape,
                log_boundary_y=t,log_boundary_gain=Bg/B)


class Operator:
    """Interpolate in x after solving at a chosen gain. Supports array inputs."""
    def __init__(self,solver,solution):
        self.c,self.max_x = solver.c,solver.x[-1]
        self.B,self.Bg = solution['B'],solution['Bg']
        self.spline = CubicSpline(solver.x,np.stack([solution[key] for key in
                     ('E','Ex','Eg','E2','E2x','E2g')],axis=-1))

    def __call__(self,logV,y):
        logV,y = np.broadcast_arrays(logV,y)
        x = logV-(np.log(self.B)+np.logaddexp(y,-y)-np.log(2.))
        if (not np.isfinite(x).all() or np.any(x>self.max_x)):
            raise ValueError('Use finite inputs and log margin within the solved grid')
        data = np.moveaxis(self.spline(np.maximum(x,0.)),-1,0)
        return readout(self.c,self.B,self.Bg,x,y,*data)
