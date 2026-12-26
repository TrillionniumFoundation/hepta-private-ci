"""Price all 3-question trees for both target and mistaken-order selections."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product

from prefix import root
from ..student_order_mix import solver as m

s, check = m.s, m.check
DEPTH = 3
EMPTY = (0,) * 8


@dataclass(frozen=True)
class Candidate:
    tree: s.Node
    amount: int
    events: tuple


@dataclass(frozen=True)
class Policy:
    tree: s.Node
    net: F
    risks: tuple


def prior(cue):
    check(cue in m.CUES)
    return tuple(3 if i == cue else 1 for i in m.GOALS)


def leaf(action, labels, d):
    if action not in s.c.env.WRITES:
        return EMPTY
    full = (1 << 3**(DEPTH-d)) - 1
    return tuple(0 if action == y else full for y in labels) + (full,)*4


def join(mask, left, right, d):
    # The first non-refusal is correct (0) or wrong (1). A refusal never writes.
    shift = 3**(DEPTH-d-1)
    return tuple((a << shift) | b if mask & (1 << (i%4)) else a | (b << shift)
                 for i,(a,b) in enumerate(zip(left, right, strict=True)))


def dominates(x, y):
    return all(not (a & ~b) for a,b in zip(x, y, strict=True))


def enumerate_trees(labels, cue):
    """At fixed prefix, preserve any tree that might win for a nonnegative risk price."""
    counts = [[0]*4 for _ in range(4)]
    weights = prior(cue)
    check((m.P, m.E, m.R) == (F(17,20), F(1,20), F(2,20)))

    @cache
    def solve(d, errors):
        mass = [n * 17**(d-e) for n,e in zip(weights, errors, strict=True)]
        choices = {}

        def insert(tree, amount, events):
            counts[d][0] += 1
            if events not in choices or amount > choices[events].amount:
                choices[events] = Candidate(tree, amount, events)

        for a in (s.REFUSE, *sorted(set(labels))):
            # The mistaken target earns no success; any proposal to write is wrong.
            mistaken = -10*int(a in s.c.env.WRITES) - int(a == s.REFUSE)
            amount = 20**(DEPTH-d) * sum(w*(17*s.reward(a,y)+mistaken)
                                        for w,y in zip(mass, labels, strict=True))
            insert(s.Node(a), amount, leaf(a, labels, d))
        if d < DEPTH:
            cost = 18 * 22 * 20**(DEPTH-d-1) * sum(mass)
            for mask in s.c.MASKS:
                children = []
                for reply in (False,True):
                    miss = tuple(n+s.wrong(mask, reply, i) for i,n in enumerate(errors))
                    children.append(solve(d+1, miss))
                for left, right in product(*children):
                    amount = left.amount + right.amount - cost
                    events = join(mask, left.events, right.events, d)
                    insert(s.question(mask, left.tree, right.tree), amount, events)
        counts[d][1] += len(choices)
        safe = choices.pop(EMPTY)
        keep = [safe]
        for p in sorted(choices.values(), key=lambda z:(-z.amount, sum(u.bit_count() for u in z.events))):
            if p.amount <= safe.amount:
                continue
            counts[d][2] += 1
            if d and any(dominates(v.events, p.events) for v in keep[1:]):
                continue
            keep.append(p)
        counts[d][3] += len(keep)
        return tuple(keep)

    group = solve(0, (0,)*4)
    return group, counts, 20*10*20**DEPTH*sum(weights)


def event_vector(tree, labels):
    """Independent check against the full-action simulator on all 27 potential histories."""
    bits = [0]*8
    for g in m.GOALS:
        for i, z in enumerate(m.opt.scenarios(DEPTH)):
            action = m.opt.terminal(tree, g, z)
            if action in s.c.env.WRITES:
                bits[g+4] |= 1 << i
                if action != labels[g]:
                    bits[g] |= 1 << i
    return tuple(bits)


def exact_value(tree, labels, cue):
    weights = prior(cue)
    value = F(0)
    for g, weight in enumerate(weights):
        for prob, action, count, _ in s.paths(tree, g, "independent"):
            error = int(action in s.c.env.WRITES)
            right = int(action == labels[g]) - error*int(action != labels[g])
            term = m.P*right - m.E*error - (m.P+m.E)*F(count+int(action == s.REFUSE), 10)
            value += term * prob * weight / sum(weights)
    return value


def frontiers(bank, generate=False):
    """Only at the root, replace event inclusion with the exact worst rates."""
    _, labels = m.inventory()

    @cache
    def exposure(bits):
        w = tuple((bits >> j) & 1 for j in range(27))
        lo, hi = m.b.private.exposure(w, DEPTH, bank, generate)
        check(lo == hi)
        return hi

    summary, menus = {}, {}
    for status, cue in product(range(3), m.CUES):
        y = labels[status]
        rows, counts, denom = enumerate_trees(y, cue)
        group = {}
        for row in rows:
            risks = tuple(exposure(u) for u in row.events)
            if risks not in group or group[risks].amount < row.amount:
                group[risks] = row
        best = []
        for costs,row in sorted(group.items(), key=lambda pair:(-pair[1].amount, sum(pair[0]))):
            if any(all(a<=b for a,b in zip(p.risks, costs, strict=True)) for p in best):
                continue
            value = F(row.amount, denom)
            check(value == exact_value(row.tree, y, cue))
            check(row.events == event_vector(row.tree, y))
            best.append(Policy(row.tree, value, costs))
        check(any(not any(t.risks) for t in best))
        key = f"{status},{cue}"
        menus[status, cue] = tuple(best)
        summary[key] = dict(counts=counts, risks=len(group), size=len(best),
                            candidates=root([[row.tree.code(), row.amount, row.events] for row in rows]),
                            frontier=[dict(tree=t.tree.code(), net=str(t.net),
                                           risks=list(map(str, t.risks))) for t in best])
    return menus, summary
