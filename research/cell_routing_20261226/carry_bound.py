"""Ex post exact quota check and sharp witnesses for two-stage budget slack."""
from collections import Counter
from fractions import Fraction as F
from math import ceil, floor
from pathlib import Path
import sys

from carry_host import digest, require
from carry_plans import LEVELS, alternative, down, encode, fingerprint, plans, policies, repair


def quotas(p, n):
    return [q*n for q in p]+[(1-sum(p))*n]


def hamilton(targets):
    margin = sum(targets)
    require(margin == int(margin) and min(targets) >= 0, "nonnegative exact quotas")
    v = [floor(x) for x in targets]
    for i in sorted(range(len(v)), key=lambda i: v[i]-targets[i])[:int(margin)-sum(v)]:
        v[i] += 1
    return v


def within(v, targets):
    return len(v) == len(targets) and sum(v) == sum(targets) and all(
        type(x) is int and floor(t) <= x <= ceil(t) for x,t in zip(v,targets,strict=True))


def compare(p, n, branch):
    a = p[0]
    r = 1-sum(a)
    early = quotas(a,n)
    exact = hamilton(early)
    k = n-sum(branch[0])
    checked = within([*branch[0],k],early)
    remaining = n-sum(floor(x*n) for x in a)
    valid = [checked]
    computed = [exact[:-1]]
    shifts = [remaining-k]
    require(r or not k, "zero reserve")
    for l,alloc in zip(p[1:],branch[1:],strict=True):
        shares = [x/r if r else F(0) for x in l]
        late_target = quotas(shares,k)
        unused = k-sum(alloc)
        valid.append(within([*alloc,unused],late_target))
        computed.append(hamilton(quotas(shares,exact[-1]))[:-1])
        left = remaining-sum(floor(x*n) for x in l)
        shifts.append(left-unused)
    if all(valid):
        require(0 <= shifts[0] <= 4 and all(0 <= s <= 8 for s in shifts[1:]), "quota bound")
    return valid, computed, shifts


def check(previous, archive):
    rows,_ = plans(previous,archive)
    early, late = Counter(), Counter()
    bad, mismatches, cases = [], [], 0
    for i,raw in enumerate(policies(previous)):
        p,_ = repair(raw)
        for j,n in enumerate(LEVELS):
            v = rows[i*8+j]
            require(down(p,n) == v["floor"], "floor")
            base = v["baseline"]
            ok,exact,shifts = compare(p,n,base)
            if not all(ok):
                bad.append([i,n,ok])
            if exact != base:
                mismatches.append([i,n,[t for t in range(5) if exact[t] != base[t]]])
            exact_ok,exact2,s = compare(p,n,exact)
            require(all(exact_ok) and exact2 == exact, "exact baseline")
            early[shifts[0]] += 1
            late.update(shifts[1:])
            cases += 1
    witness = [[F(31,256)]*4 for _ in range(5)]
    old = alternative([list(map(float,r)) for r in witness],8)
    ok,exact,d = compare(witness,8,old)
    require(all(ok) and old == exact == [[1]*4]*5 and down(witness,8) == [[0]*4]*5 and
            d == [4,8,8,8,8], "attainment")
    require(cases == sum(early.values()) == 736 and sum(late.values()) == cases*4, "coverage")
    return {"row_digest":fingerprint(rows), "script":digest(Path(__file__)), "n":cases,
            "quota_failures":bad, "distinct_from_exact":mismatches,
            "early_gap":dict(early), "late_gap":dict(late),
            "witness":{"entry":"31/256","n":8,"slack":d}, "predeclared":False}


if __name__ == "__main__":
    print(encode(check(*map(Path,sys.argv[1:]))))
