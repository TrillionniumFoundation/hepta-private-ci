"""Episode-local online weighting. The engine receives neither teacher ID nor current acts."""
from fractions import Fraction as F
from math import log,log2

from ..student_teacher_stream import ledger as l

check, r = l.check, l.r
MASKS = (1,2,4,7)
MAIN = "anonymous"
ARMS = (MAIN,"share","recent","flat","three","known","pooled","none")
UNIFORM = (F(1,4),)*4
ALPHA = F(1,10)


class Weights:
    def __init__(self,size,share=F(0)):
        check(size>=2 and 0<=share<1)
        self.p = (F(1,size),)*size
        self.share = share
        self.rounds = 0
        self.wealth = F(1)
        self.fixed = (0,)*size
        self.switched = None
        self.expected = F(0)
        self.span2 = 0

    def observe(self,utility):
        """Consume one already observed teacher action after the forecast is scored."""
        size = len(self.p)
        check(len(utility)==size and all(type(u) is int for u in utility))
        self.rounds += 1
        self.expected += sum(x*u for x,u in zip(self.p,utility,strict=True))
        self.span2 += (max(utility)-min(utility))**2
        weighted = [x*F(2)**u for x,u in zip(self.p,utility,strict=True)]
        z = sum(weighted)
        self.wealth *= z
        self.p = tuple((1-self.share)*x/z+self.share/size for x in weighted)
        check(sum(self.p)==1 and min(self.p)>0)
        if self.rounds>=2:
            choices = []
            for i,u in enumerate(utility):
                prior = [v for j,v in enumerate(self.fixed) if i!=j]
                if self.switched is not None:
                    prior.append(self.switched[i])
                choices.append(u+max(prior))
            self.switched = tuple(choices)
        self.fixed = tuple(v+u for v,u in zip(self.fixed,utility,strict=True))
        # These are exact integer/rational prefix tests; no log approximation in the check.
        check(F(2)**max(self.fixed)*self.prior(False)<=self.wealth)
        if self.share and self.switched is not None:
            check(F(2)**max(self.switched)*self.prior(True)<=self.wealth)

    def prior(self,switch):
        size = len(self.p)
        keep = 1-self.share+self.share/size
        if switch:
            check(self.share and self.rounds>=2)
            return F(1,size)*keep**(self.rounds-2)*self.share/size
        return F(1,size)*keep**(self.rounds-1)

    def audit(self,switch=False):
        check(self.rounds>0 and (self.share or not switch))
        value = max(self.fixed)
        used = switch and self.switched is not None and max(self.switched)>value
        if used:
            value = max(self.switched)
        def bits(x):
            return log2(x.numerator)-log2(x.denominator)
        penalty = -bits(self.prior(used))
        gap = bits(self.wealth)-float(self.expected)
        bound = penalty+gap
        worst = penalty+log(2)*self.span2/8
        regret = float(value-self.expected)
        check(-1e-9<=gap and regret<=bound+1e-9 and bound<=worst+1e-9)
        return dict(steps=self.rounds,expected=float(self.expected),oracle=value,
                    regret=regret,penalty=penalty,gap=gap,bound=bound,hoeffding=worst,
                    used=int(used))


def suggest(context,models):
    return tuple(r.decide(context,models[i]) for i in MASKS)


class Episode:
    def __init__(self):
        self.main = Weights(4)
        self.shared = Weights(4,ALPHA)
        self.base = Weights(3)
        self.recent = UNIFORM
        self.past = []

    def predict(self):
        return {MAIN:self.main.p,"share":self.shared.p,"recent":self.recent,"flat":UNIFORM,
                "three":(*self.base.p,F(0))}

    def observe(self,scores):
        self.main.observe(scores)
        self.shared.observe(scores)
        self.base.observe(scores[:3])
        if min(scores)!=max(scores):
            take = max(scores)
            self.recent = tuple(F(v==take,scores.count(take)) for v in scores)
        self.past.append(scores)


def signature(context,actions,past):
    """Only the selector's observations count. No statement about the original raw text."""
    roster = context.observed.roster
    current = tuple(tuple(i for i,item in enumerate(roster) if item in group) for group in actions)
    return tuple(past),current
