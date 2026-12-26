"""Synthetic operator experiment. No checkpoint, trading return, simulator or LLM call."""
import json

import numpy as np

if __package__:
    from .wsp4vla import protected_delta
else:
    from wsp4vla import protected_delta


def gradient_baselines(w, x, c):
    # Half the protected ridge objective. The trace upper-bounds the Hessian's
    # largest eigenvalue, but a full eigensolve gives GD a tighter fixed step.
    d = x.shape[1]
    norms = np.sort(np.linalg.norm(x, axis=1))
    ridge = norms[(len(norms)-1)//2] ** 2
    h = x.T @ x + 2 * (c.T @ c) + ridge * np.eye(d)
    eig = np.linalg.eigvalsh(h)
    step = 2 / (eig[0] + eig[-1])
    delta_t = np.zeros_like(w.T)
    residual = (c-x) @ w.T
    for i in range(1, 129):
        grad = x.T @ (x @ delta_t - residual) + 2*c.T @ (c @ delta_t) + ridge * delta_t
        delta_t -= step * grad
        if i in (1, 8, 128):
            yield f"gd_{i:03}", delta_t.T.copy()


def outcomes(seed, mode):
    rng = np.random.default_rng(seed)
    w = rng.normal(size=(4, 12)) / np.sqrt(12)
    other = rng.normal(size=w.shape) / np.sqrt(12)

    def views(n):
        clean = rng.normal(size=(n, 12))
        shifted = clean.copy()
        if mode == "shear":
            shifted[:, 0] += 1.5 * clean[:, 1]
        else:
            shifted[:, 0] = rng.normal(size=n)
        return clean, shifted

    c, x = views(64)
    ref = dict(precision="reference")
    edited = protected_delta(w, x, c, **ref)
    random = rng.normal(size=w.shape)
    random *= np.linalg.norm(edited) / np.linalg.norm(random)
    edits = {
        "base": np.zeros_like(w),
        "protected_fp64": edited,
        "paper_fp16": protected_delta(w, x, c),
        "no_protection": protected_delta(w, x, c, protection=0., **ref),
        "shuffled": protected_delta(w, x, c[rng.permutation(len(c))], **ref),
        "random_same_norm": random,
        "copy_other_weight_delta": protected_delta(other, x, c, **ref),
        **dict(gradient_baselines(w, x, c)),
    }
    clean, shifted = views(512)
    target = clean @ w.T
    values = {}
    for name, delta in edits.items():
        shifted_error = np.mean((shifted @ (w+delta).T - target) ** 2)
        clean_drift = np.mean((clean @ delta.T) ** 2)
        values[name] = [shifted_error, clean_drift, shifted_error + 2*clean_drift]
    return values


def main():
    result = {"scope": "synthetic matched linear views, not policy rollouts",
              "seeds": [0, 31], "calibration_pairs": 64, "independent_test_pairs": 512,
              "input_dim": 12, "output_dim": 4, "bootstraps": 20000, "bootstrap_seed": 100,
              "interval": "paired percentile 95%, pointwise, across seeds",
              "metrics": ["shifted_mse", "clean_drift_mse", "loss_shifted_plus_twice_clean"]}
    draws = np.random.default_rng(100).integers(32, size=(20000, 32))
    for mode in ("shear", "erased_feature"):
        scores = [outcomes(s, mode) for s in range(32)]
        data = {k: np.array([x[k] for x in scores]) for k in scores[0]}
        table = {}
        for k, v in data.items():
            diff = v[:, 2] - data["protected_fp64"][:, 2]
            ci = np.quantile(diff[draws].mean(axis=1), [.025, .975])
            table[k] = {"mean": v.mean(axis=0).round(10).tolist(),
                        "excess_loss_vs_protected": round(float(diff.mean()), 10),
                        "paired_95pct": ci.round(10).tolist()}
        result[mode] = table
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
