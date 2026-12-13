"""Specialize seven roles to HIA v8. The Python lambdas only generate or check code."""
import hashlib
import importlib.util
import json
from pathlib import Path

CLOCKS = (1, 2, 3, 4, 6, 7, 12, 24, 48, 52)
BIT, T, AGE, CREDIT = (0, 1), (0, 480), (0, 32), (0, 6_000_000)
ROLES = {
    "perceive": "PerceptionEncoding",
    "phase": "MemoryAssociation",
    "contextual": "MemoryAssociation",
    "predict": "PredictionSimulation",
    "leader": "DecisionCoordination",
    "baseline": "DecisionCoordination",
    "author": "DecisionCoordination",
    "vote": "ActionGeneration",
    "propose": "ActionGeneration",
    "guard": "VerificationMetacognition",
    "settle": "VerificationMetacognition",
    "update": "LearningDevelopment",
    "reward": "LearningDevelopment",
    "inherit": "LearningDevelopment",
}


def add(ar, *values):
    value, *rest = values
    for x in rest:
        value = ar("add", value, x)
    return value


def perceive(c, s, a, land, *bits):
    count = add(a, *bits[:6])
    majority = s(c("gt", count, 3), 1, s(c("eq", count, 3), bits[5], 0))
    return add(a, a("mul", bits[6], 2), majority)


def first_max(c, s, a, land, *scores):
    value, position = scores[0], 0
    for i, score in enumerate(scores[1:], 1):
        better = c("gt", score, value)
        position = s(better, i, position)
        value = s(better, score, value)
    return position


def read(c, s, a, land, position, *values):
    result = values[0]
    for i, value in enumerate(values[1:], 1):
        result = s(c("eq", position, i), value, result)
    return result


def advance(c, s, a, land, total, local, recent, expired, vote, label):
    hit = s(c("eq", vote, label), 1, 0)
    last = a("sub", add(a, recent, hit), expired)
    updated = add(a, add(a, total, hit), a("mul", add(a, local, hit), 1024),
                  a("mul", last, 1024**2), a("mul", hit, 1024**3))
    valid = land(c("le", expired, recent), c("le", last, 32))
    return s(valid, updated, -1)


def specs(k):
    k.kernels.clear()
    port = k.port
    port("perceive", {f"b{i}": BIT for i in range(7)}, False, perceive,
         lambda *b: b[-1] * 2 + int(sum(b[:6]) + b[5] >= 4))
    port("phase", dict(encoded=(1, 2047), label=BIT), False,
         lambda c, s, a, l, p, y: add(a, p, s(c("eq", y, 1), 1, -1)),
         lambda p, y: p + 2 * y - 1)
    port("contextual", dict(total=T, local=T), False,
         lambda c, s, a, l, u, v: add(a, u, a("mul", 2, v)),
         lambda u, v: u + 2 * v)
    port("predict", dict(encoded=(0, 2048), majority=BIT), False,
         lambda c, s, a, l, p, b: s(c("gt", p, 1024), 1, s(c("eq", p, 1024), b, 0)),
         lambda p, b: b if p == 1024 else int(p > 1024))
    for name, length, span in [("leader", 16, (0, 1440)), ("baseline", 6, T), ("author", 4, CREDIT)]:
        port(name, {f"x{i}": span for i in range(length)}, False, first_max,
             lambda *xs: xs.index(max(xs)))
    for name, length in [("vote", 16), ("propose", 4)]:
        port(name, dict(idx=(0, length - 1), **{f"x{i}": BIT for i in range(length)}),
             False, read, lambda i, *xs: xs[i])
    port("guard", dict(balance=(0, 481), candidate=BIT, fallback=BIT), False,
         lambda c, s, a, l, b, d, r: s(c("gt", b, 0), d, r),
         lambda b, d, r: d if b else r)
    port("settle", dict(balance=(0, 480), actual=BIT, fallback=BIT, label=BIT), False,
         lambda c, s, a, l, b, d, r, y: add(a, b, s(c("eq", d, y), 1, 0),
                                              s(c("eq", r, y), -1, 0)),
         lambda b, d, r, y: b + int(d == y) - int(r == y))
    port("update", dict(total=(0, 479), local=(0, 479), recent=AGE, expired=BIT,
                        vote=BIT, label=BIT), False, advance,
         lambda t, u, w, e, x, y: -1 if e > w or w + (x == y) - e > 32 else
         (t + (x == y)) + ((u + (x == y)) << 10) + ((w + (x == y) - e) << 20) + ((x == y) << 30))
    port("reward", dict(hits=(0, 479), choice=BIT, label=BIT), False,
         lambda c, s, a, l, h, x, y: add(a, h, s(c("eq", x, y), 1, 0)),
         lambda h, x, y: h + (x == y))
    # The divisor is never zero even after the emitter maps invalid arguments to zero.
    port("inherit", dict(past=(0, 5_000_000), hits=T, length_minus_one=(0, 479)), True,
         lambda c, s, a, l, p, h, m: s(c("le", h, add(a, m, 1)),
                                        add(a, p, a("div", a("mul", h, 1_000_000), add(a, m, 1))), -1),
         lambda p, h, m: p + h * 1_000_000 // (m + 1) if h <= m + 1 else -1)
    assert set(k.kernels) == set(ROLES)


def build(hia, tmp, out):
    path = hia / "kernel.py"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        "17429e36a2ee4b43a617f55054ea5e1664e72113bda6f1e656f1c6f33662d426")
    spec = importlib.util.spec_from_file_location("kernel", path)
    k = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(k)
    specs(k)
    functions = k.build(tmp, out)
    return functions
