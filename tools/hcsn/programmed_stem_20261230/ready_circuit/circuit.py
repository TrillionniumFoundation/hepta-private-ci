"""Directly compiled signed-area and lag-one alignment circuits on real pen inputs."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "history_audit"
Q = 1 << 24
SOURCE = {
    "ready_product.py": "f811d744f2b1ffd55c4052c3d2d066ffb7ee08aca28c0998c3ecea55c8bebebc",
    "READY_WEIGHTS.json": "42731ce0b78f0bc451fac6959b806bb527b656527ad14d3d0752005528a4ca65",
    "PROTOCOL_ZH.md": "6e4c27c5c7439f14bab720bf2e9765ef20806e610886b72d5951ec26fb4b459c",
}
DATA = {
    "fit_inputs.bin": "02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b",
    "validation_inputs.bin": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
    "pendigits.tes": "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015",
}
TASKS = ("area", "alignment")
BUDGETS = (8, 16, 24, 32, 48, 64)
OPTIMIZE = (24, 48)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    content = path.read_bytes()
    check(digest(content) == expected, "unexpected source " + path.name)
    return content


def canonical(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


for filename, sha in SOURCE.items():
    checked((HERE if filename == "PROTOCOL_ZH.md" else LIB) / filename, sha)
spec = importlib.util.spec_from_file_location("ready_product", LIB / "ready_product.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def compile_circuit():
    data = json.loads((LIB / "READY_WEIGHTS.json").read_text())
    check(data == rp.compile_weights() and Q == data["unit"], "unexpected circuit")
    ports = []
    for i in range(8):
        j = (i+1) % 8
        # Signed one-based coordinate addresses. Point i occupies slots 2i+1, 2i+2.
        ports.extend([[2*i+1, 2*j+2, 2*j+1], [-2*i-2, 2*j+1, -2*j-2]])
    return {"signed_input_indices": ports, "pool_divisor": len(ports),
            "parent": data["parent"], "patch": data["drive_edit_row_col_old_new"],
            "unit": Q}


def load(path, n):
    raw = checked(path, DATA[path.name])
    if path.suffix == ".bin":
        check(int.from_bytes(raw[8:12], "big") == n, "wrong sample count")
        u = np.frombuffer(raw, "<f4", n*40, 20).reshape(n, 8, 5)[:, :, :2]
        pts = np.rint(u.astype(float)*50).astype(np.int64)
        check(float(abs(pts/50-u).max()) < 1e-6, "non-grid coordinate")
    else:
        # Never select the digit-class column.
        pts = np.loadtxt(raw.splitlines(), usecols=range(16), delimiter=",",
                         dtype=np.int64).reshape(n, 8, 2) - 50
    check(pts.shape == (n, 8, 2) and np.max(abs(pts)) <= 50, "input bounds")
    return pts


def reference(p):
    # Exact integer triangulation and discrete polarization, independent of wiring.
    delta = p[:, 1:] - p[:, :1]
    edges = np.roll(p, -1, axis=1) - p
    a = (delta[:, :-1, 0]*delta[:, 1:, 1] - delta[:, :-1, 1]*delta[:, 1:, 0]).sum(1)
    e2 = (edges**2).sum((1, 2))
    check(np.all(e2 % 2 == 0), "cyclic norm parity")
    c = (p**2).sum((1, 2)) - e2//2
    return np.stack([a, c], axis=1) / 40000


def route(p, circuit):
    slot = np.array(circuit["signed_input_indices"], dtype=np.int64)
    return p.reshape(len(p), 16)[:, abs(slot)-1] * np.sign(slot)


def quantize(p):
    return (p*Q + 25)//50


def direct(z, divisor, quantized):
    if quantized:
        z = quantize(z)
    products = z[:, :, :1]*z[:, :, 1:]
    if quantized:
        products = (products+Q//2)//Q
    return products.sum(axis=1)/(divisor*(Q if quantized else 2500))


def stage(x, net, layer, hold):
    # Sharing one state-transition value for identical drives is only a speedup.
    # Neither coordinates nor reference targets index a product table.
    w = np.asarray(net[layer], dtype=np.int64)
    b = np.asarray(net[layer+"_bias"], dtype=np.int64)
    h = np.clip((x @ w.T + Q//2)//Q + b, 0, Q)
    values, idx = np.unique(h, return_inverse=True)
    states = np.array([rp.event(int(v), hold, 50) for v in values], dtype=np.int64)
    return states[idx].reshape(h.shape)


def run(q, net, d, t1, t2):
    a = stage(q, net, "drive", t1)
    b = stage(a, net, "combine", t2)
    raw = b @ np.asarray(net["readout"], dtype=np.int64)
    check(np.all(raw % Q == 0), "nonintegral readout")
    return (raw//Q).sum(1)/(d*Q)


def both(q, nets, d, t1, t2):
    return np.stack([run(q, n, d, t1, t2) for n in nets], axis=1)


def envelope(t, lo, hi):
    h0 = (math.sqrt(1+8/t)-1)/4
    h = max(lo, min(hi, h0))
    return h/(.5+h)*math.exp(-(.5+h)*t)


def bound(t1, t2):
    if t1 is None:
        return 37/Q
    return 4*(envelope(t1, 0, .5) + envelope(t1, .5, 1) + envelope(t2, 0, .5)) + 37/Q


def design(p):
    return np.column_stack([p.reshape(len(p), 16)/50, np.ones(len(p))])


def tune(dev, parent, circuit):
    q, target = quantize(route(dev, circuit)), reference(dev)[:, 0]
    selection = {}
    for budget in OPTIMIZE:
        rows = []
        for t1 in range(1, budget):
            t2 = budget-t1
            err = abs(run(q, parent, circuit["pool_divisor"], t1, t2)-target)
            b = bound(t1, t2)
            check(float(err.max()) <= b, "development bound")
            rows.append((t1, t2, float(err.max()), float(err.mean()), b))
        best = min(rows, key=lambda r: (r[2], r[3], r[0]))
        proof = min(rows, key=lambda r: (r[4], r[0]))
        selection[str(budget)] = {"by_development": list(best[:2]), "by_bound": list(proof[:2]),
                                  "t1_t2_max_mae_bound": rows}
    return selection


def scores(pred, target):
    out = {}
    for task, a, y in zip(TASKS, pred.T, target.T):
        err = np.abs(a-y)
        out[task] = {"mae": float(err.mean()), "rmse": float(np.sqrt(np.mean(err**2))),
                     "max": float(err.max()), "sign_errors": int(np.sum(np.sign(a) != np.sign(y))),
                     "nonzero_sign_errors": int(np.sum((y != 0) & (np.sign(a) != np.sign(y))))}
    return out


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(x) for k, x in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(x) for x in value]
    if isinstance(value, float):
        return float(f"{value:.11g}")
    return value


def evaluate(root, circuit):
    parent = circuit["parent"]
    child = rp.apply(parent, circuit["patch"])
    check(rp.apply(child, circuit["patch"], reverse=True) == parent, "restore")
    nets, d = (parent, child), circuit["pool_divisor"]
    train = load(root / "fit_inputs.bin", 5999)
    coef, _, rank, _ = np.linalg.lstsq(design(train), reference(train), rcond=None)
    check(rank == 17, "linear-fit rank")
    chosen = tune(load(root / "validation_inputs.bin", 1495), parent, circuit)
    p = load(root / "pendigits.tes", 3498)
    target = reference(p)
    z = route(p, circuit)
    q = quantize(z)
    exact = direct(z, d, False)
    check(np.array_equal(exact, target), "direct identity")
    baseline = {"zero": np.zeros_like(target), "affine": design(p) @ coef,
                "direct": exact, "direct_q24": direct(z, d, True)}
    schedules = {"steady": (None, None)}
    for t in BUDGETS:
        schedules[f"equal_{t}"] = (t//2, t//2)
    for t, plan in chosen.items():
        for method in ("by_development", "by_bound"):
            schedules[method+"_"+t] = tuple(plan[method])
    predictions = {}
    results = {}
    for key, (t1, t2) in schedules.items():
        y = both(q, nets, d, t1, t2)
        upper = bound(t1, t2)
        check(float(abs(y-target).max()) <= upper, "test bound")
        predictions[key] = y
        results[key] = {"hold": [t1, t2], "upper_bound": upper, **scores(y, target)}
    # Validate vectorized paths against single-unit integer execution.
    audit = 0
    for key in ("steady", "by_development_24", "by_development_48"):
        for i in range(0, len(p), 113):
            for j, net in enumerate(nets):
                t1, t2 = schedules[key]
                val = 0
                for x in q[i].tolist():
                    for layer, hold in (("drive", t1), ("combine", t2)):
                        h = [(rp.dot(r, x) + Q//2)//Q + b for r, b in
                             zip(net[layer], net[layer + "_bias"])]
                        x = [rp.event(max(0, min(Q, v)), hold, 80) for v in h]
                    val += rp.dot(net["readout"], x)//Q
                check(val/(Q*d) == predictions[key][i, j], "scalar check")
                audit += 1
    t1, t2 = schedules["by_development_24"]
    for layer in ("drive", "combine"):
        for n in nets:
            blank = {**n, layer: np.zeros_like(n[layer]), layer+"_bias": np.zeros_like(n[layer+"_bias"])}
            check(np.all(run(q, blank, d, t1, t2) == 0), "ablation response")
    reverse = both(quantize(route(p[:, ::-1], circuit)), nets, d, t1, t2)
    check(np.array_equal(reverse, predictions["by_development_24"] * [-1, 1]), "reverse symmetry")
    loss = []
    residue = np.zeros_like(target)
    for even, odd in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        test = p * np.array([even, odd]*4)[None, :, None]
        obs = reference(test)
        check(np.array_equal(obs, target*(even*odd)), "orbit target")
        actual = both(quantize(route(test, circuit)), nets, d, t1, t2)
        check(np.array_equal(actual, predictions["by_development_24"]*(even*odd)), "orbit symmetry")
        lin = design(test) @ coef
        residue += lin*(even*odd)
        loss.append((lin-obs)**2)
    check(abs(residue).max() < 1e-12, "orbit cancellation")
    mse = np.mean(loss, axis=0)
    check(np.all(mse+1e-14 >= target**2), "orbit bound")
    return rounded({
        "source_sha256": {**SOURCE, "circuit.py": digest(Path(__file__).read_bytes()),
                         "CIRCUIT.json": digest(canonical(circuit))},
        "inputs_sha256": DATA, "points_fit_dev_test": [5999, 1495, 3498],
        "target_zero": dict(zip(TASKS, (target == 0).sum(0).tolist())),
        "linear_coefficients": coef.tolist(), "linear_rank": int(rank),
        "selection": chosen, "test": results,
        "baseline": {k: scores(v, target) for k, v in baseline.items()},
        "orbit": {"test_quadruples": len(p), "checked_schedule": "by_development_24",
                  "additive_rmse_floor": dict(zip(TASKS, np.sqrt((target**2).mean(0)).tolist())),
                  "affine_rmse": dict(zip(TASKS, np.sqrt(mse.mean(0)).tolist())),
                  "reverse_exact": True, "both_ablation_checks": True},
        "scalar_80_digit_tests": audit,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    weights = compile_circuit()
    if args.new_dir is None:
        check(canonical(weights) == (HERE / "CIRCUIT.json").read_bytes(), "circuit mismatch")
        weights = json.loads((HERE / "CIRCUIT.json").read_text())
    report = evaluate(args.data, weights)
    if args.new_dir is None:
        check(canonical(report) == (HERE / "RESULTS.json").read_bytes(), "report mismatch")
        print("Verified weights, selection, real-input scores, bounds, edits and symmetries.")
    else:
        args.new_dir.mkdir()
        (args.new_dir / "CIRCUIT.json").write_bytes(canonical(weights))
        (args.new_dir / "RESULTS.json").write_bytes(canonical(report))


if __name__ == "__main__":
    main()
