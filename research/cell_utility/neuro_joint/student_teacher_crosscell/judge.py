"""Evaluator-only schema. Hidden choices use a separate stream after the action digest matches."""
from itertools import combinations
import random

import numpy as np

from . import generator as source

check=source.check
ORDER=tuple(v for k in range(1,4) for v in combinations(range(3),k))


def eligible(case):
    # Derive the instructed set or single-item support from the canonical request, independently
    # of the visible-prefix policy. No generator-selected target row is retained.
    tokens=case.text.split()
    roster=case.records
    matches=set(range(len(roster)))
    titles={i for i,item in enumerate(roster) if item.title in tokens}
    places={i for i,item in enumerate(roster) if item.place in tokens}
    markers={i for i,item in enumerate(roster) if item.token in tokens}
    if "except" in tokens:
        matches-=markers
    elif markers:
        matches&=markers
    if tokens[0]=="return":
        matches={i for i in matches if not roster[i].pending}
    if tokens[0]=="cancel":
        matches={i for i in matches if roster[i].pending}
    if "or" in tokens:
        matches&=titles|places
    else:
        if titles:
            matches&=titles
        if places:
            matches&=places
    check(bool(matches))
    whole="all" in tokens or "both" in tokens
    listed=sorted(range(len(roster)),key=lambda i:int(i not in markers)) if case.promote else list(range(len(roster)))
    return tuple(i for i,slot in enumerate(listed) if slot in matches),whole


def outcomes(case):
    chosen,whole=eligible(case)
    options=(chosen,) if whole else tuple((j,) for j in chosen)
    return tuple(ORDER.index(x) if x in ORDER else 7 for x in options)


def reveal(seed,domain,j):
    case=source.request(seed,domain,j)
    allowed=outcomes(case)
    hidden=random.Random(seed+b"/crosscell/intent/v1/"+domain.encode()+j.to_bytes(4,"big"))
    target=hidden.choice(allowed)
    # Probability mass in sixtieths. Every eligible set has size at most five.
    mass=np.zeros(8,np.int64)
    for k in allowed:
        mass[k]+=60//len(allowed)
    check(mass.sum()==60)
    return case.index,target,mass,int(len(allowed)>1)
