"""Occupancy of terminal atoms independent of the common exogenous law."""
from pool import *
from itertools import product
from math import prod
class Union:
    def __init__(self,p,batch):
        self.p=p
        self.batch=batch
        self.table=measure(batch)
        self.terminal={}
        self.next={}
        for t in self.table:
            self.terminal.setdefault(t.path,[]).append(t)
            for j,(a,e) in enumerate(t.path):
                self.next.setdefault(t.path[:j],{}).setdefault(a,set()).add(e)

    def branches(self,h):
        for a,events in sorted(self.next.get(h,{}).items()):
            yield tuple(h+((a,e),) for e in sorted(events))

    def size(self,h=()):
        return len(self.terminal.get(h,()))+sum(prod(self.size(k) for k in children) for children in self.branches(h))

    def pure(self,h=()):
        for t in self.terminal.get(h,()):
            yield (t,)
        for children in self.branches(h):
            for choice in product(*(self.pure(k) for k in children)):
                yield sum(choice,())

    def count(self,h=()):
        return len(self.terminal.get(h,()))+sum(max(self.count(k) for k in children)
                                             for children in self.branches(h))
