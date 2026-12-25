"""Pathwise feasible real exposures, a posteriori support bounds and integer settlement."""
from math import fsum
import time

from scipy.optimize import minimize, linprog

from tree_policy import (BASE, WIDTH, CENTER, Law, Book, inverse, utility, require, np, torch,
                         DESIGN, initialize, read, digest, dump, Path, codebook, check_sources)

DEN = 2**24
ALPHA = 63./64.


def der(x,b):
    return 1.-b*(x-CENTER)/np.hypot(x-CENTER,WIDTH)


def payoff(e, fee):
    return 1.-e.sum(-1)/8.-e.max(-1)/2.-fee


def link(x, lo, hi, parent, child, chord):
    """Affine upper support of U_parent(U_child^-1(z)), anchored at z=U_child(x)."""
    slope = der(x,parent)/der(x,child)
    dl = utility(x,child)-utility(lo,child)
    dr = utility(hi,child)-utility(x,child)
    a = utility(x,parent)-utility(lo,parent)
    b = utility(hi,parent)-utility(x,parent)
    convex = parent < child
    if chord:
        slope = np.where(convex & (dl+dr > 1.e-9), (a+b)/np.maximum(dl+dr,1.e-15), slope)
    err = np.maximum(np.maximum(dl*slope-a,b-dr*slope),0.)
    return slope,np.where(convex,err,0.)


def linbound(g,x,A,b):
    # Any nonnegative dual multiplier is valid after paying positive reduced costs.
    # HiGHS is used only to suggest multipliers. No reliance on its reported objective.
    if len(b):
        fac = max(1.e-14,abs(g).max())
        r = linprog(-g/fac,A_ub=A,b_ub=b,bounds=(0.,1.),method="highs")
        require(r.success, "finite linear bound")
        dual = np.maximum(0.,-r.ineqlin.marginals*fac)
        candidate = r.x
    else:
        dual = np.zeros(0)
        candidate = (g>0.).astype(float)
    u = fsum(dual*b)+fsum(np.maximum(0.,g-A.T@dual))
    lower = fsum(g*candidate)
    require(lower <= u+1.e-10, "weak duality")
    return max(0.,u-fsum(g*x)), u-lower, dual


class Portfolio:
    def __init__(self,book,i):
        book.select(i)
        self.book,self.i,self.l = book,i,book.law
        self.old = book.off[i]
        self.d = (book.on[i]-self.old).cumsum(1)
        count = self.l.tree.width[:3]
        self.cut = np.r_[0,np.cumsum(count)]
        self.n = int(self.cut[-1])
        self.map = np.stack([a+g for a,g in zip(self.cut,self.l.tree.raw)][:3],1)
        self.node = self.map[self.l.tree.first]
        require(self.d.shape==(len(self.node),4,4) and not self.d[:,-1].any() and
                not self.d.sum(-1).any() and (self.d[:,:3]<=self.old[:,1:]).all(),"exposures")
        # Each coefficient is a known function of the current history.
        for t in range(3):
            _,pos,idx = np.unique(self.node[:,t],return_index=True,return_inverse=True)
            for z in (self.d,self.old):
                require(np.array_equal(z[:,t],z[pos[idx],t]),"nonanticipative")
        # A row B + D*q - Dprev*p can be negative in the unit square only at (p,q)=(0,1).
        rows = set()
        for j,t,m in np.argwhere(self.old+self.d < 0):
            require(0<t<3 and self.d[j,t,m]<0 and self.d[j,t-1,m]<0, "binding row")
            rows.add((int(self.node[j,t-1]),int(self.node[j,t]),int(-self.d[j,t,m]),
                      int(-self.d[j,t-1,m]),int(self.old[j,t,m])))
        self.edges = sorted(rows)
        self.A = np.zeros((len(rows),self.n))
        self.b = np.zeros(len(rows))
        for j,(r,s,a,c,b) in enumerate(self.edges):
            self.A[j,r],self.A[j,s],self.b[j] = -c/a,1.,b/a
        require((self.A.sum(1)<=self.b+1.e-15).all(), "on feasible")
        self.fee = book.cost[self.l.leaf]
        self.affine()

    def real(self,x):
        amt = self.old.astype(float)
        shift = self.d[:,:3]*x[self.node][...,None]
        amt[:,:3] += shift
        amt[:,1:] -= shift
        return amt

    def settle(self,x,den=DEN):
        require(np.isfinite(x).all() and ((x>=0.)&(x<=1.)).all() and 1<=den<=DEN,"round domain")
        nominal = (x*den).astype(np.int64)
        z = nominal.copy()
        prev = np.zeros_like(self.d[:,0])
        signed = np.zeros_like(self.d)
        actual = np.zeros_like(self.d)
        for t in range(4):
            room = self.old[:,t]-prev
            require((room>=0).all(), "zero reset")
            if t<3:
                d = self.d[:,t]
                node = self.node[:,t]
                # floor(j*abs(d)/den) <= room iff j*abs(d) <= den*(room+1)-1.
                limit = np.where(d>=0,den,(den*(room+1)-1)//np.maximum(1,-d)).min(1)
                np.minimum.at(z,node,limit)
                signed[:,t] = np.sign(d)*((abs(d)*z[node,None])//den)
            actual[:,t] = room+signed[:,t]
            prev = signed[:,t]
        require((actual>=0).all() and (z>=0).all() and (z<=nominal).all() and
                all(np.array_equal(actual.sum(j),self.old.sum(j)) for j in (1,2)), "settlement")
        return z,actual

    def feasible(self,q):
        """Clip in chronological order, with a strict margin at active ratio constraints."""
        x = np.clip(q,0.,1.)
        for t in (1,2):
            for i,j,a,c,b in self.edges:
                if self.cut[t] <= j < self.cut[t+1]:
                    if x[j]*a>b+c*x[i]-1.e-7:
                        x[j] = max(0.,min(x[j],(b+c*x[i]-1.e-7)/a))
        require(self.real(x).min()>=-2.e-9, "feasibility repair")
        return x

    def state(self,cap):
        b = self.book
        leaf = self.l.leaf
        q = cap/b.ord
        prob = b.base+ALPHA*np.einsum("nuv,nv->nu",b.tilt,q[leaf,:,0])
        physical = b.init-b.y[:,None]+(q[:,:,1:]*b.delta).cumsum(1)[leaf]
        return np.concatenate((prob[...,None],physical),-1)

    def affine(self):
        z = np.zeros(self.n)
        self.c = self.state(self.old)
        jac = []
        for t in range(3):
            q = z.copy()
            q[self.cut[t]:self.cut[t+1]] = 1.
            jac.append(self.state(self.real(q))-self.c)
        self.jac = np.stack(jac,-1)
        lo = self.c+np.minimum(0.,self.jac).sum(-1)
        hi = self.c+np.maximum(0.,self.jac).sum(-1)
        # Every amount is nonnegative and total paid for text is at most one.
        floor = self.book.base+ALPHA*np.minimum(0.,self.book.tilt.min(-1))
        require(floor.min()>0., "known probability floor")
        lo[:,:,0] = np.maximum(lo[:,:,0],floor)
        upper = np.maximum(lo**2,hi**2)
        lower = np.maximum(np.maximum(lo,-hi),0.)**2
        lower[:,:,0],upper[:,:,0] = -np.log(hi[:,:,0]),-np.log(lo[:,:,0])
        self.low = payoff(upper/self.book.scale,self.fee)
        self.high = payoff(lower/self.book.scale,self.fee)
        require(np.all(self.low<=self.high+1.e-12), "interval")

    def objective(self,moving):
        return Pricing(self,moving)


class Pricing:
    """Recursion and gradients in transformed space, followed by the root inverse."""
    def __init__(self,p,moving):
        self.p = p
        self.l = l = p.l
        self.beta = l.beta if moving else [np.full_like(x,BASE) for x in l.beta]
        self.moving = moving
        self.beta_row = np.stack([b[g] for b,g in zip(self.beta,l.tree.raw)],1)
        self.parent = [np.full_like(self.beta[0],BASE)]+[self.beta[t][l.parent[t]] for t in range(3)]
        self.vlo = self.reduce(p.low)[1]
        self.vhi = self.reduce(p.high)[1]

    def reduce(self,y):
        l = self.l
        h = utility(y,self.beta_row)
        vals = [None]*4
        for t in reversed(range(4)):
            g = l.tree.raw[t]
            b = self.beta[t]
            r = np.bincount(g,h[:,t])/l.size[t]
            if t<3:
                r += (3-t)*np.bincount(l.parent[t],l.size[t+1]*utility(vals[t+1],self.parent[t+1]))/l.size[t]
                r /= 4.-t
            vals[t] = inverse(r,b)
        return float(utility(vals[0],BASE)@l.root),vals

    def backward(self,vals,chord=None):
        # Adjoint is the coefficient of the transformed node value before its inter-node link.
        l = self.l
        weight = np.empty((l.n,4))
        errs = []
        for t,v in enumerate(vals):
            incoming = l.root if t==0 else a[l.parent[t-1]]*(l.size[t]/l.size[t-1][l.parent[t-1]])*(4.-t)/(5.-t)
            if chord is None:
                slope = der(v,self.parent[t])/der(v,self.beta[t])
            else:
                slope,err = link(v,self.vlo[t],self.vhi[t],self.parent[t],self.beta[t],chord)
                errs.append(float(incoming@err))
            a = incoming*slope
            weight[:,t]=(a/((4.-t)*l.size[t]))[l.tree.raw[t]]
        return weight,errs

    def calc(self,x,tau,cert=None):
        p = self.p
        state = p.c+np.einsum("ntmk,nk->ntm",p.jac,x[p.map])
        pr = state[:,:,0]
        require(pr.min()>0., "positive conditional")
        cost = state**2
        cost[:,:,0] = -np.log(pr)
        e = cost/p.book.scale
        largest = e.max(-1)
        y = 1.-e.sum(-1)/8.-largest/2.-p.fee
        if not tau:
            weight = (e==largest[...,None]).astype(float)
            extra = np.zeros_like(y)
        else:
            weight = np.exp(np.maximum(-745.,(e-largest[...,None])/tau))
            if cert is None:
                y -= .5*tau*np.log(weight.sum(-1))
        weight /= weight.sum(-1,keepdims=True)
        value,vals = self.reduce(y)
        adj,errs = self.backward(vals,cert)
        marginal = adj*der(y,self.beta_row)
        if cert is not None:
            require(np.all(y>=p.low-1.e-10) and np.all(y<=p.high+1.e-10), "reward enclosure")
            extra = np.maximum(0.,largest-(e*weight).sum(-1))/2.
            slack = float((marginal*extra).sum())
        de = state*2.
        de[:,:,0] = -1./pr
        scale = -(.125+.5*weight)*marginal[...,None]*de/p.book.scale
        per = np.einsum("ntm,ntmk->nk",scale,p.jac)
        grad = np.bincount(p.map.ravel(),per.ravel(),minlength=p.n)
        if cert is None:
            return value,grad
        delta,dual_gap,dual = linbound(grad,x,p.A,p.b)
        raw = value+fsum(errs)+slack+delta
        margin = 2.e-10
        upper = float(inverse(raw+margin,BASE))
        actual = float(inverse(value,BASE))
        return dict(value=actual, bound=upper, gap=upper-actual, discounted=value, convex=errs, text_max=slack,
                    linear=delta, dual_residual=dual_gap, dual=dual.tolist(), pad=margin,
                    chord=cert, temperature=tau)

    def proof(self,x,tau):
        candidates = [self.calc(x,t,c) for t in sorted({0.,tau}) for c in ([False,True] if self.moving else [False])]
        return min(candidates,key=lambda p:p["bound"])


def solve(obj,seed,stages=(1.e-4,1.e-7),limit=140):
    p = obj.p
    restrictions = [] if not len(p.b) else [dict(type="ineq",fun=lambda x:p.b-p.A@x,jac=lambda x:-p.A)]
    x = p.feasible(seed)
    history = []
    best = x.copy()
    value = obj.calc(x,0.)[0]
    for tau in stages:
        # Scale in units of the initial maximal component to avoid tiny stopping gradients.
        start = time.monotonic()
        ref,g = obj.calc(x,tau)
        fac = min(1.e7,1./max(1.e-9,abs(g).max()))
        def fun(z):
            a,b = obj.calc(z,tau)
            return -(a-ref)*fac,-b*fac
        opt = minimize(fun,x,method="SLSQP",jac=True,bounds=[(0.,1.)]*p.n,constraints=restrictions,
                       options=dict(maxiter=limit,ftol=1.e-11))
        x = p.feasible(opt.x)
        achieved = obj.calc(x,0.)[0]
        if achieved>=value:
            value,best = achieved,x.copy()
        history.append(dict(calls=int(opt.nfev), steps=int(opt.nit),status=int(opt.status),
                            value=float(inverse(achieved,BASE)),tau=tau, seconds=time.monotonic()-start))
    return best,obj.proof(best,stages[-1]),history
