"""Post-hoc decision bounds only. No identities or actual grant choices are published."""
from fractions import Fraction
from itertools import product
import json

from ..option.ordinary import candidates, charge
from ..option.planner import primary


def groups():
    rows = []
    for plan in primary():
        xs = plan.inputs
        for group, offer, _, gains in candidates(xs, plan):
            if offer is None:
                continue
            t, q = offer
            j = max(range(t, len(xs)), key=gains.get)
            paid = charge(xs, group, t, q)
            wait = charge(xs, group, j, None)
            rows.append(tuple((paid[h], wait[h]) for h in group))
    return rows


def evaluate(rows):
    totals = [(sum(x for x, _ in g), sum(y for _, y in g)) for g in rows]
    n = sum(map(len, rows))
    paid = sum(x for x, _ in totals)
    wait = sum(y for _, y in totals)
    cuts = [Fraction(a, b) for a, b in totals]
    keys = sorted(set(cuts) | {Fraction(0), Fraction(1), Fraction(paid, wait)})

    def choose(p):
        return tuple(p >= cut for cut in cuts)

    def earned(p, picks):
        return sum(b*p if take else a for take, (a, b) in zip(picks, totals))

    def best(p):
        return earned(p, choose(p))

    def gap(p, picks):
        return best(p)-earned(p, picks)

    curves = []
    for p in sorted(set(keys) | {Fraction(i, 10) for i in range(11)}):
        value = best(p)
        hidden = sum(max(a, b*p) for row in rows for a, b in row)
        uniform = max(paid, p*wait)
        curves.append(dict(p=str(p), prefix=str(value), no_prefix=str(uniform),
                           blind_loss=str(value-uniform), hidden_bound=str(hidden),
                           residual=str(hidden-value)))

    # Miscalibration. Close each policy interval; a tie may give a supremum only.
    intervals = sorted(set(cuts) | {Fraction(0), Fraction(1)})
    regrets = {}
    for e in (Fraction(1, 20), Fraction(1, 10), Fraction(1, 5), Fraction(2, 5), Fraction(1)):
        regrets[str(e)] = str(max(
            gap(p, choose(left)) for left, right in zip(intervals, intervals[1:])
            for p in (max(Fraction(0), left-e), min(Fraction(1), right+e))))

    # Each availability is a potential outcome, including the unobserved offers on paid paths.
    options = {}
    for picks in product((False, True), repeat=len(rows)):
        base = sum(a for take, (a, _) in zip(picks, totals) if not take)
        changes = sorted(w if take else 0 for row, take in zip(rows, picks) for _, w in row)
        size = sum(len(row) for row, take in zip(rows, picks) if take)
        options[picks] = [(base+sum(changes[:k]), base+sum(changes[n-k:]), size)
                          for k in range(n+1)]
    result = []
    for k in range(n+1):
        p = Fraction(k, n)
        regular = choose(p)
        blind = (wait*p >= paid,)*len(rows)
        secure = max(options, key=lambda picks: (options[picks][k][0], -options[picks][k][2]))
        def values(picks):
            low, high, attempts = options[picks][k]
            return dict(worst=low, best=high, waits=attempts)
        result.append(dict(potential=k, uniform=values(blind), prefix=values(regular),
                           robust=values(secure)))
    return dict(curves=curves, error=regrets, adversarial=result)


if __name__ == "__main__":
    print(json.dumps(evaluate(groups()), sort_keys=True, separators=(",", ":")))
