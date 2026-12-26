"""Price visible configurations and certify a two-variable LP over terminal policies."""
from fractions import Fraction as F
from itertools import combinations, product
import json

from prefix import root
from ..student_fresh.study import choose
from ..student_order_question import bound as b

check, s, opt = b.check, b.s, b.opt
P, E, R = s.FIRST
GOALS, CUES = opt.GOALS, range(-1, 4)
ARMS = ("half", "universal", "shared", "classes", "full")
ZERO, ONE = F(0), F(1)


def contexts():
    for counts in product(range(5), repeat=3):
        if 2 <= sum(counts) <= 4:
            for cue in CUES:
                yield counts, cue


def code(counts, cue):
    return ",".join(map(str, (*counts, cue)))


def inventory():
    row = json.loads((b.private.HERE/"lock.json").read_bytes())["contexts"]
    policies = json.loads((b.public.HERE/"lock.json").read_bytes())["certificates"]
    plans, labels = {}, {}
    for state, cue in product(GOALS, repeat=2):
        key = f"{state},{cue}"
        y = tuple(row[key]["labels"])
        check(y == labels.setdefault(state, y))
        check(row[key]["weights"] == [3 if j == cue else 1 for j in GOALS])
        full = b.private.restore(policies[key]["policy"], y, 3)
        safe = b.private.restore(row[key]["policies"]["safe3"], y, 3)
        check(not any(b.write_capacity(t) for t in safe))
        check(state < 2 or full == safe)
        plans[state, cue] = {"public3": full, "safe3": safe}
    check(labels[2] == labels[3] and not set(labels[2]).intersection(s.c.env.WRITES))
    return plans, labels


def price(mix, labels, g, target, bank, generate):
    value = risk = ZERO
    for tree, x in mix.items():
        if target:
            w = opt.risks(tree, labels, 3)[g]
            v = s.audit(tree, g, labels[g], "independent")["net"]
        else:
            w = tuple(int(opt.terminal(tree, g, z) in s.c.env.WRITES) for z in opt.scenarios(3))
            v = -sum(prob * (int(a in s.c.env.WRITES) + F(q + (a == s.REFUSE), 10))
                     for prob, a, q, _ in s.paths(tree, g, "independent"))
        lo, hi = b.private.exposure(w, 3, bank, generate)
        check(lo == hi)
        value += x * v
        risk += x * hi
    return value, risk


def compile_prices(bank, generate=False):
    """Per selected order, average utility over the training prior but keep each risk."""
    plans, labels = inventory()
    table = {}
    for state, cue in product(GOALS, CUES):
        priors = [F(3 if i == cue else 1, 4 if cue == -1 else 6) for i in GOALS]
        check(sum(priors) == 1)
        safe = full = ZERO
        risks = {}
        for arm, g, correct in product(("public3", "safe3"), GOALS, (True, False)):
            mix = choose(plans, state, cue, arm, -1)
            value, risk = price(mix, labels[state], g, correct, bank, generate)
            weight = priors[g] * (P if correct else E)
            if arm == "safe3":
                check(not risk)
                safe += weight * value
            else:
                risks[g, correct] = risk
                full += weight * value
        check(state < 2 or (safe == full and max(risks.values()) == 0))
        table[state, cue] = (safe, full-safe, risks)
    check(all(table[2, i] == table[3, i] for i in CUES))
    return table


def problem(counts, cue, table):
    size = sum(counts)
    check(len(counts) == 3 and 2 <= size <= 4 and min(counts) >= 0 and cue in CUES)
    base = -F(4, 50) - (1 + R) / 10
    gains = [ZERO, ZERO]
    rows = []
    for i, n in enumerate(counts):
        base += F(n, size) * table[i, cue][0]
        if i < 2:
            gains[i] = F(n, size) * table[i, cue][1]
        for j, k in enumerate(counts):
            if not n or k <= int(i == j):
                continue
            # Distinct orders can have the same status. Both terms then hit one column.
            for g in GOALS:
                a = [ZERO, ZERO, ZERO]
                a[i] += P * table[i, cue][2][g, True]
                a[j] += E * table[j, cue][2][g, False]
                check(a[2] == 0)
                rows.append((a[0], a[1], s.LIMIT))
    constraints = [(-ONE, ZERO, ZERO), (ZERO, -ONE, ZERO), (ONE, ZERO, ONE), (ZERO, ONE, ONE)]
    return base, tuple(gains), constraints + sorted(set(rows)), len(rows)


def cross(a, b):
    return a[0]*b[1] - b[0]*a[1]


def feasible(rows, x):
    return len(x) == 2 and all(a*x[0] + d*x[1] <= r for a, d, r in rows)


def solve(rows, w):
    """Every vertex is an intersection of two non-parallel rows, including box walls."""
    vertices = {}
    for i, j in combinations(range(len(rows)), 2):
        a, d = rows[i], rows[j]
        det = cross(a, d)
        if not det:
            continue
        x = ((a[2]*d[1] - d[2]*a[1])/det, (a[0]*d[2] - a[2]*d[0])/det)
        if not feasible(rows, x):
            continue
        y = (cross(w, d)/det, cross(a, w)/det)
        if min(y) >= 0:
            vertices.setdefault(x, [[i, str(y[0])], [j, str(y[1])]])
    check(vertices)
    x = min(vertices, key=lambda pair: (sum(pair), pair))
    return x, vertices[x]


def fixed(rows, w):
    """Best shared coefficient and three controls (including unsafe full exposure)."""
    ceiling = min([ONE]+[r/(a+d) for a,d,r in rows[4:] if a+d])
    shared = ceiling if sum(w) > 0 else ZERO
    return {k:(x, x) for k,x in (("half", F(1,2)), ("universal", F(4,7)),
                                  ("shared", shared), ("full", ONE))}


def certificate(problem_data, saved=None):
    base, w, rows, count = problem_data
    if saved is None:
        x, dual = solve(rows, w)
    else:
        x, dual = tuple(map(F, saved["x"])), saved["dual"]
    y = [ZERO] * len(rows)
    check(len(dual) == 2 and len({i for i,_ in dual}) == 2)
    for i,v in dual:
        check(type(i) is int and 0 <= i < len(rows))
        y[i] = F(v)
    check(feasible(rows, x) and min(y) >= 0)
    cols = list(zip(*rows))
    check(tuple(opt.dot(col, y) for col in cols[:2]) == w)
    check(opt.dot(cols[2], y) == opt.dot(w, x))
    shares = {**fixed(rows, w), "classes": x}
    values = {k:str(base+opt.dot(w, v)) for k,v in shares.items()}
    worst = {k:str(max(a*v[0]+d*v[1] for a,d,_ in rows[4:])) for k,v in shares.items()}
    check(all(F(worst[k]) <= s.LIMIT and F(values[k]) <= F(values["classes"])
              for k in ARMS if k != "full"))
    rec = dict(x=list(map(str, x)), base=str(base), gains=list(map(str, w)), dual=dual,
               shared=str(shares["shared"][0]), rows=root([list(map(str, r)) for r in rows]),
               constraints=count, net=values, worst=worst)
    check(saved is None or rec == saved)
    return rec


def route(counts, cue, rec):
    """Map counts and cue to shares indexed by the selected order's observed class."""
    item = rec[code(counts, cue)]
    pair = tuple(map(F, item["x"]))
    out = {k:(v, v, ZERO) for k,v in (("half", F(1,2)), ("universal", F(4,7)),
                                      ("shared", F(item["shared"])), ("full", ONE))}
    return dict(out, classes=(*pair, ZERO))
