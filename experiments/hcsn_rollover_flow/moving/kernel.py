"""Finite maturity pricing with endogenous linear indexation and adapted loading direction."""
from dataclasses import replace
import numpy as np
from scipy.special import log_ndtr
from theory.hx import HX


def example():
    return HX(m=1., C=6.39, P=61.68, r=.10, sigma=.65, k=.035, alpha=.60)


class Moving:
    """All outstanding and newly issued contracts track Y = L + kappa V.

    r, sigma in the template refer to the original asset. The discount and
    volatility of the reduced pricing law are r-lam and spread.
    """
    def __init__(self, template=None, lam=.02, spread=.23, kappa=.005, dual=True):
        self.p = example() if template is None else template
        self.lam, self.kappa, self.dual = lam, kappa, dual
        t = self.t = replace(self.p, r=self.p.r-lam, sigma=spread)
        if not (kappa >= 0 and t.r >= t.delta):
            raise ValueError("This implementation uses nonnegative indexation and r-lambda>=delta")
        self.rho = t.r-t.delta
        self.q1 = t.q-self.rho
        self.w1 = t.C/(t.m*self.q1)
        self.D1 = (t.p-self.w1)*np.exp(-self.q1*t.m)
        self.L1 = (1-t.tax)*t.C + t.p-self.w1-self.D1
        self.S0 = t.C+t.p-t.w-t.D
        self.S1 = t.C+t.p-self.w1-self.D1
        def lap(y, root):
            return t._pair(y,0.,root)[2]
        self.T = lap(t.h,t.z)/t.m
        self.N0 = t.L/t.eta+t.D*lap(t.a,t.z)+t.w*lap(t.h,t.z)
        self.N1 = self.L1/t.l1+self.D1*lap(t.a+1,t.z)+self.w1*lap(t.h,t.z)
        self.C0 = self.S0/(t.h-t.a)+t.D*lap(t.a,t.h)+t.w*lap(t.h,t.h)
        self.C1 = self.S1/(t.h-t.a-1)+self.D1*lap(t.a+1,t.h)+self.w1*lap(t.h,t.h)
        self.DM = .5*t.sigma**2*(1+t.h+t.a)+lap(t.h,t.h)/t.m
        if dual:
            intercept = self.C0/self.DM
            slope = kappa*self.C1/self.DM
            slope_prime = self.C1/self.DM
        else:
            intercept, slope, slope_prime = 0., t.alpha, 0.
        den = t.delta/t.l1-kappa*self.N1+self.T*slope
        if not den > 0:
            raise ValueError("Nonpositive boundary denominator")
        b = self.b = (self.N0-self.T*intercept)/den
        self.db = b*(self.N1-self.T*slope_prime)/den
        u = self.u = intercept+slope*b
        self.du = slope*self.db+slope_prime*b
        self.alpha = u/b
        self.dalpha = (self.du-self.alpha*self.db)/b
        self.B = b/(1+kappa*b)
        self.dB = (self.db-b*b)/(1+kappa*b)**2
        self.J = t.w-u/t.m+kappa*b*self.w1
        # Sufficient signs for the aggregate first-passage loss and both obstacle problems.
        self.checks = dict(
            terminal_loss=(1+kappa*b)*t.p-u/t.m,
            time_monotonicity=t.q*self.J+self.rho*kappa*b*self.D1*(
                np.exp(self.q1*t.m) if self.D1<0 else 1.),
            equity_slope=t.delta-kappa*self.L1,
            equity_stop=(1+kappa*b)*((1-t.tax)*t.C+t.p)-u/t.m-t.delta*b,
        )
        if dual:
            self.checks.update(
                debt_slope=self.q1*self.alpha-kappa*self.S1,
                debt_stop=(1+kappa*b)*(t.C+t.p)-u/t.m-self.q1*u,
            )
        if not (b>0 and 0<self.alpha<=1 and min(self.checks.values())>0):
            raise ValueError(f"Outside sufficient domain: b={b}, alpha={self.alpha}, {self.checks}")

    def _basis(self, root, x):
        """Dirichlet resolvents of 1, exp(x), H_a, H_(a+1), H_h. Returns derivatives too."""
        t = self.t
        gamma, eta = root+t.a, root-t.a
        decay = np.exp(-gamma*x)
        norm = root*t.sigma**2
        r = t.r if root==t.z else t.q
        # The two constant discount rates may coincide.
        g = [(1-decay)/r,(np.exp(x)-decay)/(r-self.rho)]
        gx = [gamma*decay/r,(np.exp(x)+gamma*decay)/(r-self.rho)]
        for y in [t.a,t.a+1,t.h]:
            _,_,f,h = t._pair(y,x,root)
            _,_,f0,h0 = t._pair(y,0.,root)
            back = decay*(h0-f0)-h
            g.append((f+back)/norm)
            gx.append((eta*f-gamma*back)/norm)
        return np.array(g), np.array(gx), decay, -gamma*decay

    def values(self, V, L, *, gradients=False):
        """Rows E, d(m), M, M_no_default, B*Y. At contact return settlement-side gradients."""
        V,L = np.broadcast_arrays(np.asarray(V,dtype=float),np.asarray(L,dtype=float))
        if not (np.all(np.isfinite(V+L)) and np.all((V>0)&(L>0))):
            raise ValueError("Positive finite V,L required")
        t,b,k,u,db,du = self.t,self.b,self.kappa,self.u,self.db,self.du
        v = V/L
        raw = np.log(v/b)
        x = np.maximum(raw,0.)
        if np.max(x)>50.:
            raise ValueError("Outside tested exponential range")
        X = np.exp(x)
        y,dy = k*b,b+k*db
        dJ = -du/t.m+dy*self.w1
        # triples of value, derivative w.r.t. log-margin and partial kappa derivative at fixed margin
        E = np.array([-t.L,b*t.delta-y*self.L1,-t.D,-y*self.D1,-self.J])
        Ep = np.array([0.,db*t.delta-dy*self.L1,0.,-dy*self.D1,-dJ])
        M = np.array([self.S0,y*self.S1,t.D,y*self.D1,self.J])
        Mp = np.array([0.,dy*self.S1,0.,dy*self.D1,dJ])
        dot = lambda c,g: np.tensordot(c,g,axes=1)
        g,gx,_,_ = self._basis(t.z,x)
        equity = (dot(E,g),dot(E,gx),dot(Ep,g))
        g,gx,e,ex = self._basis(t.h,x)
        debt = (dot(M,g)+u*e,dot(M,gx)+u*ex,dot(Mp,g)+du*e)
        hits = [t._pair(j,x)[:2] for j in [t.a,t.a+1,t.h]]
        loss,lossx = [sum(M[i+2]*hits[i][j] for i in range(3)) for j in range(2)]
        lossp = sum(Mp[i+2]*hits[i][0] for i in range(3))
        d1 = (self.w1+self.D1)*X
        bond = (t.w+t.D+y*d1-loss, y*d1-lossx, dy*d1-lossp)
        # Avoid cancellation of the two value-matched zeros near contact.
        tiny=x<1.e-5*min(1., t.u, 1/(1+abs(t.a)+t.h))
        if np.any(tiny & (raw>0)):
            at_zero=np.array([0.,1.]+[t._pair(j,0.)[1] for j in (t.a,t.a+1,t.h)])
            def series(src):
                c2=-2*src.sum()/t.sigma**2
                c3=-2*t.a*c2-2*(src@at_zero)/t.sigma**2
                return x*x*(.5*c2+x*c3/6), x*(c2+.5*x*c3)
            def splice(q,r):
                return tuple(np.where(tiny,i,j) for i,j in zip(q,r))
            equity=splice((*series(E),series(Ep)[0]),equity)
            if self.dual:
                H,Hp=-M,-Mp
                H[1]+=self.q1*u
                Hp[1]+=self.q1*du
                z,zx=series(H)
                debt=splice((u*X-z,u*X-zx,du*X-series(Hp)[0]),debt)
        def unpack(parts, scale):
            q,qx,qp = parts
            stop = scale*self.alpha*v
            return [np.where(raw>0,ok,no) for ok,no in [
                (q,stop),(qx,stop),(qp-qx*db/b,scale*self.dalpha*v)]]
        rows = [unpack(equity,0.),unpack(bond,1/t.m),unpack(debt,1.)]
        no_default = self.S1*v/self.q1
        rows.append([self.S0/t.q+k*no_default,k*no_default,no_default])
        rows.append([self.B*(1+k*v),self.B*k*v,self.dB*(1+k*v)+self.B*v])
        z,zx,kp = np.array(rows).swapaxes(0,1)
        if gradients:
            return L*z, np.stack([zx/v, z-zx, L*kp])
        return L*z

    def cosine(self,x,beta=.9,center=.3):
        """First component of the feedback direction for the exactly solvable original law."""
        s = self.t.sigma
        c = self.rho+.5*s*s
        if not (beta>=0 and abs(c)+s*s*beta<self.p.sigma*s):
            raise ValueError("Infeasible feedback direction")
        return (c-s*s*beta*np.tanh(beta*(x-center)))/(self.p.sigma*s)

    def original_hit(self,x,beta=.9,center=.3,discount=0.):
        """Unweighted first-passage transform in the original pricing measure."""
        x = np.maximum(0.,np.asarray(x,dtype=float))
        self.cosine(x,beta,center)
        if not discount>=0:
            raise ValueError("Negative discount")
        t = self.t
        root = np.sqrt(beta*beta+2*discount/t.sigma**2)
        logcosh = lambda z: np.logaddexp(z,-z)-np.log(2.)
        a = logcosh(beta*center)-logcosh(beta*(x-center))
        return sum(np.exp(a+w*x+log_ndtr(-x/t.u-w*t.u)) for w in (root,-root))

    def hit_jacobian(self,x,beta=.9,center=.3,discount=0.):
        """Gradient of original_hit wrt x, beta, center, away from x=0."""
        x = np.asarray(x,dtype=float)
        if np.any(x<=0) or beta<=0 or discount<0:
            raise ValueError("Requires positive x and beta and nonnegative discount")
        self.cosine(x,beta,center)
        t=self.t
        rad = np.sqrt(beta**2+2*discount/t.sigma**2)
        logcosh = lambda z: np.logaddexp(z,-z)-np.log(2.)
        a = logcosh(beta*center)-logcosh(beta*(x-center))
        u = np.tanh(beta*center)
        v = np.tanh(beta*(x-center))
        gx=gb=gc=0.
        for w in [rad,-rad]:
            z = -x/t.u-w*t.u
            m = np.exp(a+w*x+log_ndtr(z))
            h = np.exp(a+w*x-.5*z*z)/np.sqrt(2*np.pi)
            gx += (w-beta*v)*m-h/t.u
            gb += (center*u-(x-center)*v)*m+(x*m-t.u*h)*beta/w
            gc += beta*(u+v)*m
        return np.array([gx,gb,gc])

    def channels(self,x):
        """Smooth normalized equity and aggregate loss, with log-margin derivatives."""
        if not self.dual:
            raise ValueError("Smooth aggregate loss requires endogenous recovery")
        v = self.b*np.exp(x)
        z,d = self.values(v,1.,gradients=True)
        A = z[0]/self.b
        R = 1-z[2]/z[3]
        Ax = d[0,0]*v/self.b
        Rx = (z[2]*d[0,3]/z[3]-d[0,2])*v/z[3]
        return A,R,Ax,Rx

    def bond_age(self,V,L,age):
        """One vintage at arbitrary remaining maturity 0<age<=m, fixed issue density."""
        V,L,age=np.broadcast_arrays(np.asarray(V,float),np.asarray(L,float),np.asarray(age,float))
        t=self.t
        if (not np.isfinite(V+L+age).all() or np.any(V<=0) or np.any(L<=0) or
                np.any(age<=0) or np.any(age>t.m)):
            raise ValueError("Invalid vintage")
        x=np.maximum(0.,np.log((V/L)/self.b))
        u=t.sigma*np.sqrt(age)
        def H(y):
            return sum(np.exp((w-t.a)*x+log_ndtr(-x/u-w*u)) for w in (y,-y))
        D0=(t.p-t.w)*np.exp(-t.q*age)
        D1=(t.p-self.w1)*np.exp(-self.q1*age)
        j=self.kappa*self.b
        value=t.w+D0*(1-H(t.a))+j*((self.w1+D1)*np.exp(x)-D1*H(t.a+1))-self.J*H(t.h)
        return np.where(x>0,L*value,self.alpha*V/t.m)
