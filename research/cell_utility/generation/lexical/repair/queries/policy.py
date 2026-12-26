"""Pure decision rules. The caller supplies only requested finite answers."""
from functools import lru_cache
from itertools import permutations

from ....data import require
from ..fit import HEALTHY,SUBSETS

# Group order is the order of the public requests in READS.
OBS = ((0,1,2),(3,),(4,),(5,),(6,7))
OPS = ((0,1,2),(3,),(4,),(7,8),(5,6))
FIVE = tuple(range(5))
CENTER = 3
OPTIONAL = (1,3,4)
SCHEDULES = {''.join('1' if mask&(1<<j) else '0' for j in range(3)):
             tuple(g for g in FIVE if g in (0,2) or mask&(1<<OPTIONAL.index(g)))
             for mask in range(8)}


def plan(model,replies):
    """The public answer is a tuple of booleans, not a hidden system state."""
    require(0 in replies and 2 in replies,"a reversible toggle needs an answer")
    bits = [None]*8
    for g in FIVE:
        if g in replies:
            require(len(replies[g])==len(OBS[g]),"reply shape")
            for i,b in zip(OBS[g],replies[g]):
                bits[i] = b
    # Unasked groups remain missing, and receive an explicit worst-case action.
    # The model is known to be coordinatewise, checked on all 256 combinations.
    filled = tuple(h if b is None else b for h,b in zip(HEALTHY,bits))
    observed = SUBSETS[model.choose(filled)]
    return tuple(sorted(i for g in FIVE for i in OPS[g] if g not in replies or i in observed))


def cautious(ask,permissions):
    """Use extra queries if there may be no other reason for a network refresh."""
    replies = {0:ask(0),2:ask(2)}
    if replies[0]==HEALTHY[:3]:
        replies[3] = ask(3)
        if replies[3][0]==HEALTHY[5]:
            replies[1] = ask(1)
    if permissions:
        replies[4] = ask(4)
    return replies


def active(sent):
    return tuple(g for g in FIVE if any(i in sent for i in OPS[g]))


def possible(sent,g):
    return tuple(i for i in OPS[g] if i in sent)


def inferable(sent,g):
    return g==CENTER or len(possible(sent,g))==1


def objective(sent,order):
    costs = []
    for q,g in enumerate(order,1):
        questions = q-int(q==len(order) and inferable(sent,g))
        cost = questions+1+(2 if g==CENTER else 1)
        costs.extend([cost]*len(possible(sent,g)))
    require(len(costs)==len(sent)>0,"recovery inventory")
    return max(costs),sum(costs),order


@lru_cache(maxsize=256)
def optimal(sent):
    return min(objective(sent,order) for order in permutations(active(sent)))


def inspect_group(model,g,reply):
    """Keep the output for this answered group only."""
    bits = list(HEALTHY)
    require(len(reply)==len(OBS[g]),"group answer width")
    for i,b in zip(OBS[g],reply):
        bits[i] = b
    action = SUBSETS[model.choose(tuple(bits))]
    require(set(action)<=set(OPS[g]),"independent actions")
    return action


def recovery(model,sent,strategy):
    """Yield the next question; receive only that answer, then return the new plan."""
    require(strategy in ("full","touched","selective"),"protocol")
    if strategy=="selective":
        _,_,order = optimal(sent)
        for k,g in enumerate(order):
            if k==len(order)-1 and inferable(sent,g):
                return possible(sent,g)
            needs = inspect_group(model,g,(yield g))
            if needs:
                return needs
        raise ValueError("no remaining fault under single omission")
    action = []
    for g in FIVE if strategy=="full" else active(sent):
        action.extend(inspect_group(model,g,(yield g)))
    return tuple(sorted(action))
