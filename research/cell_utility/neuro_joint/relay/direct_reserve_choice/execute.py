"""Use one response from the sent request and never reuse a future credit."""
from datetime import timedelta
from heapq import heappop,heappush
from prefix import root
from ..direct_queue.replay import LAGS,ZERO,calendar,usec
from ..direct_queue.state import State,announce,confirm,receive
from ..direct_repeated.study import IDS,TEACHERS,bit,check


LIMITS = (0,12,24,60,None)


class Budget:
    def __init__(self,limit,refund,fallback):
        check(limit is None or type(limit) is int and limit>=0,"tenths")
        check(fallback in IDS,"fallback")
        self.limit,self.refund,self.fallback = limit,refund,fallback
        self.used = self.high = self.offers = self.accepted = self.credits = 0
        self.open = {}
        self.ordinal = 0

    def choose(self,proposal):
        check(proposal in IDS,"proposal")
        teacher = self.fallback
        if proposal!=self.fallback:
            self.offers += 1
            if self.limit is None or self.used+12<=self.limit:
                self.used += 12
                self.high = max(self.high,self.used)
                self.accepted += 1
                teacher = proposal
        req = announce(self.ordinal,teacher)
        self.open[req] = teacher
        self.ordinal += 1
        return req,teacher

    def apply(self,req,msg):
        check(req in self.open,"no matching pending request")
        z = receive(req,msg)
        teacher = self.open.pop(req)
        if teacher!=self.fallback and z==1 and self.refund:
            self.credits += 1
            self.used -= 10
        check(self.used==12*self.accepted-10*self.credits>=0,"balance")
        return z

    def audit(self):
        return dict(offered=self.offers,accepted=self.accepted,credits=self.credits,
                    spent10=self.used,peak10=self.high,outstanding=len(self.open))


def schedule(tasks,dates,prior,keyed,lag,anchor,limit,refund,fixed=None):
    monitor = Budget(limit,refund,anchor)
    state = State(prior)
    heap,choices,arrivals,events = [],[],[],[]
    positions = {k:j for j,k in enumerate(sorted(tasks))}
    posted = []
    for seq,(now,k,t,starts,ends) in enumerate(dates):
        while heap and heap[0][0]<=now:
            at,s,key,trial,i,req = heappop(heap)
            check(s<seq and req==announce(s,i),"order")
            msg = confirm(req,bit(tasks[key][i][trial]))
            z = monitor.apply(req,msg)
            state.observe(key if keyed else None,i,z)
            events.append((1,positions[key],i,z))
            arrivals.append((seq,s,at.isoformat(),msg.hex(),monitor.used))
        if fixed is None:
            proposal = state.action(k if keyed else None)
            req,i = monitor.choose(proposal)
            if lag is not None:
                heappush(heap,(ends[i]+timedelta(seconds=lag),seq,k,t,i,req))
        else:
            proposal = i = fixed
            req = announce(seq,i)
        events.append((0,positions[k],i,-1))
        choices.append((k,t,i,usec(starts[i]-now),usec(ends[i]-starts[i])))
        posted.append((k,t,now.isoformat(),proposal,req.hex(),monitor.used))
    active = fixed is None
    m,n = len(arrivals),len(choices)
    check(m+len(monitor.open)==(n if active else 0),"partition")
    check(len(heap)==(n-m if lag is not None and active else 0),"late")
    check(limit is None or monitor.high<=limit,"risk limit")
    profile = monitor.audit()
    profile.update(request=2*n,reported=2*m,late=2*len(heap),
                   lost_reports=n if active and lag is None else 0,extra_key_once=32*len(tasks) if keyed else 0)
    return profile,root([posted,arrivals]),choices,events


def run_domain(tasks,fitted,selectors):
    rate = fitted["rate"]
    anchor = selectors["worst"]
    dates = calendar(tasks,ZERO)
    names = {**dict(zip(TEACHERS,IDS,strict=True)),**selectors,"leader":fitted["order"][0]}
    paths,metrics,hashes = {},{},{}
    def add(name,keyed,lag,limit,refund,fixed=None):
        costs,digest,choices,events = schedule(tasks,dates,rate,keyed,lag,anchor,limit,refund,fixed)
        paths[name] = (costs,choices,events)
        metrics[name] = list(costs.values())
        hashes[name] = digest
        return costs
    for k,i in names.items():
        costs = add(k,False,None,0,False,i)
    for mode,keyed in (("global",False),("keyed",True)):
        for lag in LAGS:
            for cap in LIMITS:
                for rule,flag in (("credit",True),("no_credit",False)):
                    if cap is None and not flag:
                        continue
                    add(f"{mode}/{lag}/{cap}/{rule}",keyed,lag,cap,flag)
    return dict(legend=list(costs),counts=metrics,roots=hashes),paths
