"""Categorical probability and logit updates on the very same filtered observations."""
from decimal import Decimal as D,localcontext,ROUND_HALF_EVEN
from fractions import Fraction as F
from ..direct_cancel_read.task import FLYING
from ..direct_cancel_cells.model import key,category
from ..direct_repeated.study import check


STEPS = (64,256)
ARMS = ("count","variable","brier64","brier256","logit64","logit256")


def normalize(row):
    return tuple(F(a,sum(row)) for a in row)


def softmax(row):
    b = max(row)
    raw = [(v-b).exp() for v in row]
    total = sum(raw)
    return tuple(v/total for v in raw)


def quantize(probs):
    v = 10**18
    a,b = (F(int(F(x)*v),v) for x in probs[:2])
    check(0<=a+b<=1,"simplex")
    return a,b,1-a-b


def step(probs,y,h):
    return tuple(v+(int(i==y)-v)/h for i,v in enumerate(probs))


class Row:
    def __init__(self,counts):
        self.initial = self.values = tuple(a+1 for a in counts)
        self.history = []
        self.raw = {arm:normalize(self.initial) for arm in ARMS}
        with localcontext() as ctx:
            ctx.prec = 40
            ctx.rounding = ROUND_HALF_EVEN
            logits = tuple(D(a).ln() for a in self.initial)
            self.logits = dict.fromkeys(STEPS,logits)

    def learn(self,y,bench):
        y = int(y)
        check(y in (0,1,2),"target")
        self.history.append(y)
        h = sum(self.values)+1
        updated = tuple(a+int(i==y) for i,a in enumerate(self.values))
        if bench:
            bench.run("single",self.values,[y],updated)
        self.raw["variable"] = step(self.raw["variable"],y,h)
        self.values = updated
        self.raw["count"] = normalize(updated)
        check(self.raw["variable"]==self.raw["count"],"gradient identity")
        with localcontext() as ctx:
            ctx.prec = 40
            ctx.rounding = ROUND_HALF_EVEN
            for rate in STEPS:
                name = "brier"+str(rate)
                self.raw[name] = step(self.raw[name],y,rate)
                z = self.logits[rate]
                probs = softmax(z)
                z = tuple(x+(int(i==y)-r)/rate for i,(x,r) in enumerate(zip(z,probs,strict=True)))
                self.logits[rate] = z
                self.raw["logit"+str(rate)] = quantize(softmax(z))

    def finish(self,bench):
        if bench and self.history:
            bench.run("batch",self.initial,self.history,self.values)


def predict(case,rows,known,arm):
    survive = F(1)
    clear = F(not case.base)
    for pair in case.keys:
        if pair in known:
            v = known[pair]
            if v in FLYING:
                return F(1),F(0),F(0)
            if v=="cancelled":
                clear = F(0)
        else:
            d,n,c = rows[key(pair[1],"period")].raw[arm]
            check(d+n+c==1 and min(d,n,c)>=0,"forecast")
            survive *= 1-d
            clear *= n
    return 1-survive,clear,survive-clear
