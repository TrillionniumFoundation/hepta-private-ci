"""Finite English-pair reference arithmetic. No I/O, model calls or Rust claims."""
import hashlib
import json
import math
import struct

Q24 = 1 << 24
Q32 = 1 << 32
HISTORIES = ((), (0,), (1,), (0, 1), (1, 0))
ACTIONS = ("EmitPair", "RefineLeft", "RefineRight", "Abstain")
LIMITS = {"encoder": 4, "task_reader": 2, "critic_reader": 24,
          "control": 12, "preference": 2}
WORK_LIMITS = {"head_attempts": 5952, "head_returns": 5952,
    "projection_multiplies": 9142272, "attention_pairs": 5952,
    "preference_attempts": 512, "preference_returns": 512,
    "preference_multiplies": 32768, "drift_clip_count": 1024,
    "P_projection_count": 1024, "control_multiplies": 49152,
    "control_returns": 1536, "critic_value_clips": 1536}


def need(value, rule):
    if not value:
        raise ValueError(rule)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def r(n, d=1):
    need(type(n) is int and type(d) is int and d > 0, "finite rational")
    g = math.gcd(n, d)
    return (n // g, d // g)


def add(a, b):
    return r(a[0] * b[1] + b[0] * a[1], a[1] * b[1])


def neg(a):
    return (-a[0], a[1])


def sub(a, b):
    return add(a, neg(b))


def mean(values):
    need(values, "positive conditional support")
    out = (0, 1)
    for value in values:
        out = add(out, value)
    return r(out[0], out[1] * len(values))


def greater(a, b):
    return a[0] * b[1] > b[0] * a[1]


def real(a):
    return a[0] / a[1]


def rnd(n, d):
    need(type(n) is int and type(d) is int and d > 0, "integer RNE input")
    a, rem = divmod(abs(n), d)
    if 2 * rem > d or (2 * rem == d and a & 1):
        a += 1
    return -a if n < 0 else a


def quantize(x, bits):
    need(math.isfinite(float(x)), "finite coefficient")
    n, d = float(x).as_integer_ratio()
    return rnd(n << bits, d)


def f64words(values):
    return [struct.pack("<d", float(x)).hex() for x in values]


def count(work, key, amount=1):
    need(type(amount) is int and amount >= 0, "nonnegative work increment")
    next_value = work.get(key, 0) + amount
    need(key not in WORK_LIMITS or next_value <= WORK_LIMITS[key],
         "fixed reference arithmetic cap:" + key)
    work[key] = next_value


def head(weights, bias, feature, work):
    """Execute all four original projection dot loops in this Python reference."""
    need(len(weights) == len(feature) == 384 and all(
        type(x) is int and abs(x) <= Q24 for x in feature), "full384 dyadic domain")
    need(all(type(w) is int and abs(w) <= Q24 for w in weights)
         and sum(map(abs, weights)) <= 3 * Q24 and abs(bias) <= Q24 // 8,
         "bounded exported head")
    count(work, "head_attempts")
    projection = []
    for kind in range(4):
        total = 0
        for j in range(384):
            count(work, "projection_multiplies")
            total += (0 if kind < 2 else weights[j]) * feature[j]
        projection.append(max(-8 * Q24, min(8 * Q24, rnd(total, Q24))))
    query, key, value, local = projection
    weight = Q24 + max(-Q24, min(Q24, rnd(query * key, Q24)))
    need(weight > 0, "single-row positive attention")
    relation = rnd(weight * value, weight)
    need((relation + local) % 2 == 0, "paired exact projection")
    score = max(-8 * Q24, min(8 * Q24, (relation + local) // 2 + bias))
    count(work, "attention_pairs")
    count(work, "head_returns")
    return score


def new_budget():
    return {"limit": dict(LIMITS), "used": {k: 0 for k in LIMITS},
            "held": {k: 0 for k in LIMITS}, "remaining": dict(LIMITS)}


def invariant(budget):
    need(set(budget) == {"limit", "used", "held", "remaining"}, "budget fields")
    for k, limit in LIMITS.items():
        need(budget["limit"][k] == limit and all(
            type(budget[a][k]) is int and budget[a][k] >= 0
            for a in ("used", "held", "remaining"))
            and sum(budget[a][k] for a in ("used", "held", "remaining")) == limit,
            "exact shared reference conservation")


def reserve(budget, costs):
    invariant(budget)
    need(set(costs) <= set(LIMITS) and all(
        type(n) is int and n > 0 and n <= budget["remaining"][k]
        for k, n in costs.items()), "whole positive reservation")
    for k, n in costs.items():
        budget["held"][k] += n
        budget["remaining"][k] -= n
    invariant(budget)


def settle(budget, costs):
    invariant(budget)
    need(all(n <= budget["held"][k] for k, n in costs.items()), "held before settlement")
    for k, n in costs.items():
        budget["held"][k] -= n
        budget["used"][k] += n
    invariant(budget)


def legal(history):
    need(history in HISTORIES, "finite observable history")
    return [True, 0 not in history, 1 not in history, True]


def controls(history, preference, budget, decisions, paid=(0, 0), outputs=(0, 0)):
    invariant(budget)
    need(history in HISTORIES and len(preference) == 2
         and all(type(p) is int and abs(p) <= Q32 for p in preference)
         and type(decisions) is int and 0 <= decisions <= 3, "current control domain")
    bit = lambda b: Q24 if b else 0
    u, h, rem = budget["used"], budget["held"], budget["remaining"]
    out = [Q24, rnd(preference[0], 256), rnd(preference[1], 256),
           bit(0 in history), bit(1 in history), bit(history == (0, 1)),
           bit(history == (1, 0)), bit(bool(history) and history[-1] == 0),
           bit(bool(history) and history[-1] == 1), bit(outputs[0]), bit(outputs[1]),
           bit(paid[0]), bit(paid[1]), rnd(len(history) * Q24, 2),
           rnd(decisions * Q24, 3), rnd(len(history) * Q24, 4)]
    for k, denominator in (("encoder", 4), ("task_reader", 2), ("critic_reader", 24)):
        out += [rnd(rem[k] * Q24, denominator), rnd(u[k] * Q24, denominator),
                rnd(h[k] * Q24, denominator)]
    out += [bit(v) for v in legal(history)] + [0, 0, 0]
    need(len(out) == 32 and all(abs(x) <= Q24 for x in out), "complete32 controls")
    return out


def nominal_budget(history, decisions=None):
    need(history in HISTORIES, "nominal fixed history")
    b = new_budget()
    n = len(history) if decisions is None else decisions
    costs = [{"encoder": 2 + len(history)}]
    if history:
        costs.append({"preference": len(history)})
    if n:
        costs.append({"critic_reader": 8 * n, "control": 4 * n})
    for cost in costs:
        reserve(b, cost)
        settle(b, cost)
    return b


def terminal_utility(errors, counters):
    """Immutable reference J; it does not overwrite a production objective."""
    need(len(errors) == 2 and all(x in (0, 1) for x in errors), "two outcome indicators")
    cost = r(sum(errors))
    for key, denominator in (("encoder", 32), ("task_reader", 1024),
                             ("decisions", 4096), ("preference", 4096)):
        need(type(counters[key]) is int and counters[key] >= 0, "exact abstract costs")
        cost = add(cost, r(counters[key], denominator))
    return neg(cost)

