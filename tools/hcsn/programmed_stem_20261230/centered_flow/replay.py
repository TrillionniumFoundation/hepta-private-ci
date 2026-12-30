"""Development-only ablation. No fitted coefficients or test-file access."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from flow import (DEPTH, DRIVE, DT, E, GAIN, LIMITS, MODES, REST, SCALE, STATE,
                  advance, bounds, branch, linear_solve, phi, solve, tangent_matrix)
from pen_cell import PenHead, compile_head, encode
from stem import fingerprint

BASE = Path(__file__).resolve().parent
DEV_SHA = "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"


def development(path):
    raw = (path/"validation_inputs.bin").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DEV_SHA:
        raise ValueError("unexpected development data")
    n = int.from_bytes(raw[8:12], "big")
    if n != 1495:
        raise ValueError("unexpected development count")
    rows = np.frombuffer(raw, "<f4", n*40, 20).reshape(n, 8, 5)
    xy = np.rint(50*(rows[:, :, :2].astype(float)+1))/50-1
    return xy, lambda: np.frombuffer(raw, "u1")[-n:]


def rel(x, y):
    return float(np.linalg.norm(x-y)/np.linalg.norm(y))


def check_operator(z):
    x = z[:19]
    zero = np.zeros_like(x)
    b, a = advance(zero[:, 0], *REST, DT)
    equilibrium_error = max(np.max(abs(b-REST[0])), np.max(abs(a-REST[1])))
    gram_error = abs(E.T@E-np.eye(24)).max()
    assert gram_error < 1.e-14 and equilibrium_error < 1.e-14
    zero_error = float(abs(phi(zero)).max())
    odd_error = float(abs(phi(x)+phi(-x)).max())
    prefix_error = float(abs(phi(x)[:, :5]-phi(x[:, :5])).max())
    assert max(zero_error, odd_error, prefix_error) <= 1.e-14

    # Test all 192 basis derivatives, including all cross-channel and temporal terms.
    basis = np.eye(192).reshape(-1, 8, 24)
    eps = 2.**-13
    tangent = tangent_matrix(8)
    jac_error = float(abs(phi(eps*basis)/eps - tangent@basis).max())
    assert jac_error < 1.e-9
    small = []
    for scale in (1., 0.5, 0.25, 0.125, 0.0625, 0.03125):
        y = phi(scale*x)
        r = np.linalg.norm(y - tangent@(scale*x))
        small.append(dict(scale=scale, residual=float(r), normalized_by_cube=float(r/scale**3)))
    leading = [w["normalized_by_cube"] for w in small]
    assert abs(leading[-2]/leading[-1]-1) < .05

    xk = solve(x)[0]
    odd_k = float(abs(solve(-x)[0]+xk).max())
    prefix_k = float(abs(solve(x[:, :5])[0]-xk[:, :5]).max())
    zero_k = float(abs(solve(zero)[0]).max())
    assert max(odd_k, prefix_k, zero_k) < 1.e-13
    return dict(gram_error=float(gram_error), equilibrium_error=float(equilibrium_error),
                phi_zero=zero_error, phi_odd=odd_error, phi_prefix=prefix_error,
                basis_192_jacobian_max_error=jac_error, fd_epsilon=eps, small_signal=small,
                flow_odd=odd_k, flow_prefix=prefix_k, flow_zero=zero_k, check_rows=len(x))


def decide(head, x, rx, rc):
    """Error radii bound truncation in real arithmetic, not rounding."""
    flat = x.reshape(len(x), -1)
    scores = flat@head.w.T + head.b
    k = scores.argmax(1)
    pred = head.labels[k]
    assert np.array_equal(pred, head.logits_h(flat).argmax(1))
    d = np.sqrt(np.maximum(0, (flat*flat).sum(axis=1)[:, None]-scores))
    upper = d[np.arange(len(x)), k]+rc[k]+rx
    lower = d-rc[None, :]-rx[:, None]
    lower[pred[:, None] == head.labels[None, :]] = np.inf
    gap = lower.min(axis=1)-upper
    out = dict(truncation_gap_positive=int((gap > 0).sum()),
               min_gap_after_truncation_allowance=float(gap.min()),
               predictions_fingerprint=fingerprint(pred), head_fingerprint=head.digest())
    return pred, out


def change(y, p, ref):
    return dict(changes=int((p != ref).sum()),
                corrected=int(((p == y) & (ref != y)).sum()),
                regressed=int(((p != y) & (ref == y)).sum()),
                changed_wrong=int(((p != ref) & (p != y) & (ref != y)).sum()))


def replay(data):
    # Compile all handcrafted prototypes before loading the development file.
    head = compile_head("paired", True)
    assert len(head.w) == 810
    centers = (head.w*.5).reshape(-1, 8, 24)
    xy, reveal = development(data)
    n = len(xy)
    z = np.concatenate([encode(xy, "paired").reshape(n, 8, 24), centers])
    invariants = check_operator(z)
    linear = linear_solve(z)
    assert abs(linear - z - branch(linear, "linear")).max() < 1.e-13
    metrics, predictions = {}, {}
    for key in ("bypass", "linear_limit", *MODES):
        if key in ("bypass", "linear_limit"):
            output = z if key == "bypass" else linear
            radius, trace = np.zeros(len(z)), {}
        else:
            output, radius, trace = solve(z, key)
            if key in ("linear", "no_anchor"):
                exact = linear if key == "linear" else np.zeros_like(z)
                err = np.linalg.norm((output-exact).reshape(len(z), -1), axis=1)
                assert np.all(err <= radius+1.e-13)
                trace["max_error_vs_closed_form"] = float(err.max())
        test_x = output[:n]
        delta = (test_x-z[:n]).reshape(n, -1)
        variation = delta-delta.mean(axis=0)
        norm_delta = float(np.linalg.norm(delta))
        m = dict(iteration=trace, relative_vs_bypass=rel(test_x, z[:n]),
                 relative_vs_linear_limit=rel(test_x, linear[:n]),
                 shift_min_l2=float(np.linalg.norm(delta, axis=1).min()),
                 shift_max_l2=float(np.linalg.norm(delta, axis=1).max()),
                 residual_fraction_after_best_constant=(
                     float(np.linalg.norm(variation)/norm_delta) if norm_delta else None),
                 feature_fingerprint=fingerprint(test_x), heads={})
        if key == "flow":
            m["inverse_max_error"] = float(abs(test_x-branch(test_x, key)-z[:n]).max())
        predictions[key] = {}
        for name in ("frozen", "recompiled"):
            if name == "frozen":
                current, rc = head, np.zeros(len(centers))
            else:
                current = PenHead("paired", output[n:].reshape(len(centers), -1), head.labels)
                rc = radius[n:]
            pred, detail = decide(current, test_x, radius[:n], rc)
            predictions[key][name] = pred
            m["heads"][name] = detail
        metrics[key] = m
    # No ground-truth labels are accessed by the forward pass or prototype compiler.
    y = reveal()
    for key, out in predictions.items():
        for name, p in out.items():
            detail = metrics[key]["heads"][name]
            detail.update(correct=int((p == y).sum()),
                          by_class_correct=[int(((p == i) & (y == i)).sum()) for i in range(10)])
            for ref in ("bypass", "linear_limit", "flow"):
                detail["vs_"+ref] = change(y, p, predictions[ref][name])
    return dict(scope="retrospective validation only", n=n, validation_sha256=DEV_SHA,
                counts=np.bincount(y, minlength=10).tolist(), numpy=np.__version__,
                authored_head=head.digest(), feature_shape=list(z.shape[1:]),
                protocol_sha256=hashlib.sha256((BASE/"PROTOCOL_ZH.md").read_bytes()).hexdigest(),
                sources={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         (BASE/"flow.py", BASE/"replay.py", BASE.parent/"pen_cell.py",
                          BASE.parent/"stem.py", BASE.parent/"hia_theta.py")},
                direct_weights=dict(frame_sha=fingerprint(E), rest=list(REST), dt=DT,
                                    scale=SCALE, gain=GAIN, depth=DEPTH, state=STATE.tolist(),
                                    drive=DRIVE.tolist(), tangent=tangent_matrix(8).tolist()),
                bounds=bounds(), conservative_bounds=LIMITS, checks=invariants, results=metrics)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dev", type=Path, help="directory containing validation_inputs.bin")
    args = p.parse_args()
    print(json.dumps(replay(args.dev), indent=2, sort_keys=True, allow_nan=False))
