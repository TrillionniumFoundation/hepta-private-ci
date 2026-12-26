"""Tight counterfactual bounds for a single rounded set-F1 observation. No labels needed."""
from collections import Counter
from functools import lru_cache

from quarter_bare import mapped
from sense_prepare import check

INVALID = (1<<64)-1
NONE = INVALID-1
FREE = 1<<19
LOCK = "b067d2f5732252b525710244b98c8e2c5caf1641e54af0f60017f7c516a9083c"


def reference(a,k,h):
    return 20000*h//(a+k) if a+k else 10000


def feasible(n,a,h,r):
    if not a and r==10000:
        return 0,0
    lo = max(a+h,1+(20000*h)//(r+1))
    hi = min(n+h,20000*h//r) if r else n+h
    return (lo-a,hi-a) if lo<=hi else None


def overlap(n,a,b,c,k,h):
    left = max(0,h+c-a)
    right = max(0,k-h+a+b-c-n)
    return left+right,min(h,c)+min(k-h,b-c)


def clamp(x,low,high):
    return max(low,min(high,x))


def score(mask,y):
    return reference(mask.bit_count(),y.bit_count(),(mask&y).bit_count())


class Kernel:
    def __init__(self,folder):
        self.fds = []
        try:
            self.ops = mapped(folder,LOCK,"sharp",self.fds)
            self.counts = Counter()
            self.cached = lru_cache(maxsize=65536)(self._bounds)
        except BaseException:
            self.close()
            raise

    def close(self):
        import os
        if hasattr(self,"cached"):
            self.cached.cache_clear()
        while self.fds:
            os.close(self.fds.pop())

    def call(self,name,*args):
        check(all(type(v) is int and 0<=v<=INVALID for v in args),"unsigned domain")
        self.counts[name] += 1
        return self.ops["sharp_"+name](*args)

    def sizes(self,n,a,h,r):
        value = self.call("sizes",n,a,h,r)
        check(value!=INVALID,"observation domain")
        result = None if value==NONE else divmod(value,2*FREE)
        check(result==feasible(n,a,h,r),"preimage")
        return result

    def edge(self,n,a,b,c,k,h,upper):
        value = self.call("band",n,a,b,c,k,h)
        band = divmod(value,32)
        check(value!=INVALID and band==overlap(n,a,b,c,k,h),"feasible overlap")
        j = band[int(upper)]
        reward = self.call("score",b,k,j)
        check(reward==reference(b,k,j),"reward")
        return reward,k,h,j

    def _bounds(self,n,a,b,c,r):
        lower,upper = [],[]
        for h in range(a+1):
            possible = self.sizes(n,a,h,r)
            if possible is None:
                continue
            lo,hi = possible
            # The lower endpoint decreases then increases. The upper one does the reverse.
            # For a blank comparison output only k=0 scores, hence take hi and lo.
            x = clamp(h+n-a-b+c,lo,hi) if b else hi
            y = clamp(h+b-c,lo,hi) if b else lo
            lower.append(self.edge(n,a,b,c,x,h,False))
            upper.append(self.edge(n,a,b,c,y,h,True))
        check(bool(lower),"impossible logged score")
        return min(lower),max(upper)

    def assess(self,n,executed,alternative,r):
        check(all(type(x) is int for x in (n,executed,alternative,r)) and
              0<=n<=FREE and 0<=r<=10000 and min(executed,alternative)>=0 and
              max(executed,alternative).bit_length()<=n,"protocol")
        a,b,c = executed.bit_count(),alternative.bit_count(),(executed&alternative).bit_count()
        check(max(a,b)<=12,"output width")
        self.counts["queries"] += 1
        return self.cached(n,a,b,c,r)

    def interval(self,n,action,contrast,r):
        low,high = self.assess(n,action,contrast,r)
        check(0<=low[0]<=high[0]<=10000,"range")
        return low[0],high[0]


def witness(n,a,b,cell,expected):
    # Produce a set with the extremal return. Select leading bits in each Venn region.
    score_b,k,h,j = cell
    def take(mask,count):
        check(0<=count<=mask.bit_count(),"region")
        if count==mask.bit_count():
            return mask
        out = 0
        for step in range(count):
            bit = mask&-mask
            mask -= bit
            out |= bit
        return out
    inter = a&b
    outside = ((1<<n)-1)^(a|b)
    for u in range(inter.bit_count()+1):
        q = h-u
        v = j-u
        z = k-u-q-v
        if 0<=q<=(a&~b).bit_count() and 0<=v<=(b&~a).bit_count() and 0<=z<=outside.bit_count():
            if z>512:
                # Here use counts directly. The outside region can be arbitrarily large.
                check(u+q+v+z==k and reference(a.bit_count(),k,u+q)==expected and
                      reference(b.bit_count(),k,u+v)==score_b,"large witness")
                return
            y = take(inter,u)|take(a&~b,q)|take(b&~a,v)|take(outside,z)
            check(y.bit_count()==k and score(a,y)==expected and score(b,y)==score_b,"witness")
            return
    raise ValueError("unattainable")
