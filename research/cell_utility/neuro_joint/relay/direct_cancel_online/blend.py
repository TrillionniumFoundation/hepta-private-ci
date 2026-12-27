"""Scalar sufficient statistics and independent gradient recursions."""
from fractions import Fraction as F
from ..direct_cancel_cells.model import LABELS
from ..direct_repeated.study import check


CENTERS = {"zero":F(0),"half":F(1,2)}
METHODS = ("local","dense","mid","ridge_zero","ridge_half","projected_zero","projected_half","gd")


def clip(x):
    return min(max(F(0),x),F(1))


def combine(a,b,x):
    return tuple(p+x*(q-p) for p,q in zip(a,b,strict=True))


def geometry(a,b,y):
    check(y in LABELS and sum(a)==sum(b)==1 and min(a+b)>=0,"input")
    d = [v-u for u,v in zip(a,b,strict=True)]
    c = sum(z*z for z in d)
    g = d[LABELS.index(y)]-sum(x*z for x,z in zip(a,d,strict=True))
    return c,g


def objective(c,g,x):
    return x*(c*x-2*g)


def optimum(c,g):
    if c==0:
        check(g==0,"constant")
        return F(0)
    return clip(g/c)


class State:
    def __init__(self):
        self.C,self.G,self.gd = F(0),F(0),F(0)
        self.unbounded = dict(CENTERS)
        self.projected = dict(CENTERS)
        self.exception = {k:0 for k in CENTERS}

    def weights(self):
        out = dict(local=F(0),dense=F(1),mid=F(1,2),gd=self.gd)
        for key,h in CENTERS.items():
            unbounded = (h+self.G)/(1+self.C)
            check(unbounded==self.unbounded[key],"identity")
            out["ridge_"+key] = clip(unbounded)
            out["projected_"+key] = self.projected[key]
        return out

    def observe(self,a,b,y):
        c,g = geometry(a,b,y)
        self.C += c
        self.G += g
        self.gd = clip(self.gd+(g-c*self.gd)/2)
        for key,h in CENTERS.items():
            u = self.unbounded[key]
            self.unbounded[key] = u+(g-c*u)/(1+self.C)
            z = self.projected[key]
            self.projected[key] = clip(z+(g-c*z)/(1+self.C))
            self.exception[key] += int(self.projected[key]!=clip(self.unbounded[key]))
        self.weights()


def identity(sequence,key):
    C = G = played = bound = surplus = F(0)
    h = CENTERS[key]
    def penalty(x):
        return objective(C,G,x)+(x-h)**2
    current = h
    for c,g,x in sequence:
        check(current==x,"forecast")
        value = objective(c,g,x)
        before = penalty(x)
        C += c
        G += g
        current = clip((h+G)/(1+C))
        after = penalty(current)
        paid = before+value-after
        cap = 2*c/(1+C)
        check(0<=paid<=cap,"stability")
        surplus += paid
        bound += cap
        played += value
    check(played==penalty(current)+surplus,"identity")
    best = optimum(C,G)
    regret = played-objective(C,G,best)
    cap = bound+(h-best)**2
    check(regret<=cap,"observed regret")
    return dict(observed=regret,bound=cap,surplus=surplus,curvature=C)
