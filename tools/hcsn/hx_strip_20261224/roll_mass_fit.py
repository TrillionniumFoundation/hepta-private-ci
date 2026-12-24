"""Match the delayed objective against an explicit identity channel and a scalar attractor."""

from time import process_time as cpu
from hashlib import sha256
import argparse
import numpy as np
import torch
import roll_bits as bits
import roll_fisher as field
from roll_decision import save
from write_bipolar import features

PATHS = ("raw", "bipolar")
TRAIN = ("local", "atoms", "end64_ce", "local_soft", "atoms_soft", "end64")
PAIRS = (("local", "atoms"), ("local_soft", "atoms_soft"))


def fit(i, path, raw, truth):
    seed = bits.SEEDS[i]
    start = cpu()
    a = features(raw) if path == "bipolar" else raw
    encoded = cpu() - start
    train = bits.codes(truth[:168], seed)
    val = bits.codes(truth[168:192], seed + 5000)
    z, v, sd, elapsed = bits.common(a)
    edited, shared = bits.simultaneous(z, v, train, val)
    weights = {"corrected": edited["corrected"]}
    for method in TRAIN:
        weights[method] = bits.train_bp(z, v, train, val, method, seed)
    # External labels are used only after the fitted model and temperatures are fixed.
    ext = [x[192:] for x in a]
    out = {}
    errors = {}
    for key, (w, info) in weights.items():
        matrix = w.reshape(36, 32) / np.outer(*sd)
        scores = field.reapply(ext, matrix)
        report = field.totals(scores, truth[192:])
        out[key] = dict(**info, **report, weights=sha256(matrix.tobytes()).hexdigest())
        print(path, seed, key, np.mean(report["fair"]) / 6, info["seconds"], flush=True)
    for local, atoms in PAIRS:
        ref, phys = out[local], out[atoms]
        errors[atoms] = dict(
            weight=float(abs(weights[local][0] - weights[atoms][0]).max()),
            history=float(abs(np.array(ref["grad"]) - np.array(phys["grad"])).max()),
            valid=float(abs(np.array(ref["loss"]) - np.array(phys["loss"])).max()),
        )
        print(errors[atoms], flush=True)
    return dict(
        seed=seed,
        path=path,
        rows=out,
        errors=errors,
        timing=dict(encoded=encoded, design=elapsed, **shared),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("index", type=int, choices=range(5))
    i = p.parse_args().index
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    a, t, g, _ = bits.material()
    assert (g[:168] == 0).all() and (g[168:192] == 1).all() and (g[192:] > 1).all()
    save(f"mass_fit_{i}", {k: fit(i, k, a, t) for k in PATHS})
