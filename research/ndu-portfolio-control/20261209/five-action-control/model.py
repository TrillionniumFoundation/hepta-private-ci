"""Finite five-action portfolio, inverse recursive utility, and exact linear oracles."""
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np


def g(z, intrinsic):
    return z / (1 + intrinsic*z)


def rational(x):
    return F(str(x))


class Portfolio:
    def __init__(self, path, static=False):
        data = json.loads(Path(path).read_bytes())
        self.actions = data["actions"]
        self.static = static
        self.blocks = 1 if static else 2
        self.n = 4*self.blocks
        self.N = data["N"]
        self.p = np.array([F(data["bits"].count(b),self.N) for b in (0,1)],dtype=object)
        self.Q = np.array([[rational(v) for v in row] for row in data["gram"]],dtype=object)
        self.Q = (self.Q + self.Q.T)/2
        self.target = np.array(list(map(rational,data["target"])),dtype=object)
        self.child = np.array([[rational(v) for v in row] for row in data["child"]],dtype=object)
        self.offset = np.array([F(int(a == 4)) for b in range(2) for a in range(5)],dtype=object)
        self.D = np.full((10,self.n),F(0),dtype=object)
        for b,a in itertools.product(range(2),range(4)):
            j = (0 if static else b)*4+a
            self.D[5*b+a,j] = F(1)
            self.D[5*b+4,j] = F(-1)
        self.Qred = self.D.T@self.Q@self.D
        self.rlinear = 2*self.D.T@(self.Q@self.offset-self.target)
        self.rconstant = 1+self.offset@self.Q@self.offset-2*self.offset@self.target
        self.zlinear = np.stack([self.child[b]@self.D[5*b:5*b+5,:] for b in (0,1)])
        self.zconstant = self.child[:,4]
        self.costlinear = 15*(self.p[0]*self.D[0,:]+self.p[1]*self.D[5,:])
        self.pure = self.pure_portfolios()
        self.vertices = self.eligible_vertices()
        self.fast = {k:np.asarray(getattr(self,k),dtype=float) for k in
                     ("p","Qred","rlinear","rconstant","zlinear","zconstant","costlinear")}

    def pure_portfolios(self):
        portfolios = []
        for choices in itertools.product(range(5),repeat=self.blocks):
            portfolios.append(tuple(F(int(choices[b] == a)) for b in range(self.blocks) for a in range(4)))
        return portfolios

    def eligible_vertices(self):
        # The image of probability mass on deterministic rules is the whole product
        # simplex. A single cost cut needs at most two support points in that lift.
        cost = lambda x: sum(x[i]*self.costlinear[i] for i in range(self.n))
        low = [(x,cost(x)) for x in self.pure if cost(x)<=4]
        high = [(x,cost(x)) for x in self.pure if cost(x)>4]
        vertices = {x for x,c in low}
        for x,c in low:
            for y,d in high:
                t = (4-c)/(d-c)
                vertices.add(tuple((1-t)*a+t*b for a,b in zip(x,y,strict=True)))
        return np.asarray(sorted(vertices),dtype=object)

    def evaluate(self, x, exact=False):
        m = self.__dict__ if exact else self.fast
        p,qr,rl,rc,zl,zc,cl = [m[k] for k in ("p","Qred","rlinear","rconstant","zlinear","zconstant","costlinear")]
        i,j = (F(1,4),F(1,8)) if exact else (.25,.125)
        z = zc+zl@x
        inner = p@g(z,i)
        w = g(inner,j)
        grad = ((p/(1+i*z)**2)@zl)/(1+j*inner)**2
        risk = rc+rl@x+x@qr@x
        return w, grad, risk, rl+2*(qr@x), 130+cl@x

    def lower(self, x, eta):
        """Global affine minorant of W+eta R using exact Hessian or secant bounds."""
        w,gw,r,gr,_ = self.evaluate(x,True)
        hess = 2*eta*self.Qred.copy()
        for p,c in zip(self.p,self.zlinear,strict=True):
            hess -= F(3,4)*p*np.outer(c,c)
        if positive_definite(hess):
            slope = gw+eta*gr
            value = w+eta*r
            kind = "certified Hessian lower bound and tangent"
        else:
            # Child chords dominate a linear minorant; the parent is monotone and
            # its own chord lies below it over the entire attainable interval.
            i,j=F(1,4),F(1,8)
            lo=np.min(self.child,axis=1)
            hi=np.max(self.child,axis=1)
            slopes=1/((1+i*lo)*(1+i*hi))
            low_parent,high_parent=self.p@g(lo,i),self.p@g(hi,i)
            slope_parent=1/((1+j*low_parent)*(1+j*high_parent))
            z=self.zconstant+self.zlinear@x
            inner=self.p@(g(lo,i)+slopes*(z-lo))
            minor=g(low_parent,j)+slope_parent*(inner-low_parent)
            slope=slope_parent*((self.p*slopes)@self.zlinear)+eta*gr
            value=minor+eta*r
            assert positive_definite(self.Qred)
            kind="global concave chords and PSD risk tangent"
        lo = value+min((self.vertices-x)@slope)
        return lo,kind

    def risk_lower(self,x):
        assert positive_definite(self.Qred)
        _,_,r,gr,_=self.evaluate(x,True)
        return r+min((self.vertices-x)@gr)

    def weights(self,x):
        return (self.offset+self.D@x).reshape(2,5)


def positive_definite(matrix):
    """Exact symmetric elimination without computing any irrational square roots."""
    work=matrix.copy()
    for j in range(len(work)):
        pivot=work[j,j]
        if pivot <= 0:
            return False
        indices=slice(j+1,len(work))
        v=work[indices,j].copy()
        work[indices,indices] -= np.outer(v,v)/pivot
    return True
