"""Compile and independently test a product on the ready-state subequation.

All parameters are direct integer assignments. Inference never multiplies two
input coordinates. The reference product is evaluated only for the tests.
"""
import argparse
import copy
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = 1 << 24
FILE = HERE / "READY_WEIGHTS.json"
RESULTS = HERE / "READY_RESULTS.json"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()


def compile_weights():
    d = Q // 4
    parent = {
        "drive": [[d, d, 0], [-d, -d, 0], [d, -d, 0], [-d, d, 0]],
        "drive_bias": [2*d] * 4,
        "combine": [[2*d, 2*d, 0, 0], [0, 0, 2*d, 2*d]],
        "combine_bias": [-2*d, -2*d],
        "readout": [-4*Q, 4*Q],
    }
    edits = []
    for i, row in enumerate(parent["drive"]):
        edits.extend([[i, 1, row[1], 0], [i, 2, 0, row[1]]])
    return {
        "unit": Q, "input_order": ["x", "y", "z"], "initial_ready": Q,
        "parent": parent, "drive_edit_row_col_old_new": edits,
    }


def apply(net, edits, reverse=False):
    out = copy.deepcopy(net)
    for i, j, old, new in edits:
        if reverse:
            old, new = new, old
        check(out["drive"][i][j] == old, "wrong patch parent")
        out["drive"][i][j] = new
    return out


def dot(row, xs):
    check(len(row) == len(xs), "bad input width")
    return sum(w*x for w, x in zip(row, xs))


def stationary(net, xs):
    """Unquantized steady solution using exact rationals."""
    for layer in ("drive", "combine"):
        out = []
        for row, bias in zip(net[layer], net[layer + "_bias"]):
            h = Fraction(dot(row, xs) + bias, Q)
            check(0 <= h <= 1, "stationary drive range")
            out.append(1 / (1 + 2*h))
        xs = out
    return Fraction(dot(net["readout"], xs), Q)


@lru_cache(None)
def event(h, time, precision):
    """One constant drive segment from a(0)=1, integer input and output."""
    check(0 <= h <= Q, "event drive range")
    denom = Q + 2*h
    if time is None:
        return (Q*Q + denom//2) // denom
    with localcontext() as ctx:
        ctx.prec = precision
        rate = Decimal(denom) / (2*Q)
        steady = Decimal(Q) / denom
        a = steady + (1-steady) * (-rate*time).exp()
        return int((a*Q).to_integral_value(rounding=ROUND_HALF_UP))


def forward(net, xs, time=None, precision=50):
    check(all(type(x) is int and abs(x) <= Q for x in xs), "bad Q24 input")
    for layer in ("drive", "combine"):
        out = []
        for row, bias in zip(net[layer], net[layer + "_bias"]):
            h = (dot(row, xs) + Q//2) // Q + bias
            out.append(event(max(0, min(h, Q)), time, precision))
        xs = out
    return (dot(net["readout"], xs) + Q//2) // Q


def grid(n):
    return range(-Q, Q+1, Q//n)


def measure(data):
    check(data == compile_weights(), "weight mismatch")
    parent = data["parent"]
    patch = data["drive_edit_row_col_old_new"]
    child = apply(parent, patch)
    check(apply(child, patch, reverse=True) == parent, "patch rollback")
    check(child["readout"] == parent["readout"], "readout changed")
    check(len(patch) == 8, "hidden edit size")
    try:
        apply(child, patch)
    except ValueError:
        pass
    else:
        raise ValueError("incorrect parent accepted")
    exact = 0
    for x in grid(16):
        for y in grid(16):
            args = (Fraction(x, Q), Fraction(y, Q), Fraction(-y, Q))
            check(stationary(parent, args) == args[0]*args[1], "rational parent")
            check(stationary(child, args) == args[0]*args[2], "rational child")
            exact += 1
    trials = []
    for t in (0, 1, 2, 4, 8, 16, 32, 64, None):
        worst = wrong = total = 0
        for x in grid(32):
            for y in grid(32):
                args = (x, y, 0)
                pred = forward(parent, args, t)
                if t is not None:
                    check(pred == forward(parent, args, t, 80), "precision discrepancy")
                check((x*y) % Q == 0, "test grid")
                err = abs(pred - x*y//Q)
                worst = max(worst, err)
                wrong += int(err != 0)
                total += 1
        with localcontext() as ctx:
            ctx.prec = 50
            decay = Decimal(0) if t is None else (-Decimal(t)/2).exp()
            bound = Decimal(22)/3 * decay + Decimal(20)/Q
            check(Decimal(worst)/Q <= bound, "error bound exceeded")
        trials.append({"hold_each": "steady" if t is None else t,
                       "points": total, "nonzero_error": wrong, "max_error_units": worst,
                       "max_abs_error": worst/Q, "upper_bound": str(+bound)})
    cuts = {}
    for layer in ("drive", "combine"):
        n = copy.deepcopy(parent)
        n[layer] = [[0]*len(row) for row in n[layer]]
        n[layer+"_bias"] = [0]*len(n[layer+"_bias"])
        cuts[layer] = n
    changed = stale = anchored = checked = worst = 0
    for x in grid(8):
        for y in grid(8):
            for z in grid(8):
                args = (x, y, z)
                old, new = forward(parent, args), forward(child, args)
                check(new == forward(parent, (x, z, y)), "child channel equivariance")
                changed += int(old != new)
                if x == 0 or y == z:
                    check(old == new, "anchor drift")
                    anchored += 1
                else:
                    stale += int(old == new)
                worst = max(worst, abs(old-x*y//Q), abs(new-x*z//Q))
                for cut in cuts.values():
                    check(forward(cut, args) == 0, "ablation did not eliminate response")
                checked += 1
    check(worst <= 20 and changed > 0 and stale == 0, "child accuracy")
    return {
        "weights_sha256": hashlib.sha256(encode(data)).hexdigest(),
        "scale": Q, "hidden_changes": len(patch),
        "rational_parent_child_pairs": exact, "parent_grid": trials,
        "edit_grid": {"triples": checked, "anchors_exact": anchored, "changed": changed,
                      "unresponsive_nonanchors": stale, "max_error_units": worst,
                      "ablated_layers_zero_output": sorted(cuts)},
        "patch_replay_rejected": True, "rollback_exact": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-dir", type=Path, help="create a fresh directory with both outputs")
    args = parser.parse_args()
    if args.new_dir is None:
        data = json.loads(FILE.read_text())
        check(FILE.read_bytes() == encode(data), "noncanonical weights")
        results = measure(data)
        check(RESULTS.read_bytes() == encode(results), "results differ")
        print("Verified exact weights, stationary identities, Q24, finite holds and channel edit.")
    else:
        args.new_dir.mkdir(exist_ok=False)
        data = compile_weights()
        results = measure(data)
        (args.new_dir / FILE.name).write_bytes(encode(data))
        (args.new_dir / RESULTS.name).write_bytes(encode(results))


if __name__ == "__main__":
    main()
