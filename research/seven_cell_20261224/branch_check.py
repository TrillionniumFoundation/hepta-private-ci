"""Small-tree exact prior, posterior and all-label-vector enumeration."""
from fractions import Fraction as F
from itertools import product
import json
import math
from pathlib import Path
import random
import sys

from branch_model import Branch, CAP, ERROR, Q, Tree, ensure, reference


def kt(n, s):
    p = F(1)
    for i in range(s):
        p *= F(2*i+1, 2*(i+1))
    for j in range(n-s):
        p *= F(2*j+1, 2*(s+j+1))
    return p


def enumerate_prunings(counts, path=()):
    leaves = [k for k in counts if k[:len(path)]==path]
    n, s = (sum(counts[k][i] for k in leaves) for i in (0,1))
    if not n:
        return [F(1)]
    if len(path)==2:
        return [kt(n,s)]
    a, b = [enumerate_prunings(counts,path+(i,)) for i in (0,1)]
    return [kt(n,s)/2]+[v*w/2 for v,w in product(a,b)]


def enumerate_cases(lib):
    paths = list(product(range(2),repeat=2))
    tests = predictions = 0
    max_err = 0.
    for code in product(range(6),repeat=4):
        table = [(0,0),(1,0),(1,1),(2,0),(2,1),(2,2)]
        data = {path:table[i] for path,i in zip(paths,code)}
        a = Tree(depth=2)
        for k,(n,s) in data.items():
            if n:
                a.add(k,n,s)
        loge,best = a.evidence()
        terms = enumerate_prunings(data)
        z = sum(terms)
        ensure(abs(math.exp(loge)-float(z))<1e-12 and
               abs(math.exp(best)-float(max(terms)))<1e-12,"enumerated mixture")
        for path,(n,s) in data.items():
            one = sum(enumerate_prunings(data | {path:(n+1,s+1)}))
            zero = sum(enumerate_prunings(data | {path:(n+1,s)}))
            ensure(one+zero==z,"predictive normalization")
            obs, _, val = a.predict(path,lib)
            ensure(abs(float(one/z)-val)<1e-12,"posterior probability")
            err = abs(one*Q/z-obs[-1])
            ensure(err<=F(7,2),"exact Q22 bound")
            max_err = max(max_err,float(err))
            predictions += 1
        tests += 1
    return dict(count_tables=tests,posterior_predictions=predictions,max_error_grid=max_err)


def check(lib):
    k = Branch(lib)
    edges = [0,1,2,Q//2,Q-1,Q,Q+1,CAP,CAP+1,2**64-1]
    n_valid = n_invalid = 0
    for args in product(edges,edges,edges,edges,(0,1,2,2**64-1)):
        got = k.fn(*args)
        ensure(got==reference(*args),"boundary")
        n_valid += int(got!=ERROR)
        n_invalid += int(got==ERROR)
    rng = random.Random(61224107)
    for i in range(50000):
        n = rng.randrange(CAP+1)
        k.vote(n,rng.randrange(n+1),rng.randrange(Q+1),rng.randrange(Q+1),i%2)
    return dict(valid=n_valid,invalid=n_invalid,random=50000,exact=enumerate_cases(k),
                valid_native_calls=k.calls+n_valid)


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
