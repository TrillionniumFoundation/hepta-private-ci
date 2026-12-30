"""Post hoc timing and readout experiment. Calibration uses a full synthetic grid."""
import argparse
import json
from pathlib import Path
import numpy as np

from circuit import (
    HERE, Q, BUDGETS, digest, canonical, compile_circuit, check, rp,
    stage, route, quantize, reference, both, scores, rounded, load,
)


def hidden(q, net, t1, t2):
    x = stage(q, net, "drive", t1)
    return stage(x, net, "combine", t2)


def edited(net, gain):
    check(net["readout"] == [-4*Q, 4*Q] and 0 <= gain <= 2*Q, "invalid readout")
    return {**net, "readout": [-4*gain, 4*gain]}


def grid_loss(t1, t2, q, truth, parent):
    b = hidden(q, parent, t1, t2)
    # Output with unit gain, in integer Q24 units, exactly.
    s = 4*(b[:, 1]-b[:, 0])
    check(abs(s).max() <= 2*Q, "unexpected pair range")
    den = 2500*Q**2
    check(5*den < 2**63, "overflow check")
    u = s*2500
    v = truth*Q**2

    def loss(k):
        return int(np.max(abs(k*u-v)))

    left, right = 0, 2*Q
    while left < right:
        center = (left+right)//2
        if loss(center) > loss(center+1):
            left = center+1
        else:
            right = center
    gain = left
    best = loss(gain)
    prev = loss(gain-1) if gain > 0 else None
    nxt = loss(gain+1) if gain < 2*Q else None
    check((prev is None or prev > best) and (nxt is None or best <= nxt), "minimax neighbors")
    observed = b @ np.array(edited(parent, gain)["readout"], dtype=np.int64)
    check(np.array_equal(observed, s*gain), "physical readout")
    return {"hold": [t1, t2], "gain_q24": gain, "unit_loss": loss(Q),
            "loss": best, "neighbor_losses": [prev, nxt]}


def choose(parent, child):
    axis = np.arange(-50, 51, dtype=np.int64)
    x, y = np.meshgrid(axis, axis)
    rows = np.column_stack([x.ravel(), y.ravel(), np.zeros(x.size, dtype=np.int64)])
    q, truth = quantize(rows), (x*y).ravel()
    records, proof = {}, {}
    for budget in BUDGETS:
        rows = [grid_loss(t, budget-t, q, truth, parent) for t in range(1, budget)]
        eq = rows[budget//2-1]
        choice = min(rows, key=lambda r: (r["loss"], r["hold"][0]))
        raw = min(rows, key=lambda r: (r["unit_loss"], r["hold"][0]))
        for option, best in (("equal", eq), ("timed", choice)):
            i, j = best["hold"]
            b = hidden(q[:, [0, 2, 1]], child, i, j)
            check(np.array_equal(b, hidden(q, parent, i, j)), "child domain mismatch")
            w = edited(child, best["gain_q24"])["readout"]
            err = (b @ np.array(w, dtype=np.int64))*2500 - truth*Q**2
            check(abs(err).max() == best["loss"], "child worst-case error")
        records[str(budget)] = {"equal": eq, "timed": choice, "unit_timed": raw,
                                "gains_by_t1": [r["gain_q24"] for r in rows],
                                "losses_by_t1": [r["loss"] for r in rows],
                                "unit_losses_by_t1": [r["unit_loss"] for r in rows]}
        proof[str(budget)] = {k: {"hold": r["hold"], "readout": edited(parent, r["gain_q24"])["readout"]}
                              for k, r in (("equal", eq), ("timed", choice))}
    return records, proof


def measure(root):
    config = compile_circuit()
    check(canonical(config) == (HERE/"CIRCUIT.json").read_bytes(), "routing mismatch")
    parent = config["parent"]
    child = rp.apply(parent, config["patch"])
    # Finish all gain searches before loading the retrospective evaluation data.
    grid, weights = choose(parent, child)
    p = load(root / "pendigits.tes", 3498)
    z, target = quantize(route(p, config)), reference(p)
    panel = {}
    d = config["pool_divisor"]
    check(d*8*Q**2 < 2**63, "pooling overflow")
    for b, r in grid.items():
        for name in ("equal", "timed"):
            record = r[name]
            t1, t2 = record["hold"]
            w = np.asarray(weights[b][name]["readout"], dtype=np.int64)
            pred = np.stack([(hidden(z, n, t1, t2) @ w).sum(axis=1)/(d*Q**2)
                             for n in (parent, child)], axis=1)
            base = both(z, (parent, child), d, t1, t2)
            check(np.array_equal(pred, base*(record["gain_q24"]/Q)), "gain consistency")
            upper = record["loss"]/(2500*Q**2)
            check(np.max(abs(pred-target)) <= upper+1e-15, "exhaustive grid certificate")
            panel[name+"_"+b] = {**scores(pred, target), "hold": [t1, t2],
                                  "grid_bound": upper, "gain": record["gain_q24"]/Q}
    report = {"grid_points": 10201, "loss_denominator": 2500*Q**2, "grid": grid,
              "test": panel, "source": {p: digest((HERE/p).read_bytes()) for p in
                                        ("CIRCUIT.json", "circuit.py", "gain.py")},
              "weights_sha256": digest(canonical(weights))}
    return weights, rounded(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    weights, report = measure(args.data)
    if args.new_dir:
        args.new_dir.mkdir()
    for name, data in (("GAIN_WEIGHTS.json", weights), ("GAIN_RESULTS.json", report)):
        if args.new_dir:
            (args.new_dir/name).write_bytes(canonical(data))
        else:
            check((HERE/name).read_bytes() == canonical(data), "replay mismatch " + name)
    if not args.new_dir:
        print("Verified full-grid gains, adjacent integer certificates and both real-input tasks.")


if __name__ == "__main__":
    main()
