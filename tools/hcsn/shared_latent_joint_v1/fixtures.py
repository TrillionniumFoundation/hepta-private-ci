"""Authored finite fixtures, never empirical labels or native replay."""
from jet import F, Jet, square_pair
from law import Law, ten_head

DIMENSION = 3


def constants(values):
    return tuple(Jet.const(v, DIMENSION) for v in values)


def bernoulli(success):
    return constants((1 - F(success), F(success)))


def correlated(anti=False, count=2):
    branches = []
    for h in range(2):
        rows = []
        for m in range(count):
            flipped = (anti and m == 1) or (count == 8 and m % 2 == 1)
            success = F(1, 4) if (h == 0) != flipped else F(3, 4)
            rows.append(bernoulli(success))
        branches.append(tuple(rows))
    return tuple(branches)


def make_case(spec, cut=None):
    if cut not in (None, "encoder", "policy", "cost"):
        raise ValueError("unknown fixed derivative negative control")
    theta = tuple(Jet.variable(v, i, DIMENSION)
                  for i, v in enumerate(spec["theta"]))
    t0, t1, t2 = theta
    x = F(spec["x"])
    ident = spec["id"]
    z = Jet.const(0, DIMENSION)
    context = {"theta": theta, "input": x}
    raw = ()
    full = ident.startswith(("C06_", "C07_"))
    if ident.startswith("C01_"):
        law = Law(constants((1,)), ((bernoulli(F(1, 4)), bernoulli(F(3, 5))),))
    elif ident.startswith("C02_"):
        law = Law(constants((F(1, 2), F(1, 2))), correlated())
    elif ident.startswith("C03_"):
        law = Law(constants((F(1, 2), F(1, 2))), correlated(anti=True))
    elif ident.startswith(("C04_", "C08_")):
        raw = (1 + t0, 1 - t0)
        law = Law(square_pair(*raw), correlated(count=spec["M"]))
    elif ident.startswith("C05_"):
        rows = []
        for h in range(2):
            first = square_pair(1 + t0 + F(h, 2), 1 - t0 - F(h, 4))
            second = square_pair(1 + t1 - F(h, 3), 2 - t1 + F(h, 5))
            rows.append((first, second))
        law = Law(constants((F(1, 3), F(2, 3))), tuple(rows))
    elif full:
        z0 = t0 + t1 * t2 + x / 4
        z1 = t1 + t0**2 - x * t2 / 4
        if cut == "encoder":
            z0, z1 = z0.detached(), z1.detached()
        action = t2 + z0 * z1 / 4 + t0 * z1 / 8
        if cut == "policy":
            action = action.detached()
        raw = tuple(F(j - 4, 10) + F(j % 3 + 1, 8) * z0
                    + F((-1)**j, 9) * z1 + F(j % 2 + 1, 12) * action
                    + F(j % 4 - 1, 16) * t0 * z1
                    + F(j % 5 - 2, 20) * z0 * action
                    + F(j + 1, 40) * t1 for j in range(10))
        law = ten_head(raw)
        context.update({"encoder": (z0, z1), "action": action})
    else:
        raise ValueError("case outside frozen menu")
    if (law.K, law.M) != (spec["K"], spec["M"]):
        raise ValueError("frozen case shape mismatch")
    if full:
        qualities = (
            tuple(-F(1 + y, 4) + z0 / 16 + t1 * action * y / 32
                  for y in range(2)),
            tuple(-F(2 - y, 5) + z1 / 20 + t0 * action * y / 40
                  for y in range(2)))
        b0 = F(1, 2) + t0 / 16 + z1 / 32
        weights = (b0, 1 - b0)
        cost = (t0**2 + action**2 + z0**2 / 2) / 32
    else:
        qualities = tuple(constants((0, -1)) for _ in range(law.M))
        weights = constants((F(1, law.M),) * law.M)
        cost = z
    if cut == "cost":
        cost = cost.detached()
    if sum(weights, z) != Jet.const(1, DIMENSION) or any(b.v < 0 for b in weights):
        raise ValueError("portfolio simplex at the evaluated point")
    outcomes = tuple(law.outcomes())
    portfolio = tuple(sum((weights[m] * qualities[m][y[m]]
                           for m in range(law.M)), z) for y in outcomes)
    payoffs = tuple(u - F(y[0] * y[1], 32)
                    + t0 * t1 * F(y[0] * y[1], 64) if full else u
                    for u, y in zip(portfolio, outcomes))
    return {"id": ident, "law": law, "outcomes": outcomes, "raw": raw,
            "qualities": qualities, "weights": weights, "portfolio": portfolio,
            "payoffs": payoffs, "cost": cost, "context": context, "cut": cut}
