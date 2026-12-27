"""Prediction from sparse KT subtrees. No prospective paths enter stored state."""
from collections import defaultdict
import ctypes as ct
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path

from trace_native import Q, ERROR
from writers import ensure

DEPTH = 8
NAMES = tuple(f"kt{i}" for i in range(DEPTH+1)) + ("shrink", "mixture")
CAP = (1<<32)-1
LOG2 = math.log(2)


def route(x):
    # 0..7 flags, then 8 groups of five thresholds, 8 last-verb, 8 ever-verb.
    def bucket(index):
        start = 8+5*index
        return sum(x[start:start+5])
    verb = sum(j*bit for j,bit in enumerate(x[48:56]))
    return x[0], verb, x[4], bucket(5), bucket(3), bucket(1), bucket(2), x[3]


def rounded(a, b):
    return (a+b//2)//b


def reference(n, s, p, w, k):
    if not (0<=s<=n<=CAP and 0<=p<=Q and 0<=w<=Q and k in (0,1)):
        return ERROR
    kt = rounded((2*s+1)*Q, 2*(n+1))
    v = rounded(s*Q+4*p,n+4) if k else rounded(w*kt+(Q-w)*p,Q)
    return (kt<<23)|v


class Branch:
    def __init__(self, lib):
        meta = json.loads(Path(__file__).with_name("branch_build.json").read_bytes())
        pin = meta["modules"]["branch_vote"]["shared_sha256"]
        ensure(sha256(lib.read_bytes()).hexdigest()==pin, "branch library")
        self.fn = ct.CDLL(str(lib.resolve())).branch_vote
        self.fn.argtypes = [ct.c_uint64]*5
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def vote(self, *args):
        value = self.fn(*args)
        self.calls += 1
        ensure(value!=ERROR and value==reference(*args), "KT / mixture integer disagreement")
        return value>>23, value%(2*Q)


@lru_cache(maxsize=32768)
def logkt(n, s):
    if n == 0:
        return 0.
    return math.lgamma(.5+s)+math.lgamma(.5+n-s)-math.lgamma(n+1)-2*math.lgamma(.5)


def probabilities(stop, split):
    # Work relative to the larger log likelihood. Never exponentiate a positive gap.
    hi = max(stop, split)
    a, b = math.exp(stop-hi), math.exp(split-hi)
    return a/(a+b), hi+math.log(a+b)-LOG2


class Tree:
    def __init__(self, depth=DEPTH):
        self.depth = depth
        self.data = {():(0,0)}
        self.edges = defaultdict(set)
        self.weights = {}

    def add(self, path, n, s):
        ensure(len(path)==self.depth and 0<=s<=n and n>0, "feedback")
        for d in range(self.depth+1):
            key = path[:d]
            a, b = self.data.get(key,(0,0))
            ensure(a+n<=CAP, "count range")
            self.data[key] = a+n, b+s
            if d:
                self.edges[key[:-1]].add(key)
        self.weights.clear()

    def evidence(self):
        values = {}
        best = {}
        for path in sorted(self.data, key=lambda p:(-len(p),p)):
            n, s = self.data[path]
            kt = logkt(n,s)
            if len(path)==self.depth:
                values[path] = best[path] = kt
                continue
            children = sorted(self.edges.get(path, ()))
            ensure((n,s)==tuple(sum(self.data[k][j] for k in children) for j in (0,1)),
                   "counts do not conserve")
            split = math.fsum(values[k] for k in children)
            self.weights[path], values[path] = probabilities(kt,split)
            best[path] = (max(kt,math.fsum(best[k] for k in children))-LOG2 if n else 0.)
            ensure(values[path]+1e-8>=best[path], "mixture versus best coded pruning")
        return values[()], best[()]

    def predict(self, path, kernel):
        ensure(len(path)==self.depth and () in self.weights, "evidence must precede forecast")
        v, exact, chain = 0, 0., []
        for d in range(self.depth,-1,-1):
            key = path[:d]
            n, s = self.data.get(key,(0,0))
            w = 1. if d==self.depth else self.weights.get(key,.5)
            kt, v = kernel.vote(n,s,v,math.floor(w*Q+.5),0)
            prob = (s+.5)/(n+1)
            exact = w*prob+(1-w)*exact
            chain.append((n,s,kt,prob))
        _,_,smooth,real = chain[-1]
        for n,s,kt,_ in reversed(chain[:-1]):
            test, smooth = kernel.vote(n,s,smooth,0,1)
            ensure(kt==test, "route consistency")
            real = (s+4*real)/(n+4)
        em, es = abs(v/Q-exact), abs(smooth/Q-real)
        ensure(em*Q<=.5+1.5*self.depth+1e-7 and es*Q<=.5*(1+self.depth)+1e-7, "rounding")
        return [r[2] for r in reversed(chain)]+[smooth,v], (em,es), exact
