"""Verify explicit 630-ticket laws. No solver and no new SDK run are needed."""
from collections import Counter
from fractions import Fraction as Q
from math import comb, prod
import json

from ..lot.contract import availability, population
from ..lot.extrema import compositions
from ..lot.routing import WIDTH, K
from ..option.ordinary import candidates
from ..option.planner import primary
from ..waitoffer.private_draw import critical
from ..waitoffer.robust import groups


# Bit 0 is the first eligible group. A set bit selects wait.
NINE = ((6, 51), (7, 56), (14, 63), (22, 90), (36, 15), (38, 55), (68, 203),
        (69, 7), (132, 90))
TWELVE = ((4, 8), (5, 43), (6, 56), (12, 7), (14, 56), (20, 7), (21, 20), (22, 63),
          (38, 70), (68, 140), (70, 70), (132, 90))
EXCLUDE = (0, 3, 2, 0, 1, 0, 1, 1)


def includes(mask, i):
    return (mask >> i) & 1


def prior(rates):
    return tuple(Counter(sum(1 << i for i, r in enumerate(rates) if t*r < WIDTH)
                         for t in range(WIDTH)).items())


def dispatch(law, ticket):
    if type(ticket) is not int or not 0 <= ticket < WIDTH:
        raise ValueError("unsigned ticket below 630 required")
    for mask, size in law:
        if ticket < size:
            return mask
        ticket -= size
    raise ValueError("incomplete law")


def weight(mask, gains):
    return sum(x for i, x in enumerate(gains) if includes(mask, i))


def evaluate(law, vector):
    differences = [(weight(mask, vector), mass) for mask, mass in law]
    return (sum(m for d, m in differences if d > 0),
            sum(m for d, m in differences if d < 0),
            sum(m*d for d, m in differences))


def tied(rows, rates):
    caps = [sum(w == r for _, w in row) for row, r in zip(rows, rates, strict=True)]
    delta = [sum(w*int(w <= r)-a for a, w in row) for row, r in zip(rows, rates, strict=True)]
    profiles = []
    for cuts in compositions(sum(caps)-18, caps):
        outcomes = tuple(d-r*n for d, r, n in zip(delta, rates, cuts, strict=True))
        cardinality = prod(comb(m, k) for m, k in zip(caps, cuts, strict=True))
        profiles.append((outcomes, cardinality))
    witness = tuple(d-r*n for d, r, n in zip(delta, rates, EXCLUDE, strict=True))
    if sum(EXCLUDE) != 8 or any(n > m for n, m in zip(EXCLUDE, caps, strict=True)):
        raise ValueError("infeasible witness")
    return caps, delta, profiles, witness


def arbitrary(rows, k):
    n = list(map(len, rows))
    tail = []
    for row in rows:
        amounts = sorted((w for _, w in row), reverse=True)
        fee = sum(a for a, _ in row)
        tail.append([sum(amounts[t:])-fee for t in range(len(amounts)+1)])
    for cuts in compositions(sum(n)-k, n):
        vector = tuple(t[c] for c, t in zip(cuts, tail, strict=True))
        count = prod(comb(m, drop) for m, drop in zip(n, cuts, strict=True))
        yield vector, count


def summarize(law, cases, expected):
    scores = Counter()
    for v, multiplicity in cases:
        scores[evaluate(law, v)] += multiplicity
    if sum(scores.values()) != expected:
        raise ValueError("coverage")
    smallest = min(w for w, _, _ in scores)
    return dict(min_win=smallest,
                max_loss=max(l for _, l, _ in scores),
                min_diff=str(Q(min(u for _, _, u in scores), WIDTH)),
                worst_win_count=sum(n for (w, _, _), n in scores.items()
                                    if w == smallest) if expected == comb(26, 8) else None)


def selected():
    plans = primary()
    roster, _ = population(plans)
    fixed = availability(roster)
    result = []
    for part, plan in enumerate(plans):
        for group, offer, _, _ in candidates(plan.inputs, plan):
            if offer is not None:
                result.append(sum(roster[part, i].w*int((part, i) in fixed)-roster[part, i].a
                                  for i in group))
    return result


def reacts(law, rows):
    paid = sum(a for group in rows for a, _ in group)
    worst = []
    for mask, mass in law:
        constant = sum(a for i, g in enumerate(rows) if not includes(mask, i) for a, _ in g)
        values = sorted(w*includes(mask, i) for i, g in enumerate(rows) for _, w in g)
        worst.append((constant+sum(values[:K])-paid, mass))
    return str(Q(sum(x*y for x, y in worst), WIDTH))


def verify():
    rows = groups()
    rates = list(map(critical, rows))
    margins = [WIDTH//r for r in rates]
    caps, delta, profiles, witness = tied(rows, rates)
    if witness != (4, 1, -1, 4, 0, 8, 0, -2):
        raise ValueError("wrong upper bound witness")
    union = (1 << 0) | (1 << 3) | (1 << 5)
    if any(weight(mask, witness) > 0 and not mask & union
           for mask in range(256) if includes(mask, 2)):
        raise ValueError("union bound failed")
    bound = weight(union, margins)
    full = list(arbitrary(rows, K))
    first = selected()
    laws = {}
    for name, law in (("nested", prior(rates)), ("nine", NINE), ("twelve", TWELVE)):
        if (sum(n for _, n in law) != WIDTH or
            any(not 0 <= mask < 256 or n <= 0 for mask, n in law) or
            [sum(includes(mask, i)*n for mask, n in law) for i in range(8)] != margins):
            raise ValueError("changed information budget")
        if any(evaluate(law, v)[2] != 569 for v, _ in profiles):
            raise ValueError("worst mean changed")
        laws[name] = dict(tied=summarize(law, profiles, comb(26, 8)),
                          all=summarize(law, full, comb(80, 11)),
                          seen_then_allocated=reacts(law, rows),
                          locked_win_loss=list(evaluate(law, first)[:2]))
    if laws["twelve"]["all"]["min_win"] != bound:
        raise ValueError("optimal guarantee not reached")
    return dict(rates=rates, wait_tickets=margins, conditional_caps=caps, delta=delta,
                tied_vectors=len(profiles), all_vectors=len(full), guarantee=bound,
                witness=list(witness), laws=laws)


if __name__ == "__main__":
    print(json.dumps(verify(), separators=(",", ":"), sort_keys=True))
