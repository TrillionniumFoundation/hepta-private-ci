"""A single intent prices all possible writing trees, even when their draw is public."""
from fractions import Fraction as F
from functools import cache
from itertools import product

from ..student_coupling import solver as opt

s, check = opt.s, opt.check
D = 3
ERROR = s.FIRST[1]


def packing(masks):
    """Return a maximum fractional packing of nonempty error sets on three positions."""
    check(all(0 < m < 8 for m in masks))
    if not masks:
        return {}
    common = 7
    for m in masks:
        common &= m
    if common:
        return {min(masks): F(1)}
    if {1, 2, 4}.issubset(masks):
        return {i: F(1) for i in (1, 2, 4)}
    for a, b in product(sorted(masks), repeat=2):
        if not (a & b):
            return {a: F(1), b: F(1)}
    check({3, 5, 6}.issubset(masks))
    return {i: F(1, 2) for i in (3, 5, 6)}


def families(d):
    """All subsets of mutually non-ancestral wrong leaves of depth at most d."""
    yield ((),)
    if d:
        subs = list(families(d-1))
        for left, right in product(subs, repeat=2):
            yield tuple((0, *p) for p in left) + tuple((1, *p) for p in right)
    else:
        yield ()


def bundle(family):
    """Collapsing correct suffixes to the same mask preserves the error budget."""
    return {sum(1 << j for j, bit in enumerate(path) if bit) for path in family}


def analyze_families():
    """Compare all prefix-free error families to independent rational LP witnesses."""
    table = {}
    for group in families(D):
        w = tuple(int(any(seq[:len(p)] == p for p in group)) for seq in opt.scenarios(D))
        lo, hi, _, _ = opt.worst(D, w)
        check(lo == hi)
        masks = bundle(group)
        if 0 in masks:
            check(lo >= s.FIRST[0])
            name = "all_correct_is_wrong"
        else:
            proof = packing(masks)
            for j in range(D):
                check(sum(x for m, x in proof.items() if m & (1 << j)) <= 1)
            check(set(proof) <= masks and lo == ERROR * sum(proof.values()))
            name = str(lo)
        table[name] = table.get(name, 0) + 1
    check(sum(table.values()) == 677)
    return table


def restricted(labels, prior, position):
    """Allow writes only after a wrong reply at position j for report intent 0.

    The state variable is computed by matching a visible answer to a hypothetical
    report user's answer. The policy does not get to read an actual error bit.
    """
    check(labels[0] == s.c.env.REPORT and position in (0, 1, 2, 3))

    @cache
    def solve(remaining, errors, allow):
        weight = tuple(n * 17**(D - remaining - e) for n, e in zip(prior, errors, strict=True))
        best = None
        for action in (s.REFUSE, *sorted(set(labels))):
            if not allow and action in s.c.env.WRITES:
                continue
            value = 20**remaining * sum(n * s.reward(action, y)
                                         for n, y in zip(weight, labels, strict=True))
            if best is None or value > best:
                best, chosen = value, s.Node(action)
        if remaining:
            for mask in s.c.MASKS:
                cost = sum(weight) * 22 * 20**(remaining - 1)
                total, children = -cost, []
                for answer in (False, True):
                    miss = tuple(s.wrong(mask, answer, i) for i in opt.GOALS)
                    state = tuple(a + b for a, b in zip(miss, errors, strict=True))
                    allowed = allow or (D - remaining + 1 == position and bool(miss[0]))
                    score, tree = solve(remaining - 1, state, allowed)
                    total += score
                    children.append(tree)
                if total > best:
                    best, chosen = total, s.question(mask, *children)
        return best, chosen

    score, tree = solve(D, (0, 0, 0, 0), False)
    value = F(score, 10 * sum(prior) * 20**D)
    check(value == opt.utility(tree, labels, prior))
    for seq, risk in zip(opt.scenarios(D), opt.risks(tree, labels, D)[0], strict=True):
        check(not risk or (position > 0 and seq[position-1] == 1))
    return value, tree


def pure_risks(tree, labels):
    """Exact in these examples: at most one common error position per intent is needed."""
    result = []
    for w in opt.risks(tree, labels, D):
        lo, hi, *_ = opt.worst(D, w)
        check(lo == hi)
        result.append(lo)
    return result


def optimize(labels, prior):
    """Analytic upper bound using only the public risk constraint of report intent."""
    safe, *slots = [restricted(labels, prior, j) for j in range(D + 1)]
    no_write, base = safe
    _, open_score = s.optimize(labels, prior, D, "open")
    common, tree = max(slots, key=lambda x: x[0])
    # A tree with a writing leaf has public risk >= .05 on report intent.
    # Without a common position its risk is >= .075, or >= .85 if all-correct hits.
    slope = max((common - no_write) / ERROR, (open_score - no_write) / (F(3, 2) * ERROR))
    upper = no_write + s.LIMIT * slope
    mix = {base: F(1)}
    if common > no_write:
        alpha = s.LIMIT / ERROR
        mix = {base: 1 - alpha, tree: alpha}
    actual = sum(x * opt.utility(t, labels, prior) for t, x in mix.items())
    costs = {t: pure_risks(t, labels) for t in mix}
    risks = [sum(x * costs[t][i] for t, x in mix.items()) for i in opt.GOALS]
    check(max(risks) <= s.LIMIT and min(risks) >= 0)
    check(upper == actual)
    return mix, dict(safe=str(no_write), restricted=[str(score) for score, _ in slots],
                     open=str(open_score), slope=str(slope), upper=str(upper),
                     lower=str(actual), public=[str(x) for x in risks])


def counterexample(labels, mix, goal):
    """For each revealed tree choose a different exact coupling at the same goal."""
    rows, total = [], F(0)
    for t, x in mix.items():
        exposure = opt.risks(t, labels, D)[goal]
        lo, hi, q, _ = opt.worst(D, exposure)
        check(lo == hi)
        shown = [{"sequence": "".join("CER"[z] for z in seq), "mass": str(prob),
                  "error": bool(event)}
                 for seq, prob, event in zip(opt.scenarios(D), q, exposure, strict=True) if prob]
        rows.append(dict(tree=t.code(), probability=str(x), responses=shown))
        total += x * lo
    private = opt.worst(D, opt.mixture_risk(mix, labels, D, goal))[1]
    check(private <= s.LIMIT < total)
    return dict(goal=goal, private=str(private), revealed=str(total), witness=rows)
