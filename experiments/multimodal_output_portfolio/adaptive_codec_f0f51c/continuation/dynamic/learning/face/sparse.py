"""Lower bound the loss of every two-ticket lottery without enumerating policy pairs."""

import base64
import hashlib
import itertools
import json
import math
import sys
import zlib
from fractions import Fraction as R
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
W = D.parents[1]
sys.path[:0] = list(
    map(str, [D, HERE.parent, D / "frontier", W / "recourse", W / "blend", W])
)
import allocation as a
import reservation as pr


def load():
    record = json.loads((HERE / "witness_v1.json").read_text())
    table = record["table"]
    raw = zlib.decompress(base64.b64decode(table["aggregate"], validate=True))
    if hashlib.sha256(raw).hexdigest() != table["sha256"] or record["shape"] != [
        4,
        3,
        99,
    ]:
        raise ValueError("moment digest")
    q = np.frombuffer(raw, dtype="<f8").reshape(record["shape"])
    return pr.Market(
        {k: q[:, a.mode_index(k)] for k in pr.MODES}, record["mass"], a.RATES
    )


def split(z, g):
    return [tuple(i for i in z if int(bool(i & g)) == b) for b in (0, 1)]


def shapes():
    allz = tuple(range(4))
    yield [(allz, (), 0, 64, 0)]
    for g in (1, 2):
        h = 3 - g
        for bit in (0, 1):
            first = split(allz, g) if bit else [allz]
            for decisions in itertools.product((-1, 0, 1), repeat=len(first)):
                leaves = [(allz, (), g, 8, 0)]
                for z, u in zip(first, decisions, strict=True):
                    if u < 0:
                        leaves.append((z, (g,), 0, 56, bit))
                        continue
                    leaves.append((z, (g,), h, 7, bit))
                    for v in split(z, h) if u else [z]:
                        leaves.append((v, (g, h), 0, 49, bit + u))
                yield leaves


def all_tight(m, weights, q, mu, nu):
    scale = math.lcm(*(v.denominator for v in q))
    marginal = [
        w * (scale - 2 * int(v * scale)) for w, v in zip(m.weights, q, strict=True)
    ]
    denominator = m.mass * scale * m.den * 64
    unit = m.den * 64
    face = set()
    slack = set()
    ways = 0
    patterns = 0
    for mode, leaves in itertools.product(pr.MODES, shapes()):
        patterns += 1
        top = fees = 0
        support = []
        runner = []
        cap = max(pr.reserve(mode, p) for _, p, _, _, _ in leaves)
        count = [0] * 4
        for rows, path, failed, prob, bits in leaves:
            for z in rows:
                count[z] += prob
                fees += prob * bits * m.weights[z] * scale * m.fee
            options = {}
            for j, entry in enumerate(pr.MENU):
                if entry.path != path or entry.cost + 2 * failed > 8:
                    continue
                v = tuple(
                    prob * m.pay[mode][failed][z][j] if z in rows else 0
                    for z in range(4)
                )
                score = sum(x * y for x, y in zip(v, marginal, strict=True))
                options.setdefault(score, set()).add(v)
            ranks = sorted(options, reverse=True)
            top += ranks[0]
            support.append(options[ranks[0]])
            if len(ranks) > 1:
                runner.append(ranks[0] - ranks[1])
        if count != [64] * 4:
            raise ArithmeticError("not a law")
        delta = nu + mu * cap - R(top - fees, denominator)
        if delta < 0:
            raise ArithmeticError("improving plan found")
        if delta:
            slack.add(delta)
            continue
        if runner:
            slack.add(R(min(runner), denominator))
        for picks in itertools.product(*support):
            pay = tuple(R(sum(x), unit) for x in zip(*picks, strict=True))
            if (
                sum(
                    w * (1 - 2 * t) * v for w, t, v in zip(weights, q, pay, strict=True)
                )
                - R(fees, denominator)
                != nu + mu * cap
            ):
                raise ArithmeticError("binding")
            face.add((*pay, R(cap)))
            ways += 1
    if patterns != 100 or min(slack) <= 0:
        raise ArithmeticError("incomplete separation")
    return sorted(face), min(slack), ways


def pair(x, y, w):
    def inner(c, d):
        return sum(s * t * v for s, t, v in zip(c, d, w, strict=True))

    d = [b - a for a, b in zip(x, y, strict=True)]
    t = max(R(0), min(R(1), -inner(x, d) / inner(d, d))) if inner(d, d) else R(0)
    z = [b + t * c for b, c in zip(x, d, strict=True)]
    return inner(z, z), t


def at_most_two(w, mu, slack, face, displacements):
    # Either at least 1/100 lies off the face or one tight ticket carries more than 99/100.
    width = max(pr.CAPS) - min(pr.CAPS)
    nearest = min(abs(row[-1] - a.LIMIT) for row in face)
    epsilon = R(1, 100)
    if nearest <= width * epsilon:
        raise ValueError("use the more general metric bound")
    outside = min(epsilon * slack, mu * (nearest - width * epsilon))
    candidates = []
    for i, j in itertools.combinations_with_replacement(range(len(face)), 2):
        x, y = displacements[i], displacements[j]
        d = [b - c for b, c in zip(y, x, strict=True)]
        lo, hi = R(0), R(1)
        if d[-1] > 0:
            hi = min(hi, -x[-1] / d[-1])
        elif d[-1] < 0:
            lo = max(lo, -x[-1] / d[-1])
        elif x[-1] > 0:
            continue
        if hi < lo:
            continue
        constant = sum(w[z] * x[z] ** 2 for z in pr.STATES) - mu * x[-1]
        linear = 2 * sum(w[z] * x[z] * d[z] for z in pr.STATES) - mu * d[-1]
        square = sum(w[z] * d[z] ** 2 for z in pr.STATES)
        trials = [lo, hi]
        if square:
            trials.append(max(lo, min(hi, -linear / (2 * square))))
        for t in trials:
            candidates.append((constant + t * (linear + t * square), i, j, t))
    loss, i, j, fraction = min(candidates)
    if not 0 < loss < outside:
        raise ArithmeticError("cannot exclude inactive pairs")
    return {
        "off_face_bound": str(outside),
        "tickets": [i, j],
        "second_weight": str(fraction),
        "loss": str(loss),
        "value": float(loss),
    }


def bound(m):
    support, h, mu, deploy = a.optimum(m)
    if mu <= 0:
        raise ValueError("requires priced capacity")
    w = [R(i, m.mass) for i in m.weights]
    q = [
        sum(t * m.features(p, 1)[0][z] for p, t in support) / (m.den * 64)
        for z in range(4)
    ]
    nu = h - a.LIMIT * mu - sum(x * y * y for x, y in zip(w, q, strict=True))
    face, slack, ways = all_tight(m, w, q, mu, nu)
    metric = [*w, mu / R(a.LIMIT - 17)]
    center = [*q, R(a.LIMIT)]
    displacement = [
        tuple(x - y for x, y in zip(row, center, strict=True)) for row in face
    ]
    closest = min(
        (*pair(displacement[i], displacement[j], metric), i, j)
        for i, j in itertools.combinations_with_replacement(range(len(face)), 2)
    )
    squared = closest[0]
    # All q coordinates live within an interval shorter than one, all costs within 82.
    diameter = 1 + metric[-1] * 82**2
    threshold = R(math.isqrt(int((1 << 160) * squared / (4 * diameter))), 1 << 80)
    if not 0 < threshold < 1 or 4 * threshold**2 * diameter > squared:
        raise ArithmeticError("two tickets can match or distance too small")
    loss = min(squared / 4, slack * threshold)
    gap = h - a.freeze.evaluate(m, "joint", deploy["policy"], 1, a.LIMIT)
    if not (0 <= gap < loss):
        raise ArithmeticError("insufficient separation")

    def entry(x):
        return {"rational": str(x), "value": float(x)}

    return {
        "best_two": at_most_two(w, mu, slack, face, displacement),
        "patterns": 100,
        "tight_combinations": ways,
        "face": [list(map(str, v)) for v in face],
        "active": [[p, str(k)] for p, k in support],
        "objective": entry(h),
        "mu": entry(mu),
        "nu": entry(nu),
        "min_inactive_slack": entry(slack),
        "distance_squared": entry(squared),
        "pair": list(closest[2:]),
        "interpolation": entry(closest[1]),
        "fraction": entry(threshold),
        "diameter_squared_bound": entry(diameter),
        "two_plan_loss_lower": entry(loss),
        "deployment_loss": entry(gap),
        "strict_separation": gap < loss,
    }


def verify():
    m = load()
    record = json.loads((HERE / "witness_v1.json").read_text())
    if (
        hashlib.sha256((HERE / "witness.py").read_bytes()).hexdigest()
        != record["source"]
    ):
        raise ValueError("capture script changed")
    path = HERE.parent / "selections_v1.json"
    if path.exists():
        spec = json.loads(path.read_text())["models"][record["model"]]
        if (
            record["record"] != spec["fit"]["record"]
            or record["stamps"] != spec["materials"]
        ):
            raise ValueError("wrong generator")
        shipped = a.optimum(m)[3]
        if json.loads(json.dumps(shipped)) != spec["choice"]["roots"][record["root"]]:
            raise ArithmeticError("not the same portfolio")
    data = bound(m)
    saved = HERE / "three_v1.json"
    if saved.exists():
        if json.loads(saved.read_text()) != json.loads(json.dumps(data)):
            raise ValueError("certificate mismatch")
    else:
        with saved.open("x") as f:
            print(json.dumps(data, sort_keys=True, indent=2), file=f)
    print(
        "fraction, loss with at most two tickets, deployed loss",
        data["best_two"]["second_weight"],
        data["best_two"]["value"],
        data["deployment_loss"]["value"],
    )


if __name__ == "__main__":
    verify()
