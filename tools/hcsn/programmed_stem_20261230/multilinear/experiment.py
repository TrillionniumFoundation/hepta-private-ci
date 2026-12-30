"""Read back a compiled polynomial circuit and compare exact PCM16 observables."""
import argparse
from fractions import Fraction
from pathlib import Path
import numpy as np
import json

import polynomial as poly

HERE = Path(__file__).resolve().parent
S = poly.S
TASKS = {
    "energy": [[1, 1, [0, 0]]],
    "lag8": [[1, 1, [0, 8]]],
    "difference": [[1, 4, [0, 0]], [-1, 2, [0, 8]], [1, 4, [8, 8]]],
    "third": [[1, 1, [0, 0, 0]]],
    "power_change": [[1, 1, [0, 0, 0, 0]], [-2, 1, [0, 0, 8, 8]], [1, 1, [8, 8, 8, 8]]],
}
SPLITS = {
    "fit": [80, "993b870ae16d8749bad9aba95b209afdbb3944393b7da52b52e9099dc24b9834",
            "598092930967bd58ea2661d4dfd0758f2dfaf7907378d473fc67790e1b8a5e97"],
    "validation": [20, "544bf4c25a43c21ce1b8c692a9947f47b82ec2a7054c381393c65f9f98a84ae2",
                   "9fb71215fbbf63eb799bfcdca15c8a097cc4b6867b65c9b603000cc975f2beb9"],
    "test": [20, "a05abdf3d5263412abc96bf4ee8d422e88038dab9f87b64d7e7abf5af0a3a9bc",
             "597fcb6a2450806ce162247727e9e294b11e6a837e32f168d38a834aa4a647ae"],
}


def load(root, split):
    n, audio, spans = SPLITS[split]
    with np.load(root/(split+".npz"), allow_pickle=False) as raw:
        x = raw["x"].astype("<f4")
        lengths = raw["lengths"].astype("<i4")
    poly.check(x.shape == (n, 4096) and lengths.shape == (n,), "input shape")
    poly.check(poly.sha(x.tobytes()) == audio and poly.sha(lengths.tobytes()) == spans, "input identity")
    pcm = (x*S).astype(np.int64)
    poly.check(pcm.min() >= -S and pcm.max() < S and np.array_equal(pcm/S, x), "not original PCM")
    poly.check(all(np.all(row[m:] == 0) for row, m in zip(pcm, lengths)), "right padding")
    return pcm, int(lengths.sum())


def reference(x, program):
    """Independent integer formulas in matching units, incl. unexpanded differences."""
    den = program["denominator"]
    poly.check(den % 4 == 0, "non-integral denominator")
    y = np.pad(x, ((0, 0), (8, 0)))[:, :x.shape[1]]
    def total(a):
        return a.sum(axis=1, dtype=object)
    vals = {
        "energy": total(x*x)*(S*S*den),
        "lag8": total(x*y)*(S*S*den),
        "difference": total((x-y)**2)*(S*S*(den//4)),
        "third": total(x**3)*(S*den),
        "power_change": total((x*x-y*y)**2)*den,
    }
    return np.column_stack([vals[name] for name in program["outputs"]]), x.shape[1]*S**4*den


def real(nums, d):
    return np.asarray(nums, dtype=np.float64)/float(d)


def fit(pcm, program, linear):
    x, _ = poly.features(pcm, program, linear)
    design = real(x, x[0, 0])
    truth = real(*reference(pcm, program))
    w, _, rank, _ = np.linalg.lstsq(design, truth, rcond=1e-11)
    coeff = np.rint(w.T*program["denominator"]).astype(np.int64).tolist()
    poly.check(rank <= 3, "affine expansion is not rank limited")
    return {"fit_rank": int(rank), "coefficients": coeff}


def assess(x, program, tables, linear):
    ref, den = reference(x, program)
    product, d1, cost = poly.infer(x, program, tables["product"])
    affine, d2, work = poly.infer(x, program, tables["affine"], linear)
    poly.check(d1 == d2 == den and cost == work, "cost or unit mismatch")
    poly.check(np.array_equal(product, ref), "raw features differ from independent reference")
    neg, _, _ = poly.infer(-x, program, tables["product"])
    lin_neg, _, _ = poly.infer(-x, program, tables["affine"], linear)
    signs = np.asarray([-1 if name == "third" else 1 for name in program["outputs"]])
    poly.check(np.array_equal(neg, ref*signs), "degree parity")
    bias = np.asarray(linear, dtype=object)[:, 0] * (x.shape[1]*S**4)
    poly.check(np.array_equal(affine + lin_neg, np.broadcast_to(2*bias, affine.shape)), "not affine")
    metrics = {}
    for j, name in enumerate(program["outputs"]):
        y = real(ref[:, j], den)
        err = real(affine[:, j]-ref[:, j], den)
        mirrored = real(lin_neg[:, j]-neg[:, j], den)
        rmse = float(np.sqrt(np.mean((err**2+mirrored**2)/2)))
        floor = None if name == "third" else float(np.std(y))
        if floor is not None:
            poly.check(rmse + 1e-16 >= floor, "parity lower bound")
        metrics[name] = {
            "exact_numerators": int((product[:, j] == ref[:, j]).sum()),
            "compiled_max_abs": 0, "reference_rms": float(np.sqrt(np.mean(y**2))),
            "affine_mae": float(np.mean(abs(err))), "affine_max_abs": float(abs(err).max()),
            "affine_rmse": float(np.sqrt(np.mean(err**2))), "affine_pair_rmse": rmse,
            "even_pair_floor": floor,
        }
    return {"rows": len(x), "limb_pairs_per_frame_per_arm": cost,
            "limb_pairs_per_arm": cost*x.size, "response_reads_per_arm": 2*cost*x.size,
            "metrics": metrics}


def stress(program, tables):
    x = np.array([[S]*4096, [-S]*4096, [S, -S]*2048, [1, -7, 0, -183]*1024], dtype=np.int64)
    values, den, _ = poly.infer(x, program, tables["product"])
    ref, denom = reference(x, program)
    poly.check(np.array_equal(values, ref) and den == denom, "endpoint check")
    other = {"mixed": [[1, 7, []], [-3, 11, [1]], [2, 3, [0, 1, 3]], [-1, 5, [0, 0, 2, 2]]]}
    graph = poly.compile_program(other)
    z = np.array([[S, -S, 0, 1, 127, -2049, 256, -32767],
                  [1, 5, -23, 125, 27, 0, -16, 7]], dtype=np.int64)
    out, den, _ = poly.infer(z, graph, tables["product"])
    for i, row in enumerate(z):
        xs = [Fraction(0)]*3 + [Fraction(int(m), S) for m in row]
        target = sum(Fraction(1, 7)-3*xs[t-1]/11 + 2*xs[t]*xs[t-1]*xs[t-3]/3
                     - xs[t]**2*xs[t-2]**2/5 for t in range(3, len(xs)))/len(row)
        poly.check(Fraction(int(out[i, 0]), den) == target, "rational polynomial")
    invalid = [
        lambda: poly.compile_program({"p": [[1, 1, [0]*5]]}),
        lambda: poly.compile_program({"p": [[1, 1, [-1]]]}),
        lambda: poly.compile_program({"p": [[1, 1, [4096]]]}),
        lambda: poly.compile_program({"p": [[1, 0, []]]}),
        lambda: poly.infer(np.array([[S+1]], dtype=np.int64), graph, tables["product"]),
    ]
    for case in invalid:
        try:
            case()
        except ValueError:
            continue
        raise ValueError("invalid polynomial or sample accepted")
    return {"boundary_rows": len(x), "fractional_rows": len(z), "rejections": len(invalid)}


def readback(dest, name, obj, new):
    path = dest/name
    if new:
        with path.open("xb") as f:
            f.write(poly.encode(obj))
    raw = path.read_bytes()
    poly.check(raw == poly.encode(obj), "readback " + name)
    return json.loads(raw)


def human_precision(x):
    if isinstance(x, dict):
        return {k: human_precision(v) for k,v in x.items()}
    if isinstance(x, float):
        return float(f"{x:.10g}")
    return x


def run(root, dest, new):
    if new:
        dest.mkdir()
    tables = readback(dest, "RESPONSES.json", poly.make_tables(), new)
    proof = poly.verify_tables(tables)
    p = readback(dest, "PROGRAM.json", poly.compile_program(TASKS), new)
    test = stress(p, tables)
    fit_audio, _ = load(root, "fit")
    control = readback(dest, "AFFINE.json", fit(fit_audio, p, tables["affine"]), new)
    rows = {}
    for split in SPLITS:
        pcm, live = load(root, split)
        rows[split] = assess(pcm, p, tables, control["coefficients"])
        rows[split]["valid_samples"] = live
    report = {"source": {k: poly.sha((HERE/k).read_bytes()) for k in
                         ("polynomial.py", "experiment.py", "PROTOCOL_ZH.md")},
              "weights": {k: poly.sha((dest/k).read_bytes()) for k in
                          ("PROGRAM.json", "AFFINE.json", "RESPONSES.json")},
              "upstream": poly.PINS, "audio_splits": SPLITS, "stress": test,
              "limb_grid": proof, "graph_nodes": len(p["nodes"]), "evaluations": rows}
    readback(dest, "RESULTS.json", human_precision(report), new)
    print("Verified direct activation folding, integer limb bounds, five polynomial outputs and affine control.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    run(args.data, args.new_dir or HERE, args.new_dir is not None)
