from functools import lru_cache
from fractions import Fraction as F
from ..direct_repeated.study import IDS,check
from ..direct_tick_fold.codec import size


@lru_cache(maxsize=2048)
def responses(base,mass,single,double):
    # For a fixed score, only the largest possible payload affects worst-case cost.
    choices = {}
    n = single+double
    for a in range(single+1):
        for b in range(double+1):
            k = a+2*b
            extra = size(n,a+b)
            q = mass+k
            for positives in range(0,k+1,1 if a else 2):
                level = (base+positives)/q
                choices[level] = max(choices.get(level,0),extra)
    return tuple(sorted(choices.items()))


class Game:
    def __init__(self,inputs,prev,j,objective,forced_anchor=None):
        self.mode = objective
        self.anchor = forced_anchor
        self.options = [responses(*item) for item in inputs]
        self.pending = tuple(i for i in IDS if sum(inputs[i][2:]))
        self.entry = tuple(1+int(j-k>=70) for k in prev)
        self.order = tuple(sorted(self.pending,key=lambda i:(
            -F(inputs[i][2]+2*inputs[i][3],inputs[i][1]+inputs[i][2]+2*inputs[i][3]),i)))
        self.initial = max(((self.options[i][0][0],-i) for i in IDS if i not in self.pending),
                           default=(F(-1),-3))
        self.cache = {}

    def forced(self,alive,best):
        if self.anchor is not None:
            return self.anchor
        candidate = best
        for i in alive:
            candidate = max(candidate,(self.options[i][0][0],-i))
        return -candidate[1] if all(-candidate[1]==i or candidate>=(self.options[i][-1][0],-i)
                                    for i in alive) else None

    def solve(self,alive,best,quota):
        key = (alive,best,quota)
        if key in self.cache:
            return self.cache[key]
        winner = self.forced(alive,best)
        if winner is not None and (self.mode!="parallel" or not alive or alive==self.pending):
            fee = 1 if winner in self.pending and winner not in alive else self.entry[winner]
            result = (fee,0,None,winner)
        elif not quota:
            result = None
        else:
            offers = []
            first = alive if self.mode in ("polls","bytes") else [next(i for i in self.order if i in alive)]
            for i in first:
                after = tuple(k for k in alive if k!=i)
                worst = count = 0
                for value,extra in self.options[i]:
                    v = self.solve(after,max(best,(value,-i)),quota-1)
                    if v is None:
                        break
                    worst = max(worst,self.entry[i]+1+extra+v[0])
                    count = max(count,1+v[1])
                else:
                    offers.append((worst,count,i,None))
            result = min(offers) if offers else None
        self.cache[key] = result
        return result

    def begin(self):
        count = len(self.pending)
        caps = (range(count+1) if self.mode in ("polls","bytes") else (count,))
        entries = [(obj,k) for k in caps if (obj:=self.solve(self.pending,self.initial,k)) is not None]
        check(entries,"no feasible strategy")
        # At each quota solve for minimal worst bytes. Then select the desired endpoint.
        key = (lambda v:(v[0][1],v[0][0],v[1])) if self.mode=="polls" else (lambda v:(v[0][:2],v[1]))
        return min(entries,key=key)
