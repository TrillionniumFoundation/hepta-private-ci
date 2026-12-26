"""Scalar replay. No calls into the serving tree, reserve, or HIA entry points."""
from functools import lru_cache
from sense_prepare import check

WIDTHS = (4,4,3)
CHARGE = 1088


@lru_cache(maxsize=32)
def breaks(s):
    # Determine all actual integer changes of the loss by binary search.
    loc = set()
    for goal in range(2,65):
        l,r = 0,4*s
        while l<r:
            mid = (l+r)//2
            q = (32*mid+s)//(2*s)
            if q>=goal:
                r = mid
            else:
                l = mid+1
        loc.add(l)
    return sorted(loc)


@lru_cache(maxsize=32768)
def radius(d,s):
    def cost(r):
        q = min(64,(32*abs(r)+s)//(2*s))
        return q*q//4
    return max([cost(d)]+[cost(t)-cost(t-d) for t in breaks(s) if t>d])


def key(d,s,v,g):
    step = (32*d+s)//(2*s)
    motion = sum(step>=t for t in (1,16,48))
    votes = sum(sum(v[2:8])>=t for t in (1,3,5))
    return motion,votes,int(g>=-256)+int(g>=1)


@lru_cache(maxsize=69)
def children(path):
    return tuple(path+(j,) for j in range(WIDTHS[len(path)])) if len(path)<3 else ()


class Brute:
    # Each node has a complete, settled pair of totals, and a cached optimum.
    # Rebuild affected subtrees without modifying the cache for hypothetical inputs.
    def __init__(self,mode):
        self.retain = mode!="move_first"
        self.fee = 1088 if mode=="keep_paid" else 0
        self.sums = {}
        self.best = {}

    def fixed(self,g,p):
        return max(g-self.fee,-self.fee,p) if self.retain else max(0,g)

    def credit(self,path,b,g):
        for d in (3,2,1,0):
            k = path[:d]
            total,parent = self.sums.get(k,(0,0))
            total += g
            parent += g*b
            self.sums[k] = total,parent
            best = self.fixed(total,parent)
            if d<3:
                best = max(best,sum(self.best.get(c,0) for c in children(k))-CHARGE)
            self.best[k] = best
        return self.best[()]

    def difference(self,path,b,previous,h):
        # If the previous observation is in a sibling, rebuild that sibling too.
        last,old = previous or (None,0)
        def hypothetical(k):
            d = len(k)
            selected = path[:d]==k
            touched = last is not None and last[:d]==k and h!=0
            if not selected and not touched:
                z = self.best.get(k,0)
                return z,z
            g,p = self.sums.get(k,(0,0))
            if touched:
                g += h
                p += h*old
            if selected:
                values = [-self.fee,g-self.fee]
                if self.retain:
                    values[b] = max(values[b],p)
                left,right = values
            else:
                left = right = self.fixed(g,p)
            if d<3:
                l = r = -CHARGE
                for c in children(k):
                    x,y = hypothetical(c)
                    l += x
                    r += y
                left,right = max(left,l),max(right,r)
            return left,right
        left,right = hypothetical(())
        return right-left

    def predict(self,path,b,previous,span):
        def gap(z):
            return self.difference(path,b,previous,z)
        cached = {0:gap(0)}
        def risk(w):
            for d in (-64-w,-64+w):
                if d not in cached:
                    cached[d] = gap(d) if previous else cached[0]
            lo,hi = sorted((cached[-64-w],cached[-64+w]))
            # Explicitly compare all four corners for each possible order.
            def loss(a):
                return max(max(0,g+t)-max(0,t)-a*g for t in (lo,hi) for g in (-1088,960))
            x,y = loss(0),loss(1)
            return int(y<x),2*(1088+x-y),min(x,y),lo,hi
        a,mix,bound,l,r = risk(span)
        steady = 1 if l>0 else (0 if r<0 else b)
        return [int(cached[0]>0),a,risk(1024)[0],steady],mix,bound


class Account:
    # Credits deliberately computed from the full outcomes, then the last one
    # removed until it matures. No change from the other accounts is shared.
    def __init__(self):
        self.cash = 4096
        self.pending = 0
        self.worst = self.changed = self.blocks = self.net = self.count = 0
        self.unlimited = 0

    def settle(self,want,parent,g):
        budget = self.cash-self.pending
        req = max(1088*(want-parent),960*(parent-want))
        check(budget>=0,"reserves")
        a = want if budget>=req else parent
        self.cash += (a-parent)*g
        self.pending = (a-parent)*g+(req if want==a else 0)
        self.changed += a!=parent
        self.blocks += a!=want
        self.net += a*g
        self.unlimited += want*g
        self.count += a
        self.worst = min(self.worst,self.cash-4096)
        check(self.worst>=-4096 and self.pending>=0,"every prefix")
        return a
