"""At a single frozen clock, keep only previously observed public statuses locally."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_read.task import query,order,decide,FLYING,VALID
from ..direct_cancel_cells.model import evaluate
from ..direct_cancel_graph.edges import merge,summarize


TOPOLOGY = ("ring","dense")
RECALL = ("none","train","live")
ARMS = tuple((t,u,r) for t in TOPOLOGY for u in (0,1) for r in RECALL)


def conditional(case,table,seen):
    known = [seen[k] for k in case.keys if k in seen]
    check(all(status in VALID for status in known),"invalid")
    if any(s in FLYING for s in known):
        return F(1),F(0),F(0)
    rest = [day for flight,day in case.keys if (flight,day) not in seen]
    return evaluate(case.base or "cancelled" in known,rest,None,[("period",table)])


def observe(tools,case,known):
    reads = 0
    def fetch(pair):
        nonlocal reads
        if pair in known:
            check(known[pair] in VALID,"stored")
            return known[pair]
        reads += 1
        v = query(tools,pair)
        check(v in VALID,"missing status")
        return v
    y,events = decide(case.base,order(case.keys,"date",{}),fetch)
    return y,events,reads


class Memory:
    def __init__(self,train,tables):
        self.train = dict(train)
        self.live = dict(train)
        self.tables = tables
        self.new = summarize({})

    def predict(self,case):
        hits = [sum(k in a for k in case.keys) for a in (self.train,self.live)]
        out = {}
        for t in TOPOLOGY:
            for u in (0,1):
                table = merge([self.tables[t],self.new]) if u else self.tables[t]
                for r,seen in zip(RECALL,({},self.train,self.live),strict=True):
                    out[t,u,r] = conditional(case,table,seen)
                if hits[0]==hits[1]:
                    check(out[t,u,"train"]==out[t,u,"live"],"no new match")
        return out,hits[0],hits[1]-hits[0]

    def purchase(self,tools,case):
        # Two independent acquisitions, with the same input memory.
        y,events,n = observe(tools,case,{})
        label,other,m = observe(tools,case,self.live)
        check((label,other)==(y,events),"immutable epoch")
        added = {}
        for k,v in other:
            if k in self.live:
                check(self.live[k]==v,"inconsistent")
            else:
                added[k] = v
        check(len(added)==m and len(events)==n,"billing")
        self.live.update(added)
        self.new = merge([self.new,summarize(added)])
        return y,events,n,m
