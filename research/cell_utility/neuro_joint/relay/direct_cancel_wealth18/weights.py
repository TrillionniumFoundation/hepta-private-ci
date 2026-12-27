"""Signed 64-bit online arithmetic and separate exact-rational controls."""
from fractions import Fraction as F
from ..direct_repeated.study import check


Q,W = 1<<18,1<<24
RULES = ("step4","step8","uniform","wrong","lag","gradient")
GROUPS = ((0,1,2,3),(0,1),(2,3),(0,2),(1,3))


def allocate(floor,rem,total):
    need = total-sum(floor)
    check(0<=need<len(floor),"remainder")
    order = sorted(range(len(rem)),key=lambda k:(-rem[k],k))
    x = tuple(z+int(i in order[:need]) for i,z in enumerate(floor))
    check(min(x)>=0 and sum(x)==total,"simplex")
    return x


def lattice(p,total=Q):
    check(sum(p)==1 and min(p)>=0,"input")
    values = [v*total for v in p]
    floor = [int(v) for v in values]
    return allocate(floor,[x-y for x,y in zip(values,floor,strict=True)],total)


def predict(w,options):
    check(len(options)==len(w) in (2,4) and sum(w)==W and min(w)>=0,"state")
    check(all(len(row)==3 and sum(row)==Q and min(row)>=0 for row in options),"forecasts")
    numerators = [sum(v*t for v,t in zip(w,col,strict=True)) for col in zip(*options,strict=True)]
    return allocate([v//W for v in numerators],[v%W for v in numerators],Q)


def reserve(w,options,y,d=2):
    check(d in (2,4) and y in (0,1,2) and min(w)>0,"settlement")
    p = predict(w,options)
    den = d*Q*Q
    charges = []
    for m,row in zip(w,options,strict=True):
        h = sum((Q*int(y==k)-p[k])*(row[k]-p[k]) for k in range(3))
        num = m*(den+h-5*Q)
        check(0<num and num+den-1<1<<63,"range")
        charges.append((num+den-1)//den)
    free = W-sum(charges)
    check(free>=0,"overspend")
    q,r = divmod(free,len(w))
    return tuple(v+q+int(i<r) for i,v in enumerate(charges))


def rational(w,options,y,d):
    # A second implementation using exact, unrounded mixtures to check the inequality.
    raw = [F(sum(w[i]*options[i][j] for i in range(len(w))),W*Q) for j in range(3)]
    visible = [F(v,Q) for v in lattice(raw)]
    paid,lower = [],[]
    for i,option in enumerate(options):
        def dot(p):
            return sum((int(y==j)-p[j])*(F(x,Q)-p[j]) for j,x in enumerate(option))
        exact = w[i]*(1+dot(raw)/d)
        provisional = w[i]*(1+(dot(visible)-F(5,Q))/d)
        lower.append(exact*F(Q-6,Q))
        check(lower[-1]<=provisional<=exact,"rounding")
        paid.append(-(-provisional.numerator//provisional.denominator))
    for j in range(W-sum(paid)):
        paid[j%len(paid)] += 1
    check(sum(paid)==W and all(paid[i]>=v for i,v in enumerate(lower)),"witness")
    return tuple(paid)


def gradient(w,options,y):
    # Projection of w - gradient/8 onto the simplex, then the same weight lattice.
    p = [F(sum(w[i]*options[i][j] for i in range(len(w))),W*Q) for j in range(3)]
    trial = [F(m,W)+sum((int(y==k)-p[k])*F(x,Q) for k,x in enumerate(row))/4
             for m,row in zip(w,options,strict=True)]
    top = sorted(trial,reverse=True)
    for k in range(1,len(top)+1):
        bias = (sum(top[:k])-1)/k
        if k==len(top) or top[k]<=bias:
            projected = [max(F(0),v-bias) for v in trial]
            return lattice(projected,W)
    raise ValueError("projection")


class State:
    def __init__(self,k):
        check(k in (2,4),"size")
        self.w = {rule:(W//k,)*k for rule in RULES}
        self.pending = None
        self.delayed = None

    def forecast(self,options):
        check(self.pending is None,"unresolved label")
        self.pending = options
        return {rule:predict(w,options) for rule,w in self.w.items()}

    def settle(self,y):
        check(self.pending is not None and y in (0,1,2),"receipt")
        options = self.pending
        changed = {}
        for rule,w in self.w.items():
            if rule=="uniform" or (rule=="lag" and self.delayed is None):
                changed[rule] = w
            elif rule=="gradient":
                changed[rule] = gradient(w,options,y)
            else:
                rows,label = self.delayed if rule=="lag" else (options,(y+1)%3 if rule=="wrong" else y)
                d = 4 if rule=="step8" else 2
                updated = reserve(w,rows,label,d)
                check(updated==rational(w,rows,label,d),"integer reference")
                changed[rule] = updated
        self.w = changed
        self.delayed = (options,y)
        self.pending = None
