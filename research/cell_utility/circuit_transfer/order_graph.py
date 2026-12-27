"""Precedence evidence from serial, successful, non-repeating local examples."""
from itertools import combinations,permutations,product

ALL = tuple(range(4))
PAIRS = tuple(combinations(ALL,2))
TASKS = (*combinations(ALL,3),ALL)
ARCS = tuple(permutations(ALL,2))
CYCLES = tuple(t for n in (2,3,4) for t in permutations(ALL,n) if t[0]==min(t))


def check(v):
    if not v:
        raise ValueError("serial order experiment")


def relations():
    for choices in product(range(3),repeat=6):
        edges = frozenset(p if d==1 else p[::-1] for p,d in zip(PAIRS,choices) if d)
        if all((i,k) in edges for i,j in edges for l,k in edges if j==l):
            yield edges


def respects(order,edges):
    rank = {t:i for i,t in enumerate(order)}
    return len(rank)==len(order) and all(rank[a]<rank[b] for a,b in edges if a in rank and b in rank)


def sort(task,edges):
    return next((p for p in permutations(sorted(task)) if respects(p,edges)),None)


def observe_pair(true,pair,reverse):
    check(pair in PAIRS)
    pref = pair[::-1] if reverse else pair
    return pref if respects(pref,true) else pref[::-1]


def possible(observed):
    # If b was observed before a, a cannot have to precede b.
    return frozenset((a,b) for a,b in ARCS if (b,a) not in observed)


def next_pair(graph,asked):
    for loop in CYCLES:
        arcs = list(zip(loop,loop[1:]+loop[:1]))
        if all(edge in graph for edge in arcs):
            free = sorted({tuple(sorted(e)) for e in arcs}-set(asked))
            if free:
                return free[0]
            # A fully tested cycle cannot be broken by any remaining pair.
            return None
    return None


def derived(total,actions,indices):
    """Recover a cue map and precedence witnesses from existing moment coordinates."""
    ids = tuple(actions)
    check(len(set(ids))==len(ids)==4 and len(indices)==4)
    binding = []
    for slot in indices:
        t = 40+slot
        agrees = []
        for j,tool in enumerate(ids):
            k = 65+tool
            count = int(total[:,64,k].sum())
            overlap = int(total[:,t,k].sum())
            present = int(total[0,t,t])
            if count>0 and count+present==2*overlap:
                agrees.append(j)
        check(len(agrees)==1)
        binding.append(agrees[0])
    check(len(set(binding))==4)
    observed = frozenset((i,j) for i,j in ARCS if total[1,24+ids[i],65+ids[j]]>0)
    check(all(total[1,24+u,65+u]==0 for u in ids))
    return tuple(binding),observed
