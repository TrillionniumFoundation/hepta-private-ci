"""A finite panel upper bound for deterministic or randomized equivariant selectors."""
from collections import defaultdict
from fractions import Fraction
from math import comb,prod
from .host import check


def orbit(inputs,bits):
    check(len(inputs)>0 and len(inputs)==len(bits),"width")
    groups = defaultdict(list)
    for x,y in zip(inputs,bits,strict=True):
        check(y in (False,True),"membership")
        groups[tuple(x)].append(int(y))
    order = sorted(groups)
    key = tuple((k,len(groups[k])) for k in order)
    labels = tuple(sum(groups[k]) for k in order)
    count = prod(comb(n,t) for (_,n),t in zip(key,labels,strict=True))
    return key,labels,count


def bound(records):
    """Each record is (local vectors, reference membership bits, rational weight)."""
    classes = defaultdict(lambda:defaultdict(Fraction))
    possible = random_possible = mass = Fraction()
    n = collisions = 0
    for candidates,gold,weight in records:
        check(weight>0,"weight")
        features,counts,multiplicity = orbit(candidates,gold)
        mass += weight
        n += 1
        if multiplicity==1:
            possible += weight
        random_possible += weight/multiplicity
        classes[features][counts,multiplicity] += weight
    hard = soft = Fraction()
    for labels in classes.values():
        collisions += int(len(labels)>1)
        hard += max([w for (_,size),w in labels.items() if size==1] or [0])
        soft += max(w/size for (_,size),w in labels.items())
    check(n>0 and hard<=possible<=mass and hard<=soft<=random_possible<=mass,"bound")
    return dict(trials=n,classes=len(classes),conflicting=collisions,
                deterministic=float(hard/mass),randomized=float(soft/mass),
                within_deterministic=float(possible/mass),within_randomized=float(random_possible/mass))
