"""Check immutable numerical references without rounding any policy or decision data."""
from hashlib import sha256
import json
import math
from pathlib import Path

from massive_panel import body, require


PINS = {
    "curvature": "6c74b900a003df8e864b8724202e105d1ade8589082e7d1e25534d639d992329",
    "match": "2c470ec020b44f42744cf832e7c401ff2fe70b31f8e9423317e28d3729e3745f",
}
GRADIENT = {"L", "mu", "rate", "contraction", "first_error", "initial", "previous", "final"}


def reference(name):
    raw = Path(__file__).with_name(f"massive_{name}.json").read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], "frozen reference")
    return raw


def diagnostic(name, path):
    if name == "match":
        return len(path) == 2 and path[0] == "gradient" and path[1] in GRADIENT
    if name == "curvature" and len(path) == 4:
        return path[0] in ("errors", "bounds")
    return False


def check(name, record, *, exact=False):
    """All decisions, counts, references, payloads, timing and method choices stay exact."""
    raw = reference(name)
    observed = body(record) + b"\n"
    require(not exact or raw == observed, "byte replay mismatch")
    maximum = {}
    counts = {}
    visited = 0

    def visit(x, y, path):
        nonlocal visited
        require(type(x) is type(y), f"type {path}")
        if type(x) is dict:
            require(x.keys() == y.keys(), f"fields {path}")
            for key, item in x.items():
                visit(item, y[key], (*path, key))
        elif type(x) is list:
            require(len(x) == len(y), f"length {path}")
            for i, (a, b) in enumerate(zip(x, y, strict=True)):
                visit(a, b, (*path, i))
        else:
            visited += 1
            if not diagnostic(name, path):
                require(body(x) == body(y), f"exact field {path}")
                return
            require(type(x) is float and math.isfinite(x) and x >= 0, f"diagnostic {path}")
            # The archived matrices have dimension 64. A fixed binary64 budget is
            # used only for numerical diagnostics, never to decide any acceptance.
            delta = abs(x - y)
            require(delta <= 64 * math.ulp(max(1.0, abs(y))), f"drift {path}")
            if delta:
                counts[path[0]] = counts.get(path[0], 0) + 1
                maximum[path[0]] = max(maximum.get(path[0], 0.0), delta)

    result = json.loads(observed)
    visit(result, json.loads(raw), ())
    if name == "match":
        grad = result["gradient"]
        require(grad["previous"] > 1e-8 >= grad["final"], "stopping threshold")
        require(grad["L"] >= grad["mu"] > 0 and grad["contraction"] < 1, "spectrum")
    else:
        for mask, row in result["bounds"].items():
            for i, label in enumerate(("quantized", "unrounded")):
                error, tight, loose = row[label]
                require(error == result["errors"]["8"][mask][i], "repeated norm")
                require(error <= tight + 1e-11 and tight <= loose + 1e-11, "bound ordering")
    return dict(byte_equal=observed == raw, reference=PINS[name],
                observed=sha256(observed).hexdigest(), scalars=visited,
                changes=counts, maximum_absolute_error=maximum)


def reproduce():
    from massive_curvature import study
    from massive_match import evaluate

    folder = Path(__file__).parent
    clock = json.loads((folder / "massive_match_clock.json").read_bytes())
    match, pairs, _ = evaluate(clock)
    paired = body(pairs) + b"\n"
    require(paired == (folder / "massive_match_pairs.json").read_bytes(), "pair bytes")
    return dict(match=check("match", match), curvature=check("curvature", study()),
                pair_bytes=len(paired), pair_sha256=sha256(paired).hexdigest())


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2, sort_keys=True))
