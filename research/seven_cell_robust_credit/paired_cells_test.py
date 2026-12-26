"""Exhaustive arithmetic qualification, plus point-degenerate parity with the pinned main kernel."""
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
from itertools import combinations_with_replacement,product
import json
from pathlib import Path
import sys

from paired_cells import close,coefficient,expectation,interval,paired_cells,require,simple
from paired_cells import upper_empirical,upper_sqrt,upper_pairs,upper_secant

SOURCE = "82003bf018ff7f642ade536f0bf6cc1991bf528842dfcb244b96f3a1aa85bae4"
GRID = [-1,0,1,2,3]


def source_kernel(file):
    require(sha256(file.read_bytes()).hexdigest()==SOURCE, "pinned arithmetic")
    spec = importlib.util.spec_from_file_location("pinned_paired_ndu_bounds",file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def normalized():
    intervals = list(combinations_with_replacement(range(5),2))
    mass = [row for row in product(range(5),repeat=3) if sum(row)==4]
    support = [(-3,7),(0,3),(1,1)]
    valid = invalid = checks = 0
    for limits in product(intervals,repeat=3):
        ok = [v for v in mass if all(l<=p<=h for (l,h),p in zip(limits,v,strict=True))]
        atoms = [(a,b,F(l,4),F(h,4)) for (a,b),(l,h) in zip(support,limits,strict=True)]
        if not ok:
            try:
                expectation(atoms,1)
            except ValueError:
                invalid += 1
                continue
            raise AssertionError("infeasible mass accepted")
        valid += 1
        for eta in (-1,F(1,7),3):
            (lo,p),(hi,q) = expectation(atoms,eta)
            scores = [sum(F(w,4)*coefficient(r,c,eta)
                      for w,(r,c) in zip(v,support,strict=True)) for v in ok]
            require((lo,hi)==(min(scores),max(scores)), "simplex extremum")
            require(all(tuple(4*x for x in row) in ok for row in (p,q)), "witness")
            checks += 1
    return dict(valid=valid,invalid=invalid,thresholds=checks)


def square():
    entries = list(combinations_with_replacement([-1,0,1],2))
    feasible = rejected = tighter = both = 0
    illustration = None
    for limits in product(entries,repeat=4):
        box = [limits[:2],limits[2:]]
        scores = []
        for x,y,z in product(range(-2,3),range(-1,2),range(-1,2)):
            if all(l<=v<=h for (l,h),v in zip(limits,(-y,-z,x-y,x-z),strict=True)):
                scores.append(max(0,x)-max(y,z))
        try:
            (lo,hi),_ = close(box)
        except ValueError:
            require(not scores,"feasible rejected")
            rejected += 1
            continue
        require(scores and (min(scores),max(scores))==(lo,hi),"extremes")
        l,h = simple(box)
        require(l<=lo<=hi<=h,"containment")
        tighter += int(lo>l or hi<h)
        both += int(lo>l and hi<h)
        if not illustration and (lo>l or hi<h):
            illustration = dict(box=box,naive=[l,h],exact=[lo,hi])
        feasible += 1
    return dict(feasible=feasible,rejected=rejected,tighter=tighter,both=both,example=illustration)


def corners():
    entries = list(combinations_with_replacement([-2,-1,0,2],2))
    compared = exact = strict = rescue = 0
    for intervals in product(entries,repeat=3):
        for k in (1,7):
            values = []
            candidate = upper_empirical(intervals,k)
            for vertex in product(*intervals):
                mean = F(sum(vertex),3)
                r = F(k,3)*sum((x-mean)**2 for x in vertex)
                values.append(mean+upper_sqrt(r))
                require(candidate>=mean and (candidate-mean)**2>=r, "box bound")
            exact += int(max(values)==candidate)
            compared += 1
            # A conservative alternate decouples the maximum of each squared pair.
            radius = F(k,9)*sum(max(abs(a-d),abs(b-c))**2
                       for i,(a,b) in enumerate(intervals) for c,d in intervals[:i])
            loose = F(sum(h for l,h in intervals),3)+upper_sqrt(radius)
            require(loose == upper_pairs(intervals,k) and candidate<=loose, "pair envelope")
            rescue += int(upper_secant(intervals,k)>loose)
            strict += int(candidate<loose)
    return dict(queries=compared,rounded_agreement=exact,smaller_than_pair_bound=strict,pair_rescues=rescue)


def legacy(mod):
    inputs = []
    for den in [2,3,4,5,6,7,8,9]:
        p = F(1,den)
        inputs.append(([(F(-3),2,p,p),(F(1),2,1-p,1-p)],
               dict(payoff={F(-3):p,F(1):1-p},calls=F(2))))
    exact = 0
    for n in [2,8,65,257]:
        left = [inputs[i%8] for i in range(n)]
        right = [inputs[(i+2)%8] for i in range(n)]
        a,b = ([r[0] for r in side] for side in (left,right))
        p,q = ([r[1] for r in side] for side in (left,right))
        cells,k = paired_cells(a,b,GRID,50)
        raw,meta = mod.interval_matrix(p,q,GRID,50)
        require(meta["log_upper_integer"]==k and cells==[
            [(j["lo"],j["hi"]) for j in row] for row in raw], "point parity")
        exact += 25
    return exact


def scenario(n):
    def atoms(j,method,wide):
        # Different levels of demand share the same paired world index.
        p = F(1+(j*7+method*3)%11,256)
        gap = F(1,2048) if wide else 0
        return [(-3,7,p-gap,p+gap),(1,1,1-p-gap,1-p+gap)]
    groups = [[[atoms(j,i,wide) for j in range(n)] for i in range(2)] for wide in (False,True)]
    inner = paired_cells(*groups[0],GRID,25)[0]
    outer = paired_cells(*groups[1],GRID,25)[0]
    for a,b in zip(inner,outer,strict=True):
        require(all(l<=x<=y<=h for (x,y),(l,h) in zip(a,b,strict=True)), "unknown mass")
    naive = simple(outer)
    structural = close(outer)[0]
    geometric = close(outer,GRID)[0]
    require(naive[0]<=structural[0]<=geometric[0]<=geometric[1]<=structural[1]<=naive[1],
            "nested outer sets")
    return dict(n=n,entry=naive,consistent=structural,geometry=geometric,
                grid_error=F(19,80),point=close(inner,GRID)[0])


def negative():
    legal = [[(0,2,1,1)]]*2
    for job in [
            lambda: expectation([(0,1,0.5,1)],1),
            lambda: expectation([(0,1,F(1,2),F(1,2))]*2,1),
            lambda: expectation([(0,0,1,1)],1),
            lambda: expectation([(2,1,1,1)],1),
            lambda: expectation([(1,1,True,1)],1),
            lambda: upper_empirical([(1,2)],4),
            lambda: upper_empirical([(1,2),(3,2)],4),
            lambda: close([[(0,0),(0,0)],[(0,0),(1,1)]]),
            lambda: close([[(90,91)]*2]*2,[-1,3]),
            lambda: interval(legal,legal,GRID,24),
            lambda: interval(legal,legal,[-1,2,2,3],25),
            lambda: interval(legal,legal,GRID,25,0),
            lambda: interval(legal,legal[:1],GRID,25)]:
        try:
            job()
        except ValueError:
            continue
        raise AssertionError("expected rejection")
    result = interval(legal,legal,GRID,25)
    require(result["lo"]<0<result["hi"], "no automatic identity")
    return 13


def report(file):
    return dict(reference=SOURCE,parity=legacy(source_kernel(file)),
                invalid_cases=negative(),mass=normalized(),rectangles=square(),
                empirical=corners(),box=scenario(1024))


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,separators=(",",":"),
                     default=lambda x: [x.numerator,x.denominator]))
