"""Post-protocol check. Optimal stopping for a small, explicitly factorised empirical time model."""
from functools import lru_cache
from math import exp
from control import GAMMA,EXPIRY,aggregate,entry


class Stopping:
    def __init__(self,calibration):
        self.sample=[g['stages'] for g in calibration]

    @lru_cache(maxsize=None)
    def choice(self,j,remain_ns):
        # In this empirical model, a stop draws a paired (write latency, terminal quality)
        # and a continuation independently draws the next computation time.
        pay=[row[j]['moment'] if row[j]['exit_ns']<=remain_ns else exp(GAMMA*EXPIRY)
             for row in self.sample]
        stop=sum(pay)/len(pay)
        if j==2:
            return stop,False
        values=[self.choice(j+1,remain_ns-row[j+1]['compute_ns'])[0] for row in self.sample]
        go=sum(values)/len(values)
        return (go,True) if go<stop else (stop,False)

    def action(self,group,budget):
        left=budget
        for j,step in enumerate(group['stages']):
            left-=step['compute_ns']
            if not self.choice(j,left)[1]:
                return j
        raise ValueError('missing terminal stage')

    def replay(self,groups,budget):
        delivered=[entry(g,self.action(g,budget)) for g in groups]
        return aggregate(delivered,budget)
