"""Integer action head in HIA Core v9 for a host-supplied legal candidate set.

See interfaces.md for the pinned Hepta interpreter and reconstruction steps.
No action is performed here. A nonnegative index is only a proposal.
"""
from functools import lru_cache

from hepta.hia_program import SCHEMA_V9, execute_program, verify_program


MAX_N, MAX_D, BOUND = 64, 32, 1 << 16
MAX_SCORE = MAX_D * BOUND * BOUND


def _typed(name, kind="i64"):
    return {"name": name, "type": kind}


def _function(name, params, ops, results):
    inputs = [_typed(p) for p in params]
    return {
        "name": name,
        "params": inputs,
        "returns": ["i64"] * len(results),
        "effects": ["trap"],
        "entry": "entry",
        "blocks": [
            {"id": "entry", "params": inputs, "ops": ops,
             "term": {"op": "ret", "values": results}}
        ],
    }


@lru_cache(maxsize=32)
def _compiled(n, d):
    """Cache shape-dependent Core only. execute_program still revalidates each call."""
    if not (1 <= n <= MAX_N and 1 <= d <= MAX_D):
        raise ValueError("Candidate shape outside the HIA action profile")

    ops = []

    def emit(op, *args, **attrs):
        name = f"v{len(ops)}"
        kind = "bool" if op.startswith(("compare.", "bool.")) else "i64"
        ops.append({"op": op, "args": list(args), "out": [_typed(name, kind)], "attrs": attrs})
        return name

    x = [f"x{j}" for j in range(d)]
    w = [f"w{j}" for j in range(d)]
    acc = emit("const", value=0)
    for feature, weight in zip(x, w):
        product = emit("int.mul.checked", feature, weight)
        acc = emit("int.add.checked", acc, product)
    dot = _function("dot", x + w, ops, [acc])

    ops = []
    rows = [[f"r{i}c{j}" for j in range(d)] for i in range(n)]
    scores = [emit("call", *row, *w, function="dot") for row in rows]
    reject = emit("const", value=-1)
    index = emit("const", value=0)
    best = scores[0]
    second = emit("const", value=-MAX_SCORE - 1)
    for i, score in enumerate(scores[1:], start=1):
        # Maintain the largest two values WITH multiplicities. A tie at
        # the maximum leaves second == best even if margin is zero.
        higher = emit("compare.gt", score, best)
        runner = emit("select", higher, best, score)
        second = emit("select", emit("compare.gt", runner, second), runner, second)
        best = emit("select", higher, score, best)
        index = emit("select", higher, emit("const", value=i), index)

    allow = emit("compare.ge", best, "minimum")
    if n > 1:
        unique = emit("compare.gt", best, second)
        gap = emit("int.sub.checked", best, second)
        separated = emit("compare.ge", gap, "margin")
        allow = emit("bool.and", allow, emit("bool.and", unique, separated))
    selected = emit("select", allow, index, reject)
    args = [name for row in rows for name in row] + w + ["minimum", "margin"]
    choose_fn = _function("choose", args, ops, [selected] + scores)
    return verify_program({
        "schema": SCHEMA_V9, "module": "hcsn_action", "exports": ["choose"],
        "functions": [dot, choose_fn],
    })


def _snapshot(seq, limit):
    if type(seq) not in (list, tuple) or not 1 <= len(seq) <= limit:
        raise ValueError("Expected a nonempty, bounded list or tuple")
    frozen = tuple(seq)
    if not 1 <= len(frozen) <= limit:
        raise ValueError("Input length changed outside the accepted range")
    return frozen


def choose_receipt(features, weights, minimum, margin):
    """Run the VM once and return its unmodified finite-execution observation."""
    weights = _snapshot(weights, MAX_D)
    rows = tuple(_snapshot(row, MAX_D) for row in _snapshot(features, MAX_N))
    if any(len(row) != len(weights) for row in rows):
        raise ValueError("All rows must have the same width as the weight vector")
    data = [x for row in rows for x in row] + list(weights)
    if any(type(x) is not int or abs(x) > BOUND for x in data):
        raise ValueError("Only signed integer inputs of magnitude <= 65536 are permitted")
    if type(minimum) is not int or type(margin) is not int:
        raise ValueError("Thresholds must be Python integers")
    # Saturation is exact for these comparisons, including very large integers.
    data.extend([max(-MAX_SCORE, min(minimum, MAX_SCORE + 1)),
                 max(0, min(margin, 2 * MAX_SCORE + 1))])
    return execute_program(_compiled(len(rows), len(weights)), "choose", data)


def choose(features, weights, minimum, margin):
    """Return (zero-based index or -1, integer dot products in candidate order).

    Input dimensions are 1..64 by 1..32. A unique maximum must meet minimum
    and exceed the runner-up by at least margin. A singleton ignores margin.
    The action mask and all device permissions remain the caller's responsibility.
    """
    values = choose_receipt(features, weights, minimum, margin)["values"]
    return values[0], values[1:]
