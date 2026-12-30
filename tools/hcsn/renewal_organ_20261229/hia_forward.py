"""Full-width hybrid CPU forward using actual HIA rows for every renewal step.

All matrices and the readout consume stored FP32 tensors. The host computes
preactivations and coefficient functions in FP64 and converts to Q38. Every
(b,ready) update in the hybrid arm passes through the pinned HIA program.
In parallel, update a separate unquantized FP64 trajectory and an integer
reference conditioned on the hybrid arm's own coefficients.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import expit
from sklearn.datasets import load_digits
from tools.hcsn.renewal_organ_20261229 import forward, forge, ink

if __package__:
    from . import hia_q38 as h
else:
    import hia_q38 as h

Q, S = h.Q, h.S


def digest_array(digest, x, dtype="<i8"):
    digest.update(np.asarray(x, dtype=dtype).tobytes("C"))


def transition(engine, q, previous, carry, trace):
    """Batch 10 coupled pairs per native call. The final short block has no edges to padding."""
    n = previous.shape[1]
    if q.shape != (5, n) or previous.shape != (2, n) or carry.shape != (2, n):
        raise ValueError("row shape")
    # Convert with nearest/ties-even and check BEFORE a signed 64-bit product.
    c = np.rint(q*S)
    if not np.isfinite(c).all() or c.min() < 0 or c.max() > S:
        raise ArithmeticError("invalid coefficient")
    c = c.astype("<i8")
    if (c[:3].sum(axis=0) > S).any() or (c[3:].sum(axis=0) > S).any():
        raise ArithmeticError("row mass exceeds one")
    output = np.empty_like(previous)
    residual = np.empty_like(carry)
    for offset in range(0, n, 10):
        sl = slice(offset, offset+10)
        size = min(n-offset, 10)
        cp = c[:, sl].T.tolist()
        zeros = 10-size
        x = previous[0,sl].tolist()+[0]*zeros+previous[1,sl].tolist()+[0]*(zeros+12)
        r = carry[0,sl].tolist()+[0]*zeros+carry[1,sl].tolist()+[0]*zeros
        coeffs = [[k, k+10, db, g, rb] for k,(db,g,rb,_,_) in enumerate(cp)]
        coeffs += [[0]*5]*zeros
        coeffs += [[k+10, k+10, da, 0, ra] for k,(_,_,_,da,ra) in enumerate(cp)]
        coeffs += [[0]*5]*zeros
        y, cr = engine.step(x, coeffs, r)
        output[0,sl], output[1,sl] = y[:size], y[10:10+size]
        residual[0,sl], residual[1,sl] = cr[:size], cr[10:10+size]
    # At most S*Q + S-1 < 2^63, so this independent vectorized check is exact.
    db, g, rb, da, ra = c
    b, a = previous
    z = np.stack((db*b + g*a + rb*Q, da*a + ra*Q)) + carry
    if not np.array_equal(output, z//S) or not np.array_equal(residual, z%S):
        raise AssertionError("native row mismatch")
    for values in (c, output, residual):
        digest_array(trace, values)
    return output, residual


def hybrid_layer(engine, x, block, cfg, trace):
    norm = x / np.sqrt(np.mean(x*x, -1, keepdims=True) + cfg.rms_eps)

    def linear(z, name):
        return z @ block[name+".weight"].T + block[name+".bias"]

    q = np.stack(forward.coefficients(linear(norm,"drive"), linear(norm,"time"), cfg))
    if cfg.initial_boundary != 0.5 or cfg.initial_ready != 0.5:
        raise ValueError("profile initial conditions changed")
    boundary = np.empty_like(x)
    states = np.empty((2, *x.shape), dtype=np.float64)
    for sample in range(len(x)):
        prev = np.full((2, cfg.width), Q//2, dtype="<i8")
        carry = np.zeros_like(prev)
        for t in range(x.shape[1]):
            prev, carry = transition(engine, q[:,sample,t,:], prev, carry, trace)
            states[:, sample, t] = prev / Q
            boundary[sample, t] = 6*(states[0, sample, t]-.375)
    return x + cfg.effective_residual_scale*linear(boundary*expit(linear(norm,"gate")), "out"), states


def float_states(x, block, cfg):
    norm = x / np.sqrt(np.mean(x*x, -1, keepdims=True) + cfg.rms_eps)
    drive, time = [norm @ block[n+".weight"].T + block[n+".bias"] for n in ("drive", "time")]
    db, g, rb, da, ra = forward.coefficients(drive, time, cfg)
    states = np.empty((2, *x.shape), dtype=np.float64)
    b, a = cfg.initial_boundary, cfg.initial_ready
    for t in range(x.shape[1]):
        b, a = db[:,t]*b + g[:,t]*a + rb[:,t], da[:,t]*a + ra[:,t]
        states[:, :, t] = np.stack((b, a))
    return states


def run(root, size, events, native):
    folder = root / size
    manifest = json.loads((folder / "manifest.json").read_text())
    cfg = forge.program.config_for(size)
    if manifest["source"] != forge.pin() or size != manifest["preset"]:
        raise ValueError("model source mismatch")
    seen = set()

    def load(name):
        path = folder / (name+".npy")
        meta = manifest["tensors"][name]
        if forge.sha(path) != meta["sha256"]:
            raise ValueError("weight identity mismatch")
        a = np.load(path, mmap_mode="r", allow_pickle=False)
        if list(a.shape) != meta["shape"] or a.dtype != "<f4" or a.size != meta["count"]:
            raise ValueError("weight layout mismatch")
        seen.add(name)
        return a.astype(np.float64)

    engine = h.CarryNative() if native else h.CarryAssembly()
    trace = sha256()
    x = events @ load("input_projection.weight").T + load("input_projection.bias")
    reference = x.copy()
    hidden_error, state_error = [], []
    for index in range(cfg.layers):
        block = {k+"."+t: load(f"blocks.{index}.{k}.{t}") for k in ("drive","time","gate","out")
                 for t in ("weight","bias")}
        x, states = hybrid_layer(engine, x, block, cfg, trace)
        reference_states = float_states(reference, block, cfg)
        reference = forward.step_pair(reference, block, cfg)
        hidden_error.append(float(abs(x-reference).max()))
        state_error.append(float(abs(states-reference_states).max()))
        del block
    head = load("ink.weight")
    labels = ink.bank()[1]
    scores = forward.readout(x, head, labels)
    expected = forward.readout(reference, head, labels)
    if seen != set(manifest["tensors"]) or not np.isfinite([scores, expected]).all():
        raise ValueError("incomplete or nonfinite")
    n_steps = len(events)*events.shape[1]*cfg.layers
    if engine.calls != ((cfg.width+9)//10)*n_steps:
        raise AssertionError("incomplete HIA path")
    delta = abs(scores-expected).max(axis=1)
    ranked = np.sort(expected,axis=1)
    gap = ranked[:,-1]-ranked[:,-2]
    guaranteed = gap > 2*delta
    changed = expected.argmax(axis=1) != scores.argmax(axis=1)
    if (guaranteed & changed).any():
        raise AssertionError("margin certificate mismatch")
    return {
        "preset": size, "width": cfg.width, "layers": cfg.layers,
        "tensors_read": len(seen), "stored_scalars": sum(manifest["tensors"][k]["count"] for k in seen),
        "manifest_sha256": forge.sha(folder/"manifest.json"),
        "backend": engine.backend, "calls": engine.calls,
        "channel_pair_updates": cfg.width*n_steps,
        "verified_active_integer_state_and_carry_words": cfg.width*n_steps*4,
        "padded_pairs": engine.calls*10 - cfg.width*n_steps,
        "max_state_abs_error_across_layers": max(state_error),
        "max_hidden_abs_error_across_layers": max(hidden_error),
        "max_score_abs_error": float(delta.max()),
        "min_float_top_two_margin": float(gap.min()),
        "margin_implies_same_top1": int(guaranteed.sum()),
        "different_top1": int(changed.sum()),
        "hybrid_top1": scores.argmax(axis=1).tolist(), "fp64_top1": expected.argmax(axis=1).tolist(),
        "hybrid_scores": scores.tolist(), "fp64_scores": expected.tolist(),
        "q38_rows_q24_states_and_carries_sha256": trace.hexdigest(),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--native", action="store_true")
    p.add_argument("--sizes", nargs="+", default=["0.1B","0.5B","1B"], choices=forge.program.PRESETS)
    p.add_argument("--samples", type=int, default=1, choices=range(1,11))
    args = p.parse_args()
    images = load_digits().images[:args.samples]
    events = ink.features(images).astype(np.float64)
    output = {"schema": "hepta-hia-q38-hybrid-forward-test.v1",
              "scope": "all layers and recurrent coordinates, CPU dense transforms and coefficient functions",
              "samples": args.samples, "dataset": "sklearn.datasets.load_digits, prefix in supplied order",
              "images_sha256_u8": sha256(images.astype("u1").tobytes()).hexdigest(),
              "forward_sha256": forge.sha(Path(forward.__file__)),
              "runner_sha256": forge.sha(Path(__file__)),
              "elf_sha256": h.ELF if args.native else None, "assembly_sha256": h.ASSEMBLY,
              "results": []}
    for size in args.sizes:
        result = run(args.root, size, events, args.native)
        output["results"].append(result)
        print(size, result["calls"], result["max_score_abs_error"], file=sys.stderr, flush=True)
    print(json.dumps(output, indent=2, allow_nan=False))
