"""Sparse event trigger. Same ledger and HIA primitives, paid even while monitoring."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import paid_gate as g


class Wake(g.Paid):
    def __init__(self,domain,parent,protected=True,engine=None,budget=g.BUDGET):
        super().__init__(domain,parent,'hard' if protected else 'raw',None,engine,budget)
        self.single=[0,0]
        self.age=0

    def begin(self,quotes,deadline):
        g.need(self.closed is None and self.trial is None,'settle required')
        g.need(type(deadline) is int and deadline>0 and len(quotes)==2 and
             all(len(q)==4 and all(type(v) is int for v in q) and
             0<=q[0]<=q[1] and 0<q[2]<=q[3] for q in quotes),'contract')
        self.deadline=deadline
        self.time=self.fee=self.over=0
        self.quotes=tuple(tuple(q) for q in quotes)
        self.risk_skip=self.time_skip=0
        self.offer=self.on=False
        self.monitor=0
        d,b=self.domain,self.base
        a=1-b
        protected=self.rule=='hard'
        due=g.full_time(d,b,quotes[b],False)
        if due>deadline:
            self.closed='baseline_not_guaranteed'
            return None
        self.arm=b
        if protected and self.ledger.available==0:self.fixed=True
        if due<deadline and not self.fixed:
            self.monitor=1
            self.deadline-=1
            self.ledger.lower-=1
            self.ledger.twice-=2
            singleton=self.age==1 and self.single[b]==2
            lo=g.posted_bound(quotes[b])[0]
            hi=g.posted_bound(quotes[a])[1]
            if singleton or 4*hi<3*lo:
                if max(g.full_time(d,i,quotes[i],True) for i in (0,1))>self.deadline:
                    self.time_skip=1
                elif protected and not self.ledger.reserve(lo*g.MIN[d][b],hi*g.MAX[d][a],
                                                          4+g.MAX[d][b],4+g.MAX[d][a]):
                    self.risk_skip=1
                else:
                    self.on=True
                    self.over=2
                    self.w=self.features.read()
                    proposal=list(self.w)
                    if singleton:proposal[b]=g.Q//4 if b else 3*g.Q//4
                    diff=g.estimate(proposal,b,b,quotes[b])-g.estimate(proposal,b,a,quotes[a])
                    if 40*diff>=256*g.Q**3:self.arm=a
        elif not self.fixed:self.time_skip=1
        self.trial=g.launch(d,self.parent,self.arm)
        return self.arm

    def finish(self):
        old=self.base
        row=super().finish()
        row['time']+=self.monitor
        row['extra']+=self.monitor
        row['monitor']=self.monitor
        row['awake']=int(self.on)
        if self.monitor:
            if self.age and self.base!=old:
                self.single[old]=min(2,self.single[old]+1) if self.age==1 else 0
                self.age=1
            else:self.age=min(2,self.age+1)
        else:
            # No free monitoring across an unobserved interval.
            self.age=0
            self.single=[0,0]
        return row
