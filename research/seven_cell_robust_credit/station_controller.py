"""Full-information controller with a two-period public clock and explicit unsettled risk."""
from collections import deque
from dataclasses import dataclass
import os
from quarter_bare import mapped
from sense_prepare import check

LOCK = "8868c5539360a6f74fdfd7042775bd6f0ea033d3fe871de9ac5c02f5f8e6b99b"
Q = 4096
BUDGET = 4096
K = 8
LIMIT = 1<<38
BAD = (1<<64)-1


class Machine:
    def __init__(self,folder):
        self.owned = []
        try:
            functions = mapped(folder,LOCK,"station",self.owned)
            for name in ("update","reserve","fraction","refund"):
                setattr(self,name,functions["station_"+name])
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.owned:
            os.close(self.owned.pop())


def bounded(norm2,v,g):
    # ||r|| <= Q sqrt(K V) + sqrt(K) G / 2, including the rounding term.
    rest = 4*norm2-4*Q*Q*K*v-K*g*g
    return rest<=0 or rest*rest<=16*Q*Q*K*K*g*g*v


class Lane:
    def __init__(self):
        self.w = [0]*K
        self.scores = [0]*K
        self.virtual = self.v = self.g = self.updates = 0

    def mixture(self,h,bits,base):
        total = sum(self.w)
        numerator = sum(w for w,a in zip(self.w,bits,strict=True) if a)
        p = h.fraction(numerator,total,base)
        check(0<=p<=Q and (abs(2*p*total-2*numerator*Q)<=total if total else p==Q*base),
              "fraction")
        return p

    def apply(self,h,bits,p,gain):
        self.virtual += p*gain
        self.v += gain*gain
        self.g += abs(gain)
        self.updates += 1
        norm2 = 0
        for j,a in enumerate(bits):
            self.scores[j] += gain*a
            value = h.update(self.w[j],a,p,gain+1088)
            check(0<=value<=LIMIT and value==max(0,self.w[j]+(a*Q-p)*gain),"regret")
            check(value>=self.scores[j]*Q-self.virtual,"expert bound")
            norm2 += value*value
            self.w[j] = value
        check(bounded(norm2,self.v,self.g),"norm bound")

    def report(self):
        return dict(n=self.updates,weights=self.w,scores=self.scores,virtual=self.virtual,
                    norm2=sum(v*v for v in self.w),V=self.v,G=self.g)


@dataclass(frozen=True)
class Order:
    t: int
    votes: tuple
    base: int
    p: int
    coin: int
    proposed: int
    actual: int
    held: int
    leader: int


def exposure(action,base):
    return 1088*max(action-base,0)+960*max(base-action,0)


class Account:
    def __init__(self,h,initial=BUDGET):
        check(0<=initial<=1<<20,"budget")
        self.h = h
        self.cash = self.initial = self.low = initial
        self.opened = deque()
        self.lanes = [Lane(),Lane()]
        self.next = self.closed = self.intercepts = 0
        self.worst = self.relative = self.reward = self.parent = self.proposal = self.ftl = 0

    def invariant(self):
        owed = sum(o.held for o in self.opened)
        check(self.cash==self.initial+self.relative-owed and 0<=self.cash<1<<32,"balance")
        check(self.closed+len(self.opened)==self.next and len(self.opened)<=2,"orders")
        self.low = min(self.cash,self.low)

    def issue(self,t,votes,base,coin):
        check(t==self.next and self.closed==max(0,t-1) and len(self.opened)<2,"causal sequence")
        check(type(base) is int and base in (0,1) and type(coin) is int and 0<=coin<Q,"order")
        bits = tuple(votes)
        check(len(bits)==K and all(type(v) is int and v in (0,1) for v in bits),"votes")
        total = [x+y for x,y in zip(self.lanes[0].scores,self.lanes[1].scores,strict=True)]
        leader = bits[total.index(max(total))]
        p = self.lanes[t%2].mixture(self.h,bits,base)
        result = self.h.reserve(self.cash,base,p,coin)
        check(result!=BAD,"reserve")
        after,flags = divmod(result,4)
        proposed,actual = divmod(flags,2)
        check(proposed==int(coin<p),"decision")
        check(actual==(proposed if self.cash>=exposure(proposed,base) else base),"budget veto")
        held = exposure(actual,base)
        check(after+held==self.cash,"debit")
        item = Order(t,bits,base,p,coin,proposed,actual,held,leader)
        self.intercepts += actual!=proposed
        self.cash = after
        self.opened.append(item)
        self.next += 1
        self.invariant()
        return item

    def settle(self,t,gain):
        check(type(gain) is int and -1088<=gain<=960,"observed")
        check(self.opened and t==self.closed+2 and self.opened[0].t==t-2 and t>=self.next,"maturity")
        item = self.opened[0]
        delta = (item.actual-item.base)*gain
        after = self.h.refund(self.cash,item.base,item.actual,gain+1088)
        check(after==self.cash+item.held+delta and after>=self.cash,"settled credit")
        self.lanes[t%2].apply(self.h,item.votes,item.p,gain)
        self.relative += delta
        self.worst = min(self.worst,self.relative)
        self.proposal += gain*item.proposed
        self.ftl += gain*item.leader
        self.reward += gain*item.actual
        self.parent += gain*item.base
        self.opened.popleft()
        self.closed += 1
        self.cash = after
        self.invariant()

    def report(self):
        check(not self.opened and self.next==self.closed,"terminal")
        values = [v.report() for v in self.lanes]
        numerator = sum(x["virtual"] for x in values)
        scores = [sum(u["scores"][j] for u in values) for j in range(K)]
        bounds = [sum(u["weights"][j] for u in values) for j in range(K)]
        draw = numerator-Q*self.proposal
        reserve = self.proposal-self.reward
        check(all(Q*(s-self.reward)<=b+draw+Q*reserve for s,b in zip(scores,bounds,strict=True)),"gap")
        check(self.reward-self.parent==self.relative and self.worst>=-self.initial,"floor")
        return dict(n=self.closed,cash=self.cash,min_available=self.low,worst_prefix=self.worst,
                    interceptions=self.intercepts,refunds=self.closed,leader=self.ftl,parent=self.parent,
                    proposal=self.proposal,actual=self.reward,relative=self.relative,virtual=numerator,
                    sampling=draw,reserve_cost=reserve,expert=scores,bound=bounds,lanes=values)
