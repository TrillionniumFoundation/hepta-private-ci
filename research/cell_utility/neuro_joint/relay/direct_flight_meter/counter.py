from dataclasses import dataclass
from functools import lru_cache
from ..direct_flight.simulator import check

START = 336
STRATEGIES = ("first","static","reverse","cycle","offset")


@lru_cache(None)
def plans(tokens):
    """Counts until exhaustion. Empty time steps do not advance this recursion."""
    a = min(8,tokens//7)
    if not a:
        return ((0,0,tokens,()),)
    return tuple((n+s,t+1,left,(s,)+path)
                 for s in range(1,a+1) for n,t,left,path in plans(tokens-6*s-a))


def ordinal(t):
    check(t in range(1,145) and t % 12,"expiry")
    return t-t//12


@dataclass
class Meter:
    c: int
    balance: int = START
    completed: int = 0
    held: int | None = None
    failed: bool = False

    def begin(self,t,offset):
        check(not self.failed and self.held is None and ordinal(t) == self.completed+1,"stale or duplicate")
        a = min(8,self.balance//(7*self.c))
        self.held = a
        return {(t-1+offset+i)%8 for i in range(a)}

    def finish(self,t,changed,complete=True):
        if not complete:
            self.failed = True
        check(not self.failed and self.held is not None and ordinal(t) == self.completed+1,"interrupted")
        a = self.held
        check(0 <= changed <= a, "too many improvements")
        self.completed += 1
        debit = (6*changed+a)*self.c if changed else 0
        check(debit <= 7*a*self.c <= self.balance,"prior reservation")
        self.balance -= debit
        self.held = None
        return debit


def static_limit(strategy,c,i):
    check(strategy in STRATEGIES[:3] and c in (4,6),"fixed capacity")
    return 1+int(c == 4 and ((strategy == "static" and i < 4) or (strategy == "reverse" and i >= 4)))
