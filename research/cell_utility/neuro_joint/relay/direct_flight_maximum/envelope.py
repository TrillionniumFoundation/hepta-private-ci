"""Only the agreed prefix, width and old and new public tables enter the reserve."""
from functools import lru_cache
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF,SLOTS
from ..direct_flight_meter.counter import ordinal,START

MODES = ("previous","post","pre","both")


def absent(c):
    return 65536 if c == 4 else INF


def length(c,n):
    check(c in (4,6) and 0 <= n <= 8,"dimensions")
    return c*n if n < 2 else 1+2*int(n >= 4)+(n*(8*c-7)+7)//8


@lru_cache(None)
def maximum(c,a,root,s,room):
    check(0 <= s <= a <= 8 and root in (0,1) and root <= a and a-root <= 7,"feasible prefix")
    if not s:
        return 0
    uploads = (a-root)*c
    winners = s-root
    marginal = length(c,s)-length(c,s-1)
    extra = 0 if room else (a-s)*min(c,marginal)
    return uploads+7*length(c,s)-winners*marginal-extra


def reserve(c,mask,old):
    available = SLOTS-sum(x == 0 for x in old.values())
    large = len(old) < SLOTS or any(x >= 2 for x in old.values())
    return max(maximum(c,len(mask),int(0 in mask),s,large)
               for s in range(1+min(available,len(mask))))


def after(c,mask,old,new):
    check(all(k in new and new[k] <= v for k,v in old.items()),"expired within boundary")
    changed = [old.get(k,absent(c))-v for k,v in new.items() if k not in old or old[k] != v]
    check(min(changed,default=1) >= 1,"strict improvement")
    return maximum(c,len(mask),int(0 in mask),len(changed),max(changed,default=0) >= 2)


class Counter:
    def __init__(self,c,mode):
        check(c in (4,6) and mode in MODES,"case")
        self.c,self.mode = c,mode
        self.balance,self.completed = START,0
        self.active,self.failed = None,False
        self.clips = self.bonus = self.released = 0

    def begin(self,t,offset,old):
        check(not self.failed and self.active is None and ordinal(t) == self.completed+1,"prior balance")
        base = min(8,self.balance//(7*self.c))
        if self.mode in ("pre","both"):
            for n in range(8,-1,-1):
                mask = {(t-1+offset+i)%8 for i in range(n)}
                held = reserve(self.c,mask,old)
                if held <= self.balance:
                    break
        else:
            mask = {(t-1+offset+i)%8 for i in range(base)}
            held = 7*self.c*base
        check(base <= len(mask) and held <= self.balance, "no current funds reused")
        self.bonus += len(mask)-base
        self.active = mask,old.copy(),held
        return mask,held

    def finish(self,t,new,complete=True):
        if not complete:
            self.failed = True
        check(not self.failed and self.active is not None and ordinal(t) == self.completed+1,"stale balance")
        mask,old,held = self.active
        exact = after(self.c,mask,old,new)
        s = sum(old.get(k) != v for k,v in new.items())
        proposal = self.c*(6*s+len(mask)) if s else 0
        check(exact <= proposal and exact <= held, "postcondition")
        self.clips += int(proposal > held and self.mode == "pre")
        self.released += min(proposal,held)-exact
        cost = exact if self.mode in ("post","both") else min(proposal,held)
        self.balance -= cost
        self.completed += 1
        self.active = None
        return cost
