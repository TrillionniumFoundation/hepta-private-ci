"""Observable histories and exact costs for a synthetic, read-only clarification game."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import permutations,product
from typing import NamedTuple

KINDS = ("id","pair","unique","dated","route","hidden","correction","either")
D = 20
N = 384
READ = -1
NONE = (-1,-1)


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def subset(items,order):
    return sum((1<<j) for j,x in enumerate(order) if x in items)


@dataclass(frozen=True)
class World:
    kind:str
    public:tuple
    direction:int
    items:tuple
    wanted:int


@lru_cache(None)
def law():
    rows = []
    for tag,perm,bit in product(KINDS,permutations("ABCD"),(0,1)):
        explicit = "A" if tag=="id" else "AB" if tag in ("pair","correction","either") else ""
        order = sorted(perm,key=lambda x:x not in explicit)
        multiple = tag in ("pair","route")
        route = "" if explicit else "C" if tag=="unique" else "AB"
        metadata = tuple((int(a in route),int(tag=="dated" and a=="A")) for a in order)
        desired = ("AB" if multiple else "AB"[bit] if tag in ("correction","either","hidden")
                   else "C" if tag=="unique" else "A")
        word = order.index(desired) if tag=="correction" else -1
        rows.append(World(tag,(multiple,subset(explicit,order)),word,metadata,subset(desired,order)))
    check(len(rows)==N,"law")
    return tuple(rows)


def key(w,scope,d,q=NONE):
    return (w.public,w.direction if scope else -1,w.items[:d],q)


class V(NamedTuple):
    hit:int
    read:int
    ask:int

    def intercept(self):
        return F(50*self.hit-self.read,50)

    def net(self,price):
        return self.intercept()-price*self.ask

    def score(self,price):
        return (self.net(price),-self.ask,self.hit,-self.read)


def total(vals,reads=0,questions=0):
    a,b,c = 0,reads,questions
    for h,r,q in vals:
        a += h
        b += r
        c += q
    return V(a,b,c)


def paths(w,depth,correct):
    yield NONE,D
    for i in range(depth):
        truth = (w.wanted>>i)&1
        yield (i,truth),correct
        if correct<D:
            yield (i,1-truth),D-correct


class Game:
    """Build only reachable posterior classes. No kind or hidden label in a policy key."""
    def __init__(self,scope,budget,correct):
        check(type(scope)==bool and budget in (1,2,3) and correct in (10,15,18,20),"config")
        self.scope,self.budget,self.correct = scope,budget,correct
        hist = defaultdict(Counter)
        child = defaultdict(set)
        self.roots = set()
        for w in law():
            self.roots.add(key(w,scope,0))
            for i in range(budget+1):
                for q,m in paths(w,i,correct):
                    s = key(w,scope,i,q)
                    hist[s][w.wanted] += m
                    if i<budget:
                        child[s].add(key(w,scope,i+1,q))
        nodes = []
        for s,counts in sorted(hist.items(),key=lambda row:(len(row[0][2]),row[0][-1]!=NONE),
                                reverse=True):
            who,word,obs,last = s
            size = len(obs)
            mass = sum(counts.values())
            action = min(range(1<<size),key=lambda i:(-counts[i],bin(i).count("1"),i))
            branches = []
            if size<budget:
                branches.append((READ,tuple(child[s])))
            if last==NONE:
                for j in range(size):
                    futures = [(who,word,obs,(j,y)) for y in range(2)]
                    branches.append((-2-j,tuple(t for t in futures if t in hist)))
            for _,keys in branches:
                check(sum(sum(hist[t].values()) for t in keys)==mass,"split")
            nodes.append((s,action,counts[action],mass,branches))
        self.nodes = nodes
        self.cache = {}

    def solve(self,price,allow=True):
        check(type(price)==F and 0<=price<=1,"price")
        tag = (price,allow)
        if tag in self.cache:
            return self.cache[tag]
        vals,policy = {},{}
        for s,a,h,w,opts in self.nodes:
            best = V(h,0,0)
            for op,children in opts:
                if op!=READ and not allow:
                    continue
                trial = total((vals[u] for u in children),w if op==READ else 0,
                              w if op!=READ else 0)
                if trial.score(price)>best.score(price):
                    best,a = trial,op
            policy[s],vals[s] = a,best
        v = total((vals[s] for s in self.roots),D*N)
        checked = self.forward(policy)
        check(v==total(checked.values()),"independent policy replay")
        self.cache[tag] = v,policy,checked
        return v,policy,checked

    def forward(self,policy):
        by = defaultdict(list)
        for w in law():
            for error,weight in ((0,self.correct),(1,D-self.correct)):
                if not weight:
                    continue
                d,asked = 0,NONE
                while True:
                    op = policy[key(w,self.scope,d,asked)]
                    if op>=0:
                        check(op<1<<d,"unread item")
                        by[w.kind].append(V(weight*int(op==w.wanted),weight*(1+d),weight*(asked!=NONE)))
                        break
                    if op==READ:
                        check(d<self.budget,"read budget")
                        d += 1
                    else:
                        idx = -2-op
                        check(asked==NONE and 0<=idx<d,"question")
                        asked = idx,((w.wanted>>idx)&1)^error
        return {t:total(v) for t,v in by.items()}

    def frontier(self):
        left = self.solve(F(0))[0]
        right = self.solve(F(1))[0]
        check(right==self.solve(F(0),False)[0] and right.ask==0,"costly question")
        def rec(a,b):
            if a==b:
                return [a]
            check(a.ask>b.ask,"slopes")
            p = (a.intercept()-b.intercept())/(a.ask-b.ask)
            check(0<p<=1 and a.net(p)==b.net(p),"intersection")
            mid = self.solve(p)[0]
            check(mid.net(p)>=a.net(p),"optimum")
            if mid.net(p)==a.net(p):
                return [a,b]
            return rec(a,mid)[:-1]+rec(mid,b)
        return rec(left,right)


def breaks(lines):
    return [F()]+[(a.intercept()-b.intercept())/(a.ask-b.ask) for a,b in zip(lines,lines[1:])]+[F(1)]


def summary(value,p=F(0)):
    return dict(hit=str(F(value.hit,D)),read=str(F(value.read,D)),ask=str(F(value.ask,D)),
                net=str(value.net(p)/(D*N)))


def run():
    out = {}
    for scope,budget,correct in product((False,True),range(1,4),(10,15,18,20)):
        g = Game(scope,budget,correct)
        rows = g.frontier()
        cuts = breaks(rows)
        check(sorted(set(cuts))==cuts,"cut points")
        for a,b,v in zip(cuts,cuts[1:],rows):
            check(g.solve((a+b)/2)[0]==v,"segment")
        val,_,types = g.solve(F(1,10))
        by = {name:[str(F(x,D)) for x in part] for name,part in types.items()}
        out[f"{int(scope)}/{budget}/{correct}"] = dict(nodes=len(g.nodes),without=summary(rows[-1]),
              menu=[dict(start=str(x),**summary(v,x)) for x,v in zip(cuts,rows)],
              fee10=summary(val,F(1,10)),by=by,checked=len(g.cache))
    return out


if __name__=="__main__":
    import json
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
