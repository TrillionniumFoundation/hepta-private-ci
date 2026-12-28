"""Exact robust proposals for a known finite cohort with pending bounded outcomes."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

from check_step import L, TOP, load
from writers import ensure

HERE = Path(__file__).resolve().parent


def change(before,after,total,size):
    return (after-before)*(2*total-size*(after+before))


class Cohort:
    def __init__(self,lib):
        manifest = json.loads((HERE/"hia_build.json").read_bytes())
        ensure(sha256(lib.read_bytes()).hexdigest()==manifest["modules"]["credit"]["shared_sha256"],
               "pinned update")
        self.fn = load(lib)
        self.calls = 0

    def propose(self,p,N,S,m,radius):
        # Center the missing targets at 0. The parameter is the output in [-L,L].
        ensure(-L<=p<=L and 1<=N<=4096 and 0<=m<=N and abs(S)<=(N-m)*L and
               0<=radius<=L,"fixed distinct-use domain")
        x = int(self.fn(p+L,N,N*L+S,m*radius,0,TOP))-L
        self.calls += 1
        ensure(-L<=x<=L,"native reject")
        return x


def enumerate_states(kernel):
    count = intervals = ties = illegal = 0
    for N in range(1,11):
        for m in range(N+1):
            for S in range(-2*(N-m),2*(N-m)+1):
                lo,hi = S-2*m,S+2*m
                for p in range(-2,3):
                    def merit(c):
                        return min(change(p,c,t,N) for t in range(lo,hi+1))
                    best = max(range(-2,3),key=lambda c:(merit(c),-abs(c-p)))
                    x = kernel.propose(p,N,S,m,2)
                    ensure(best==x and (p==x or merit(x)>0),"enumerated maximizer")
                    ties += int(sum(merit(c)==merit(x) for c in range(-2,3))>1)
                    for t in range(lo,hi+1):
                        ensure(2*abs(N*x-t)<=2*(hi-lo)+N,"oracle distance")
                        intervals += 1
                    count += 1
    for args in ((0,0,0,0,0),(L+1,1,0,0,0),(0,4097,0,0,0),(0,1,1,1,1),
                 (0,1,0,2,1),(0,1,0,0,L+1),(0,1,0,-1,1)):
        try:
            kernel.propose(*args)
        except ValueError:
            illegal += 1
    ensure(illegal==7,"invalid controls")
    return dict(states=count,totals=intervals,ties=ties,invalid=illegal)


def enumerate_paths(kernel):
    prefixes = changes = unsafe_naive = sequences = 0
    N = 7
    for data in product((-2,-1,0,1,2),repeat=N):
        sequences += 1
        S = p = 0
        total = sum(data)
        bad = False
        for n,y in enumerate(data,1):
            S += y
            x = kernel.propose(p,N,S,N-n,2)
            from_start = kernel.propose(0,N,S,N-n,2)
            ensure(x==from_start and change(p,x,total,N)>=0,"nested interval")
            if p!=x:
                ensure(change(p,x,total,N)>0,"strict improvement")
                changes += 1
            naive = kernel.propose(0,n,S,0,2)
            bad |= change(0,naive,total,N)<0
            prefixes += 1
            p = x
        unsafe_naive += int(bad)
    return dict(paths=sequences,prefixes=prefixes,strict_steps=changes,
                unsafe_observed_only_paths=unsafe_naive,unsafe_robust_paths=0)


def fixture(kernel):
    # Censor outcomes counterfactually, using the already published homogeneous cohort.
    doc = json.loads((HERE/"quarter_live.json").read_bytes())["rust"]
    N,total = doc["uses"],doc["sum"]
    ensure(N==64 and doc["old_q24"]==0 and N*doc["sum_squares"]==total**2 and total%N==0,
           "cohort not constant")
    y = total//N
    out = {}
    for bound in (L,L//2,L//4,L//8,y):
        ensure(y<=bound,"nested bound")
        p = 0
        rows = []
        for i in range(N+1):
            s,m = i*y,N-i
            x = kernel.propose(p,N,s,m,bound)
            ensure(x==kernel.propose(0,N,s,m,bound),"nested path")
            lo,hi = s-m*bound,s+m*bound
            least = min(change(p,x,t,N) for t in (lo,hi))
            ensure(least>=0 and (p==x or least>0),"pending loss")
            if x!=p:
                rows.append([i,x,least,change(0,x,total,N)])
            p = x
        ensure(p==y,"terminal")
        out[str(bound)] = dict(first=rows[0][0],moves=rows)
    return dict(journal=doc["journal_sha256"],n=N,constant_target_q24=y,
                after_all_missing_q24=kernel.propose(0,N,0,N,L),
                sensitivity=out,counterfactual=True)


if __name__=="__main__":
    c = Cohort(Path(sys.argv[1]))
    cases = dict(enumeration=enumerate_states(c),ordered=enumerate_paths(c),fixture=fixture(c),
                 native_calls=c.calls)
    print(json.dumps(cases,indent=2,sort_keys=True))
