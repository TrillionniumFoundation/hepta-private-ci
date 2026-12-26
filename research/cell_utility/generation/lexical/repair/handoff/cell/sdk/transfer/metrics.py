"""Only aggregate, fixed-panel scoring. Forecasters never see this module's labels."""
from collections import Counter, defaultdict
from math import lcm

from .......data import require
from ..observation.fixture import target
from ..observation.model import PERMUTATIONS, points
from .model import ARMS, COUNTS, OBJECTIVES

CONTEXTS = ("none", "U", "R", "S", "D", "C", "ur", "raw", "joint", "exact")


def semantics(tasks, known):
    info = Counter()
    sizes = Counter()
    names, sets = set(), set()
    for t in tasks:
        evaluation = t["evaluation_criteria"]
        actions = evaluation["actions"]
        require(isinstance(actions, list), "published action list")
        names_here = target(t)
        names.update(names_here)
        sets.add(frozenset(names_here))
        sizes[len(names_here)] += 1
        basis = set(evaluation["reward_basis"])
        roles = Counter(a.get("requestor", "assistant") for a in actions)
        info.update(tasks=1, actions=len(actions), assistant=roles["assistant"], user=roles["user"],
                    other=len(actions)-roles["user"]-roles["assistant"],
                    missing_role=sum("requestor" not in a for a in actions),
                    empty=int(not names_here), repeated=int(roles["assistant"] > len(names_here)),
                    unseen_method=int(not names_here <= set(known)),
                    env_only=int(basis == {"ENV_ASSERTION"}), with_actions=int("ACTION" in basis),
                    assertions=len(evaluation["env_assertions"] or []))
    return dict(info, distinct_names=len(names), distinct_sets=len(sets), set_sizes=sizes)


def targets(tasks, known):
    extra = sorted(set().union(*(target(t) for t in tasks))-set(known))
    alphabet = known+extra
    ys = [sum(1 << alphabet.index(k) for k in target(t)) for t in tasks]
    return ys, len(alphabet)


def sample_weights(groups, reasons):
    counts = Counter(groups)
    weight = lcm(*counts.values())
    return dict(all=[1]*len(groups), group=[weight//counts[k] for k in groups],
                speed=[int(r == 2) for r in reasons], service=[int(r == 3) for r in reasons])


def score(ys, zs, ws):
    h = f = u = 0
    for y, z, n in zip(ys, zs, ws, strict=True):
        a, b, c = points(y, z)
        h, f, u = h+n*a, f+n*b, u+n*c
    return dict(hits=h, sum_f=f, utility=u)


def paired(ys, left, right, weights):
    a = b = c = d = 0
    for y, i, j, n in zip(ys, left, right, weights, strict=True):
        a += n*int(y == i == j)
        b += n*int(y == i and y != j)
        c += n*int(y != i and y == j)
        d += n*int(y != i and y != j)
    return [a, b, c, d]


def ceiling(ys, ws, cells, names):
    groups = defaultdict(Counter)
    for y, w, key in zip(ys, ws, cells, strict=True):
        if w:
            groups[key][y] += w
    h = u = tied = 0
    for g in groups.values():
        h += max(g.values())
        tied += int(len(g) > 1)
        u += max(sum(n*points(y, z)[2] for y, n in g.items()) for z in range(1 << names))
    return dict(hits=h, utility=u, cells=len(groups), ambiguous=tied)


def evaluate(tasks, known, groups, reasons, answers, submitted, controls):
    ys, names = targets(tasks, known)
    report = {}
    for part, weights in sample_weights(groups, reasons).items():
        totals, versus = {}, {}
        for i, goal in enumerate(OBJECTIVES):
            methods = ARMS if not i else COUNTS
            guesses = {k: [p[i] for p in submitted[k]] for k in methods}
            totals[goal] = {k: score(ys, line, weights) for k, line in guesses.items()}
            versus[goal] = {k: paired(ys, line, guesses["raw"], weights) for k, line in guesses.items()}
        upper = {k: ceiling(ys, weights, answers[k], names) for k in CONTEXTS}
        shuffle = [score(ys, v, weights) for v in zip(*controls, strict=True)]
        require(len(shuffle) == PERMUTATIONS, "all negative controls")
        random = {key: dict(total=sum(v[key] for v in shuffle),
                            ge_C=sum(v[key] >= totals["utility"]["C"][key] for v in shuffle))
                  for key in ("hits", "utility")}
        report[part] = dict(weight=sum(weights), totals=totals, ceiling=upper,
                            versus_raw=versus, permutation=random)
    group_delta = Counter()
    for g in set(groups):
        w = [int(k == g) for k in groups]
        diff = []
        for k in ("ur", "raw"):
            diff.append(score(ys, [x[0] for x in submitted[k]], w))
        for key in ("hits", "utility"):
            a, b = diff[0][key], diff[1][key]
            group_delta[key+("_win" if a>b else "_loss" if a<b else "_tie")] += 1
    return dict(parts=report, ur_groups=group_delta)
