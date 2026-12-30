"""Ordered one-lie search with 11 exact Boolean responses. Standard library only."""
from functools import lru_cache
from math import comb
import json
@lru_cache(None)
def split(state,r):
    if len(state)<=1:return 0
    a=state.count('A')
    w=len(state)+r*a
    if r<=0 or w>1<<r:return None
    for _,k in sorted((abs(2*(a+(r-1)*state[:k].count('A')+state[:k].count('B'))-w),k)
                       for k in range(1,len(state))):
        l,h=state[:k],state[k:]
        if split(l+'B'*h.count('A'),r-1) is not None and split('B'*l.count('A')+h,r-1) is not None:return k
    return None
class Threshold:
    def __init__(self,n=128):
        self.s='A'*n
        if split(self.s,11) is None:raise ValueError('insufficient depth')
        self.values=list(range(n));self.calls=0
    def question(self):
        if len(self.values)==1:return None
        k=split(self.s,11-self.calls)
        return self.values[k]
    def observe(self,answer):
        q=self.question()
        if q is None or answer not in (0,1):raise ValueError('invalid')
        live=[(v,'A' if f=='A' and (v>=q)==answer else 'B')for f,v in zip(self.s,self.values)
              if f=='A' or (v>=q)==answer]
        if not live:raise ValueError('contradiction')
        self.s=''.join(k for v,k in live);self.values=[v for v,k in live]
        self.calls+=1
    def value(self):
        if len(self.values)!=1:raise ValueError('incomplete')
        return self.values[0]
def grade():
    lengths={}
    for t in range(128):
        for fault in range(12):
            s=Threshold()
            while (q:=s.question()) is not None:s.observe((t>=q)^(s.calls+1==fault))
            if s.value()!=t:raise ValueError('mismatch')
            lengths[s.calls]=lengths.get(s.calls,0)+1
    if max(lengths)!=11 or 128*(1+10)<=2**10:raise ValueError('bound')
    return dict(cases=128*12,counts=lengths,first=Threshold().question(),sphere_ten=128*11,slots=2**10)
if __name__=='__main__':print(json.dumps(grade(),sort_keys=True))
