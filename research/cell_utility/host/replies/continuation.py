"""Workspace-local statistics. Callers hold the Answers lock for every operation."""
import math
from .memory import MASK,check


class Continuation:
    def __init__(self):
        self.counts=[{} for _ in MASK]
        self.totals=[{} for _ in MASK]
        self.widths=[{} for _ in MASK]

    @staticmethod
    def _change(table,key,difference):
        before=table.get(key,0)
        after=before+difference
        check(after>=0)
        if after:
            table[key]=after
        elif before:
            del table[key]
        return int(after!=0)-int(before!=0)

    def _update(self,data,sign):
        for key,n in data.items():
            change=sign*n
            for order in range(5,-1,-1):
                prefix=key>>9
                self._change(self.totals[order],prefix,change)
                change=self._change(self.counts[order],key,change)
                if change==0:
                    break
                self._change(self.widths[order],prefix,change)
                if order:
                    key&=(1<<(9*order))-1

    def apply(self,table,delta):
        self._update(delta,1)
        table.update(delta)

    def remove(self,table):
        self._update(table,-1)

    def probability(self,key):
        y=key&511
        p=(256*self.counts[0].get(y,0)+1)/(256*self.totals[0].get(0,0)+257)
        for j in range(1,6):
            prefix=(key>>9)&MASK[j]
            total=self.totals[j].get(prefix,0)
            if total:
                mass=self.counts[j].get((prefix<<9)|y,0)
                p=(max(0,4*mass-3)+3*self.widths[j][prefix]*p)/(4*total)
        return p

    def score(self,delta):
        return -math.fsum(n*math.log2(self.probability(k)) for k,n in delta.items())/sum(delta.values())
