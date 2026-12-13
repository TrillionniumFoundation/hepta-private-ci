"""NumPy-only inference for the frozen eight-arm model family, no training.

Weights and interpolation tables come from SHA-checked archived bytes. This
module does not import or execute the original Torch operators or launcher.
"""

import math

import numpy as np
from scipy.special import expit, logsumexp

RADIUS = .8
DURATION = 1.1107207345395915
NATIVE_RATE = .9411729963487588
CRITICAL_CURRENT = .28537425643360936
ARMS = ("plain_exact", "plain_RK4", "additive_native_RK4", "price_conjugate_exact",
        "plain_exact_short", "plain_exact_even", "tanh_tied_bias", "tanh_full_bias")


def parameter_shapes(arm):
    if arm.startswith("tanh_"):
        return {"state_bias": (37 if arm == "tanh_full_bias" else 1,),
                "input.weight": (37, 2), "recurrent.weight": (37, 37),
                "head.weight": (10, 74), "head.bias": (10,)}
    return {"input.weight": (24, 2), "input.bias": (24,),
            "recurrent.weight": (24, 48), "head.weight": (10, 96), "head.bias": (10,)}


def table(x, coefficients, scale):
    coordinate = np.clip(np.asarray(x, dtype=np.float64) * scale, 0., 1024.)
    index = np.minimum(coordinate.astype(np.int64), 1023)
    t = (coordinate - index)[..., None]
    c = np.asarray(coefficients, dtype=np.float64)[index]
    return c[..., 0] + t*(c[..., 1] + t*(c[..., 2] + t*c[..., 3]))


def flow(p, q, drive, duration):
    y = drive * duration**2
    small = np.abs(y) < 1e-4
    root = np.sqrt(np.where(small, 1., np.abs(drive)))
    angle = duration * root
    c = np.where(drive >= 0, np.cos(angle), np.cosh(angle))
    s = np.where(drive >= 0, np.sin(angle), np.sinh(angle)) / root
    cs = np.zeros_like(drive, dtype=np.float64)
    ss = np.zeros_like(drive, dtype=np.float64)
    for k in range(7):
        cs += (-y)**k / math.factorial(2*k)
        ss += duration * (-y)**k / math.factorial(2*k+1)
    c, s = np.where(small, cs, c), np.where(small, ss, s)
    new_p, new_q = c*p + drive*s*q, c*q - s*p
    norm = np.hypot(new_p, new_q)
    if not np.isfinite(norm).all() or np.any(norm <= 0):
        raise ArithmeticError("invalid independent canonical-flow normalization")
    return new_p/norm, new_q/norm


def phase_velocity(phi, drive, native=None):
    s2, c2 = np.sin(phi/2)**2, np.cos(phi/2)**2
    if native is None:
        return 2*(s2 + c2*drive)
    prices = table(RADIUS*c2, native, 1024/RADIUS)
    return NATIVE_RATE*2*(s2 + c2*(drive + CRITICAL_CURRENT + .4*prices[..., 1] - .2*prices[..., 0]))


def rk4_phase(phi, drive, steps, native=None):
    step = DURATION / steps
    for _ in range(steps):
        a = phase_velocity(phi, drive, native)
        b = phase_velocity(phi + step*a/2, drive, native)
        c = phase_velocity(phi + step*b/2, drive, native)
        d = phase_velocity(phi + step*c, drive, native)
        phi = phi + step*(a + 2*b + 2*c + d)/6
    return phi


def standardize_observations(raw, mean, std):
    """Reproduce the registered FP32 input normalization, then use FP64 math."""
    x = np.asarray(raw, dtype=np.float32).reshape(-1, 8, 2)
    x = (x - np.asarray(mean, dtype=np.float32)) / np.asarray(std, dtype=np.float32)
    return x.astype(np.float64)


def forward(arm, weights, x, native, inverse, steps=23):
    x = np.asarray(x, dtype=np.float64)
    w = {k: np.asarray(v, dtype=np.float64) for k, v in weights.items()}
    n = len(x)
    phase_norm_error = 0.
    all_drives = []
    if arm.startswith("tanh_"):
        state = np.zeros((n, 37)); total = np.zeros_like(state)
        for j in range(8):
            state = np.tanh(x[:, j] @ w["input.weight"].T + state @ w["recurrent.weight"].T + w["state_bias"])
            total += state
        raw_features = np.concatenate((total/8, state), axis=1)
    else:
        p, q = np.zeros((n, 24)), np.ones((n, 24))
        phi = np.zeros_like(p)
        message = np.zeros((n, 48)); total = np.zeros_like(message)
        for j in range(8):
            current = x[:, j] @ w["input.weight"].T + w["input.bias"] + message @ w["recurrent.weight"].T
            drive = 1.4*expit(current) - .2
            all_drives.append(drive)
            if arm in ("plain_RK4", "additive_native_RK4"):
                phi = rk4_phase(phi, drive, steps, native if arm == "additive_native_RK4" else None)
                sine, cosine = np.sin(phi), np.cos(phi)
                message = np.concatenate((sine, cosine-1), axis=1)
            else:
                p, q = flow(p, q, drive, .2 if arm == "plain_exact_short" else DURATION)
                z = q*q
                sine, cosine = 2*p*q, q*q-p*p
                first = 4*z*(1-z) if arm == "plain_exact_even" else sine
                second = (2*table(z, inverse, 1024)[..., 0]/RADIUS - 2
                          if arm == "price_conjugate_exact" else 2*z-2)
                message = np.concatenate((first, second), axis=1)
            phase_norm_error = max(phase_norm_error, float(np.max(np.abs(sine*sine+cosine*cosine-1))))
            total += message
        raw_features = np.concatenate((total/8, message), axis=1)
    centered = raw_features - raw_features.mean(axis=1, keepdims=True)
    features = centered / np.sqrt(np.mean(centered*centered, axis=1, keepdims=True) + 1e-5)
    logits = features @ w["head.weight"].T + w["head.bias"]
    if not np.isfinite(logits).all():
        raise ArithmeticError("nonfinite independent inference")
    diagnostics = {"max_phase_norm_error": phase_norm_error if not arm.startswith("tanh_") else None,
                   "feature_layer_norm_mean_error": float(np.max(np.abs(features.mean(axis=1))))}
    if all_drives:
        drives = np.stack(all_drives, axis=1)
        diagnostics["drive_range"] = [float(drives.min()), float(drives.max())]
    return logits, features, diagnostics


def score(logits, labels):
    logits = np.asarray(logits, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    if logits.shape != (len(labels), 10) or not np.isfinite(logits).all():
        raise ValueError("invalid classifier logits")
    pred = logits.argmax(axis=1)
    correct = int(np.sum(pred == labels))
    loss = float(np.mean(logsumexp(logits, axis=1) - logits[np.arange(len(labels)), labels]))
    return {"n": len(labels), "correct": correct, "accuracy": correct/len(labels), "cross_entropy": loss}


def feature_spectrum(features):
    features = np.asarray(features, dtype=np.float64)
    centered = features - features.mean(axis=0)
    eigenvalues = np.maximum(np.linalg.eigvalsh(centered.T @ centered), 0)[::-1]
    total = float(eigenvalues.sum())
    return {"effective_rank": float(total**2/np.sum(eigenvalues**2)) if total else 0.,
            "eigenvalues": eigenvalues.tolist()}
