"""One hour root, two conditional levels. Static forecast generation has no outcome input."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import comb
from pathlib import Path
import sys

from room_data import check,digest,encode
from site_data import HERE,grid,read
from bikes_native import load,pin
from niche_native import Engine,P,parts,rounded

HOURS = {grid(F(2*h-23,23)):h for h in range(24)}
DAYS = {grid(F(-1)):0,grid(F(1)):1}
ARMS = ("hour","day","full","hard","mean","mixture")


def route(x):
    row = x["values"][-1]
    h = HOURS[row[0]]
    w = DAYS[row[1]]
    t = int(row[2]>=0)
    return h,24+2*h+w,72+4*h+2*w+t


def children(k):
    check(0<=k<72,"branch key")
    first = 24+2*k
    return first,first+1


@lru_cache(maxsize=4096)
def marginal(n,s):
    # Probability of this particular ordered sequence, without a binomial multiplicity.
    f = n-s
    check(0<=s<=n,"counts")
    return F(comb(2*s,s)*comb(2*f,f),4**n*comb(n,s))


def leaf(word):
    n,s = parts(word)
    return F(2*s+1,2*n+2)


def evidence(counts,k):
    mass = marginal(*parts(counts[k]))
    if k>=72:
        return mass
    a,b = children(k)
    return (mass+evidence(counts,a)*evidence(counts,b))/2


def posterior(counts,k):
    a,b = children(k)
    split = evidence(counts,a)*evidence(counts,b)
    return split/(split+marginal(*parts(counts[k])))


def hard_cells(weights):
    def leaves(k):
        if k>=72 or weights[k]<=P//2:
            return [k]
        return [x for c in children(k) for x in leaves(c)]
    return [x for i in range(24) for x in leaves(i)]


def rational(x):
    return [x.numerator,x.denominator]


class State:
    def __init__(self,engine):
        self.engine = engine
        self.words = [0]*168
        self.prob = [P//2]*72
        self.pred_error = self.post_error = F()
        self.evidence = [F(1)]*24
        self.shadow = [[0,0] for _ in range(168)]
        self.endpoint_visits = 0
        self.trace = sha256()

    def snapshot(self):
        check(all(parts(w)==tuple(c) for w,c in zip(self.words,self.shadow,strict=True)),"counts")
        for k in range(72):
            a,b = children(k)
            check(self.words[a]+self.words[b]==self.words[k],"partition counts")
        check(self.evidence==[evidence(self.words,i) for i in range(24)],"marginal product")
        return dict(words=self.words[:],posterior=self.prob[:],active=hard_cells(self.prob),
                    native=self.engine.audit(),max_p_error=float(self.pred_error),
                    max_posterior_error=float(self.post_error),endpoint_visits=self.endpoint_visits,
                    trace=self.trace.hexdigest())

    def forecast(self,path):
        h,j,k = path
        check(0<=h<24 and j in children(h) and k in children(j),"routing")
        a,b,c = [self.engine.probability(self.words[x]) for x in path]
        sub = self.engine.combine(self.prob[j],b,c,0)
        whole = self.engine.combine(self.prob[h],a,sub,0)
        hard = a if self.prob[h]<=P//2 else (b if self.prob[j]<=P//2 else c)
        votes = [a,b,c,hard,rounded(a+b+c,3),whole]
        exact = leaf(self.words[k])
        for v in (j,h):
            r = posterior(self.words,v)
            exact = (1-r)*leaf(self.words[v])+r*exact
        self.pred_error = max(self.pred_error,abs(F(whole,P)-exact))
        self.trace.update(encode([path,votes,rational(exact)]))
        return votes,exact,[(h,a,sub),(j,b,c)]

    def settle(self,path,answer,y):
        h,j,k = path
        _,exact,offers = answer
        check(y in (0,1) and [o[0] for o in offers]==[h,j],"synchronous feedback")
        updates = [(v,self.engine.combine(self.prob[v],a,b,1+y)) for v,a,b in offers]
        counts = [self.engine.increment(self.words[v],v,y) for v in path]
        for v,new in zip(path,counts,strict=True):
            self.words[v] = new
            self.shadow[v][0] += 1
            self.shadow[v][1] += y
            check(parts(new)==tuple(self.shadow[v]),"shadow count")
        for v,new in updates:
            self.prob[v] = new
            self.post_error = max(self.post_error,abs(F(new,P)-posterior(self.words,v)))
            self.endpoint_visits += int(new in (1,P-1))
        self.evidence[h] *= exact if y else 1-exact
        check(self.evidence[h]==evidence(self.words,h),"sequential vs marginal")
        self.trace.update(encode([y,updates,counts]))


def warm(folder,niche,leaf_lib):
    state = State(Engine(niche,leaf_lib))
    for g in (1,2):
        rows,y = load(folder,f"train{g}"),load(folder,f"train{g}_labels")
        check(len(rows)==256,"warmup")
        for r,t in zip(rows,y,strict=True):
            path = route(r)
            pred = state.forecast(path)
            state.settle(path,pred,t)
    return state


def freeze(folder,niche,leaf_lib):
    state = warm(folder,niche,leaf_lib)
    before = state.snapshot()
    rows = load(folder,"future")
    paths = list(map(route,rows))
    check(len(paths)==350,"future size")
    streams = []
    for path in paths:
        votes,exact,_ = state.forecast(path)
        streams.append([votes,rational(exact)])
    after = state.snapshot()
    check(before["words"]==after["words"] and before["posterior"]==after["posterior"],"read only")
    files = ["niche_native.py","niche_stream.py","niche_assess.py","niche_build.json","leaf_build.json",
             "NICHE_PROTOCOL.md","bikes_views.json","site_data.py","bikes_native.py","room_data.py"]
    return dict(arms=list(ARMS),inputs=pin(rows),paths=paths,training=before,static=after,streams=streams,
                source={k:digest((HERE/k).read_bytes()) for k in files})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(freeze(*sys.argv[1:])))
