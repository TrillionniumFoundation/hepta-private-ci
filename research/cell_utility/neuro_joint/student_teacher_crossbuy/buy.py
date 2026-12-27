"""Value of optional stopping on a posterior over the six old assignments."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
import json
from math import gcd
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from ..student_teacher_crossshift import check_flip as audit
from ..student_teacher_crossvalue.refine import bracket

check = audit.check
HERE = Path(__file__).parent
MAPS = audit.MAPS
ROOT = (1,)*6
KNOWN = (0,)*5+(1,)
CAP = 12
RATE = (F(0), F(1,20), F(1,10), F(1,4), F(1,2))
FEE = F(2,25)
PERMS = tuple(permutations(range(4)))
TRANSFORMS = tuple(tuple(MAPS.index(frozenset(p[i] for i in a)) for a in MAPS)
                   for p in PERMS)
check(len(set(TRANSFORMS)) == 24)


def reorder(row, perm):
    return tuple(row[i] for i in perm)


def representative(raw):
    # Cue permutations and whole-sign reversal give all 48 signed permutations
    # of the three complementary pairs. The denominator cancels on conditioning.
    g = gcd(*raw)
    check(g > 0)
    pairs = sorted((min(raw[i],raw[5-i])//g, max(raw[i],raw[5-i])//g)
                   for i in range(3))
    return tuple(a for a,_ in pairs) + tuple(b for _,b in reversed(pairs))


def canonicalize(raw):
    # Give a usable map back to original cue names for a targeted request.
    target = representative(raw)
    g = gcd(*raw)
    normalized = tuple(a//g for a in raw)
    for index, perm in enumerate(TRANSFORMS):
        trial = reorder(normalized, perm)
        if target == trial or target == trial[::-1]:
            return target, PERMS[index], target != trial
    raise AssertionError(raw)


@lru_cache(None)
def profile(row, rate):
    # Conditional histories need not be symmetric. Average over the future target,
    # known set, and extra weak cue by re-labelling before invoking the overlap sum.
    bank = Counter(reorder(row, perm) for perm in TRANSFORMS)
    return audit.estimate([bank], 24*sum(row), rate)


@lru_cache(None)
def price(row, rate):
    return bracket(profile(row,rate), None)


@lru_cache(None)
def options(row, targeted):
    choices = []
    for cue in range(4):
        counts = Counter()
        for vector in audit.EMIT[cue]:
            values = tuple(a*b for a,b in zip(row,vector,strict=True))
            if sum(values):
                counts[representative(values)] += sum(values)
        check(sum(counts.values()) == 8*sum(row))
        choices.append(counts)
    if not targeted:
        choices = [sum(choices, Counter())]
    result = []
    for counts in choices:
        total = sum(counts.values())
        result.append(tuple((other, F(n,total)) for other,n in sorted(counts.items())))
    return tuple(result)


def tree():
    levels = [{ROOT}]
    for _ in range(CAP):
        levels.append({other for row in levels[-1]
                       for other,p in options(row,False)[0] if p>0})
    return [sorted(layer) for layer in levels]


def fixed(levels, rate, original):
    # The law from an iid purchase at deterministic k must exactly equal the
    # separately integrated whole-history law before taking a difference.
    probs = {ROOT:F(1)}
    for k,layer in enumerate(levels):
        check(set(layer) == set(probs))
        for j,key in enumerate(("first","weak")):
            ref = original[str(k)][str(rate)][key]
            for i in range(3):
                measured = sum(p*profile(row,rate)[j][i] for row,p in probs.items())
                check(measured == F(ref[i]))
        if k == CAP:
            return
        later = Counter()
        for row,mass in probs.items():
            for new,p in options(row,False)[0]:
                later[new] += mass*p
        probs = later


def charge(edges, future):
    return FEE + sum(p*future[z] for z,p in edges)


def backward(levels, rate, targeted):
    # Cost is lost hits plus acquisition fees. Solve both endpoints. The third
    # endpoint relaxes every extension by telling the old truth at the cap.
    knows = price(KNOWN, rate)[0]
    future = []
    table = []
    forced = []
    for k in range(CAP, -1, -1):
        current = [{},{},{}]
        for row in levels[k]:
            a,b = price(row,rate)
            check(a <= b and knows <= b)
            actions = []
            if k == CAP:
                for j,z in enumerate((a,b,knows)):
                    current[j][row] = z
            else:
                edges = options(row, targeted)
                for j,z in enumerate((a,b,a)):
                    cost,index = min((charge(group,future[j]),idx)
                                     for idx,group in enumerate(edges))
                    current[j][row] = min(z,cost)
                    actions.append(index if cost<z else -1)
                    if not k:
                        forced.append((cost,index))
            if k < CAP:
                table.append([k,row,*actions])
        future = current
    return forced,table


def rollout(rate,targeted,table,force):
    # Minimize the upper loss bound after agreeing to at least one acquisition.
    policy = {(k,row):action for k,row,_,action,_ in table}
    policy[0,ROOT] = force
    probs = {ROOT:F(1)}
    stop = [F(0)]*(CAP+1)
    low = high = F(0)
    for k in range(CAP+1):
        later = Counter()
        for row,mass in probs.items():
            index = policy[k,row] if k<CAP else -1
            if index<0:
                stop[k] += mass
                a,b = price(row,rate)
                low += mass*a
                high += mass*b
            else:
                for new,p in options(row,targeted)[index]:
                    later[new] += mass*p
        probs = later
    check(sum(stop) == 1)
    amount = sum(k*p for k,p in enumerate(stop))
    return dict(count=amount,stop=stop,paid=FEE*amount,
                losses=(low,high))


def certificate(levels,rate,targeted):
    start,finish = price(ROOT,rate)
    forced,table = backward(levels,rate,targeted)
    (a,_),(b,index),(free,_) = forced
    check(a <= b and free <= a)
    path = rollout(rate,targeted,table,index)
    check(path["losses"][1]+path["paid"] == b)
    check(path["losses"][0]+path["paid"] >= a)
    net = start-b,finish-a
    path["net"] = start-b,finish-path["losses"][0]-path["paid"]
    path["extra_per_query"] = (start-b)/path["count"]
    digest = sha256(json.dumps(table,separators=(",",":")).encode()).hexdigest()
    return dict(forced_optimum=net,unlimited_forced_upper=finish-free,
                optimal_including_stop=tuple(max(F(0),x) for x in net),
                forced_conservative=path,actions_sha256=digest,rows=len(table))


def run():
    tick = process_time_ns(), perf_counter_ns()
    raw = (HERE.parent/"student_teacher_crossshift"/"flip.json").read_bytes()
    fixed_law = json.loads(raw)["panels"]["independent_groups"]
    levels = tree()
    profiles = {}
    for rate in RATE:
        fixed(levels, rate, fixed_law)
        profiles[str(rate)] = {name:certificate(levels,rate,targeted)
                               for targeted,name in enumerate(("random","targeted"))}
    result = dict(fee=FEE,depth=CAP,nodes=[len(layer) for layer in levels],
                  fixed_law=sha256(raw).hexdigest(),verified_fixed_cases=len(RATE)*(CAP+1),
                  profiles=profiles)
    return result,dict(total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]],
                       profiles=profile.cache_info()._asdict())


if __name__ == "__main__":
    check(len(sys.argv)==2)
    result,times = run()
    with Path(sys.argv[1]).open("x") as dst:
        print(json.dumps(times,sort_keys=True,indent=2),file=dst)
    print(json.dumps(result,sort_keys=True,indent=2,default=str))
