"""A finite-domain certificate for two directly written ready-state product gates."""
import argparse
from functools import lru_cache
from fractions import Fraction
from pathlib import Path
import numpy as np

from circuit import (
    Q, HERE, canonical, check, compile_circuit, digest, load, quantize,
    reference, route, rounded, rp, scores,
)
from gain import hidden

TIMES = (1, 2, 3, 4, 6, 8)
SCALES = ((8, 4), (8, 6, 4), (8, 6, 5, 4))  # measured in eighths
CHOICE = (4, (8, 4))
DEN = 2500*Q**2


def nearest(num, den):
    check(den > 0, "denominator")
    return (2*num+den)//(2*den)


def taylor(num, den, order):
    """Exact rational sum through term order for exp(-num/den), via Horner."""
    a, b = 1, 1
    for k in range(order, 0, -1):
        factor = den*k
        a, b = factor*b - num*a, factor*b
    return a, b


@lru_cache(None)
def certified_state(h, hold):
    """Bound the real exponential by adjacent Taylor partial sums."""
    check(0 <= h <= Q and hold in TIMES, "unexpected state")
    d = Q+2*h
    def quant(order):
        n, m = taylor(hold*d, 2*Q, order)
        return nearest(Q*(Q*m+2*h*n), d*m)
    lo, hi = quant(81), quant(80)
    check(lo == hi and 0 <= lo <= Q, "unresolved rounding")
    return lo


def certified_hidden(q, net, hold):
    states = q
    for layer in ("drive", "combine"):
        weights = np.asarray(net[layer], dtype=np.int64)
        bias = np.asarray(net[layer+"_bias"], dtype=np.int64)
        h = np.clip((states @ weights.T+Q//2)//Q+bias, 0, Q)
        values, idx = np.unique(h, return_inverse=True)
        out = [certified_state(int(v), hold) for v in values]
        states = np.asarray(out, dtype=np.int64)[idx].reshape(h.shape)
    return states


def solve(a, b):
    """Tiny exact calibration system with deterministic rational elimination."""
    rows = [[Fraction(int(x)) for x in row] + [Fraction(int(rhs))] for row, rhs in zip(a, b)]
    for j in range(len(rows)):
        pivot = next(i for i in range(j, len(rows)) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [x/scale for x in rows[j]]
        for i, r in enumerate(rows):
            if i != j:
                rows[i] = [x-r[j]*y for x, y in zip(r, rows[j])]
    w = [r[-1] for r in rows]
    check(all(sum(int(x)*k for x,k in zip(row,w)) == int(y) for row,y in zip(a,b)), "solve")
    return [nearest(v.numerator, v.denominator) for v in w]


def scaled(net, s):
    w = np.asarray(net["drive"], dtype=np.int64)
    check(np.all(w*s % 8 == 0), "scale rounding")
    return {**net, "drive": (w*s//8).tolist()}


def pair_output(b):
    return 4*(b[..., 1]-b[..., 0])


def compile_block(config, hold, scales):
    p = config["parent"]
    c = rp.apply(p, config["patch"])
    points = np.array(scales, dtype=np.int64)*(Q//8)
    anchor = np.column_stack([points, points, np.zeros_like(points)])
    wires = [scaled(p, s) for s in scales]
    a = np.column_stack([pair_output(certified_hidden(anchor, n, hold)) for n in wires])
    gains = solve(a, points**2)
    blocks = []
    for s, w, k in zip(scales, wires, gains):
        ch = scaled(c, s)
        patch = [[i, j, v, ch["drive"][i][j]] for i, row in enumerate(w["drive"])
                 for j, v in enumerate(row) if v != ch["drive"][i][j]]
        check(len(patch) == 8, "bad patch")
        model = {**w, "readout": [-4*k, 4*k]}
        check(rp.apply(rp.apply(model, patch), patch, True) == model, "rollback")
        blocks.append({"parent": model, "patch": patch, "scale_eighths": s})
    return {"blocks": blocks, "gains_q24": gains, "hold": hold,
            "signed_input_indices": config["signed_input_indices"], "pool_divisor": 16,
            "unit": Q, "native_output_denominator": 40000}


def product(q, model, child, certify):
    raw = np.zeros(q.shape[:-1], dtype=np.int64)
    worst = 0
    t = model["hold"]
    for block in model["blocks"]:
        n = block["parent"]
        if child:
            n = rp.apply(n, block["patch"])
        w = np.array(n["readout"], dtype=np.int64)
        worst += Q*sum(abs(int(k)) for k in w)
        check(worst*16 < 2**63, "accumulator range")
        b = hidden(q, n, t, t)
        if certify:
            check(np.array_equal(b, certified_hidden(q, n, t)), "state mismatch")
        raw += b @ w
    return raw


def grid_check(model):
    axis = np.arange(-50, 51, dtype=np.int64)
    x, y = (a.ravel() for a in np.meshgrid(axis, axis))
    q = quantize(np.column_stack([x, y, np.zeros_like(x)]))
    raw = product(q, model, False, True)
    check(np.array_equal(raw, product(q[:, [0, 2, 1]], model, True, True)), "child grid")
    # Arbitrary-precision scaling for the certificate and final decoder.
    residuals = [abs(int(pred)*2500 - int(truth)*Q**2) for pred, truth in zip(raw, x*y)]
    largest = max(residuals)
    idx = residuals.index(largest)
    return {"hold": model["hold"], "scales_eighths": [b["scale_eighths"] for b in model["blocks"]],
            "gains_q24": model["gains_q24"], "max_residual_numerator": largest,
            "max_product_error": largest/DEN, "first_worst_pair": [int(x[idx]), int(y[idx])],
            "native_grid_certified": 32*largest < Q**2}


def run(root):
    config = compile_circuit()
    check(canonical(config) == (HERE/"CIRCUIT.json").read_bytes(), "config")
    certified_state.cache_clear()
    choice, scan = None, []
    for scales in SCALES:
        for t in TIMES:
            model = compile_block(config, t, scales)
            row = grid_check(model)
            scan.append(row)
            if (t, scales) == CHOICE:
                choice = model
                check(row["native_grid_certified"], "grid certificate failed")
                best = row
    check(choice is not None, "missing choice")
    p = load(root / "pendigits.tes", 3498)
    z = quantize(route(p, choice))
    raw = np.column_stack([product(z, choice, child, True).sum(1) for child in (False, True)])
    numerator = np.asarray([[nearest(int(v)*2500, Q**2) for v in row] for row in raw],
                           dtype=np.int64)
    ref = reference(p)
    y = numerator/40000
    check(np.array_equal(y, ref), "native-grid error")
    summary = {"source": {s: digest((HERE/s).read_bytes()) for s in
                          ("CIRCUIT.json", "circuit.py", "gain.py", "decode.py")},
               "weights_sha256": digest(canonical(choice)), "grid_points": 10201,
               "residual_denominator": DEN, "term_orders": [81, 80],
               "distinct_certified_state_pairs": certified_state.cache_info().currsize,
               "tested_configurations": scan, "chosen": best, "test_points": len(p),
               "before_grid_decode": scores(raw/(16*Q**2), ref),
               "decoded": scores(y, ref), "domain_sequences": str(101**16)}
    return choice, rounded(summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    weights, result = run(args.data)
    if args.new_dir:
        args.new_dir.mkdir()
    for name, data in (("DECODE_WEIGHTS.json", weights), ("DECODE_RESULTS.json", result)):
        if args.new_dir:
            (args.new_dir/name).write_bytes(canonical(data))
        else:
            check(canonical(data) == (HERE/name).read_bytes(), "replay mismatch " + name)
    if not args.new_dir:
        print("Verified exact Taylor enclosures, two-port grid certificate and pen replay.")


if __name__ == "__main__":
    main()
