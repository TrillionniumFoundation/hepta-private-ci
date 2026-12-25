"""HIA linear optimization oracle for the two-refinement subset of law_control.

The supplied terminal scores are unnormalized prefix contributions. Each is
rounded once by a dot product before this routine. Costs in Model determine
the available branches. The MP1 reserve profile independently limits depth.
"""

from fractions import Fraction
import math
import random

from hia_choice import RESERVES
from law_control import Model, STOP, gradient


def backup(model, terminal, call, collapse=True):
    """Return an exact maximizing policy for finite binary64 terminal scores."""
    if model.budget != 3 or terminal.keys() != model.stop.keys():
        raise ValueError("requires the two-step model and its complete state table")
    if not all(map(math.isfinite, terminal.values())):
        raise ValueError("non-finite terminal scores")
    shift = 51 - math.frexp(max(map(abs, terminal.values())))[1]
    values = {}
    support = {}
    fallback = False
    for s, children in model.children.items():
        depth = s[0].bit_count()
        stop = round(math.ldexp(terminal[s], shift))
        terms = [0] * 8
        choices = {0: (stop, STOP)}
        leaves = {0: (s,)}
        mask = 0
        for j, left, right in children:
            (x, lp), (y, rp) = values[left], values[right]
            # Selected suffixes can differ in order yet contribute identical
            # terminal multisets. Keep the first such action. Any uncertain
            # suffix triggers full exact DP, including the collapsed actions.
            key = tuple(sorted(support[left] + support[right]))
            if collapse and key in leaves.values():
                continue
            leaves[j + 1] = key
            terms[2*j:2*j+2] = [x, y]
            choices[j+1] = (x + y, (j, lp, rp))
            mask |= 1 << j
        packed = call([depth, RESERVES[depth], mask, stop, *terms])
        if packed < 0:
            raise ValueError("HIA rejected law input")
        gap, action = divmod(packed, 8)
        values[s] = choices[action]
        support[s] = leaves[action]
        # Up to 2**(2-depth) leaves, half a grid unit per terminal.
        fallback |= bool(children and gap <= 1 << (2 - depth))
    if fallback:
        for s, children in model.children.items():
            best = Fraction(terminal[s]), STOP
            for j, left, right in children:
                (x, lp), (y, rp) = values[left], values[right]
                if x + y > best[0]:
                    best = x + y, (j, lp, rp)
            values[s] = best
    return values[0, 0][1], fallback


def enumerate_plans(model, state=(0, 0)):
    yield STOP, [state]
    for j, left, right in model.children[state]:
        for lp, ll in enumerate_plans(model, left):
            for rp, rl in enumerate_plans(model, right):
                yield (j, lp, rp), ll + rl


def validate(call, count=256, vary=False):
    """Use gradients of the same constrained law problem at reachable laws."""
    rng = random.Random(71237)
    model = Model(budget=3)
    pure = dict(enumerate_plans(model))
    raw_fallbacks = fallbacks = float_differences = 0
    winners = [0] * 5
    excess = Fraction(0)
    for _ in range(count):
        if vary:
            model = Model(budget=3, fee=rng.uniform(0., .3),
                          accuracy=[rng.uniform(.5, 1.) for _ in range(4)])
        masks = list(model.fixed)
        weights = [rng.expovariate(1.) for _ in masks]
        v = sum(w * model.fixed[m] for w, m in zip(weights, masks)) / sum(weights)
        g = gradient(model, v, penalty=10 ** rng.uniform(-2., 3.))
        terminal = {s: -float(value @ g) for s, value in model.stop.items()}
        raw, raw_fallback = backup(model, terminal, call, collapse=False)
        p, fallback = backup(model, terminal, call)
        raw_fallbacks += raw_fallback
        if p != raw:
            raise ValueError("collapsing equivalent suffixes changed the policy")
        totals = {policy: sum(Fraction(terminal[s]) for s in leaves)
                  for policy, leaves in pure.items()}
        if p != max(totals, key=totals.get):
            raise ValueError("native oracle and enumerated plans disagree")
        ordinary, _ = model.oracle(g, True)
        float_differences += p != ordinary
        excess = max(excess, totals[p] - totals[ordinary])
        fallbacks += fallback
        winners[0 if not p else p[0] + 1] += 1
    return dict(model_budget=model.budget, states=len(model.stop), pure_plans=len(pure),
                cases=count, exact_matches=count, fallback=fallbacks, uncollapsed_fallback=raw_fallbacks,
                root_counts=winners, ordinary_plan_changes=float_differences,
                max_ordinary_regret=float(excess))
