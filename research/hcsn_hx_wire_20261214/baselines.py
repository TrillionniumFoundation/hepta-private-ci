"""NumPy temporal baselines. Each run returns logits, features, gradients, stats.

Inputs have shape (batch, time, d), and dy is the external derivative of
a scalar objective with respect to the logits. No extra batch averaging is
applied to that derivative. The LIF spike uses a surrogate only in reverse.
"""

from functools import lru_cache

import numpy as np


def init(kind, d, h, k, rng):
    """Initialize all trainable arrays using a numpy.random.Generator."""
    params = {
        "input": rng.normal(0, d**-0.5, (d, h)),
        "offset": np.zeros(h),
        "out": rng.normal(0, (2 * h) ** -0.5, (2 * h, k)),
        "bias": np.zeros(k),
    }
    if kind in ("tanh", "lif"):
        q, r = np.linalg.qr(rng.normal(size=(h, h)))
        params["rec"] = q * np.sign(r.diagonal()) * (0.9 if kind == "tanh" else 0.5)
        if kind == "lif":
            params["offset"].fill(0.1)
    elif kind in ("transformer", "wide"):
        a, f = (max(1, h // 4), max(1, h // 4)) if kind == "transformer" else (h, 2 * h)
        params.update(
            qkv=rng.normal(0, h**-0.5, (h, 3 * a)),
            proj=rng.normal(0, a**-0.5, (a, h)),
            ff1=rng.normal(0, h**-0.5, (h, f)),
            ff2=rng.normal(0, f**-0.5, (f, h)),
        )
    else:
        raise ValueError(f"Unknown baseline {kind!r}")
    return params


def _readout(y, params, dy):
    features = np.concatenate((y.mean(axis=1), y[:, -1]), axis=1)
    logits = features @ params["out"] + params["bias"]
    if dy is None:
        return logits, features, None, None
    if dy.shape != logits.shape:
        raise ValueError("dy and logits must have the same shape")
    grads = {"out": features.T @ dy, "bias": dy.sum(axis=0)}
    dmean, dlast = np.split(dy @ params["out"].T, 2, axis=1)
    dz = np.broadcast_to((dmean / y.shape[1])[:, None], y.shape).copy()
    dz[:, -1] += dlast
    return logits, features, grads, dz


def _product(a, b):
    """Sum outer products over the batch and time axes."""
    return a.reshape(-1, a.shape[-1]).T @ b.reshape(-1, b.shape[-1])


def _recurrent(kind, params, x, dy):
    inputs = x @ params["input"] + params["offset"]
    batch, steps, h = inputs.shape
    states = np.zeros((batch, steps + 1, h))
    lif = kind == "lif"
    leak = 0.75
    if lif:
        residual = np.zeros((batch, h))
        voltage = np.empty_like(inputs)
    for t in range(steps):
        u = inputs[:, t] + states[:, t] @ params["rec"]
        if lif:
            voltage[:, t] = u + leak * residual
            states[:, t + 1] = voltage[:, t] >= 1.0
            residual = voltage[:, t] - states[:, t + 1]
        else:
            states[:, t + 1] = np.tanh(u)

    y = states[:, 1:]
    stats = {"spike_rate": float(y.mean())} if lif else {}
    logits, features, grads, dz = _readout(y, params, dy)
    if grads is not None:
        du = np.empty_like(inputs)
        dprev = np.zeros((batch, h))
        dres = np.zeros((batch, h))
        for t in reversed(range(steps)):
            ds = dz[:, t] + dprev
            if lif:
                # d(voltage - spike) includes the surrogate reset derivative.
                slope = np.maximum(0, 1 - np.abs(voltage[:, t] - 1.0))
                du[:, t] = dres + (ds - dres) * slope
                dres = leak * du[:, t]
            else:
                du[:, t] = ds * (1 - y[:, t] ** 2)
            dprev = du[:, t] @ params["rec"].T
        grads["rec"] = _product(states[:, :-1], du)
        grads["input"] = _product(x, du)
        grads["offset"] = du.sum(axis=(0, 1))
    return logits, features, grads, stats


@lru_cache(maxsize=32)
def _positions(steps, h):
    # Fixed frequencies, independent of the examples and their lengths.
    phase = np.arange(steps)[:, None] * np.geomspace(0.2, 2.6, (h + 1) // 2)
    return np.stack((np.sin(phase), np.cos(phase)), axis=-1).reshape(steps, -1)[:, :h]


def _normalize(x):
    z = x - x.mean(axis=-1, keepdims=True)
    inv = 1 / np.sqrt((z * z).mean(axis=-1, keepdims=True) + 1e-5)
    return z * inv, inv


def _norm_grad(dy, y, inv):
    return inv * (
        dy - dy.mean(axis=-1, keepdims=True) - y * (dy * y).mean(axis=-1, keepdims=True)
    )


def _split_heads(values, heads):
    b, t, width = values.shape
    return values.reshape(b, t, heads, width // heads).swapaxes(1, 2)


def _join_heads(values):
    b, heads, t, width = values.shape
    return values.swapaxes(1, 2).reshape(b, t, heads * width)


def _transformer(kind, params, x, dy):
    steps, h = x.shape[1], params["offset"].size
    heads = 4 if kind == "wide" and h % 4 == 0 else 1
    tokens = x @ params["input"] + params["offset"] + _positions(steps, h)
    first, inv1 = _normalize(tokens)
    q, k, v = (
        _split_heads(a, heads) for a in np.split(first @ params["qkv"], 3, axis=-1)
    )
    scale = q.shape[-1] ** -0.5
    scores = (q @ k.swapaxes(-2, -1)) * scale
    weights = np.exp(scores - scores.max(axis=-1, keepdims=True))
    weights /= weights.sum(axis=-1, keepdims=True)
    attended = _join_heads(weights @ v)
    residual = tokens + attended @ params["proj"]
    second, inv2 = _normalize(residual)
    a = second @ params["ff1"]
    # Tanh approximation of GELU, differentiated as implemented.
    c = np.sqrt(2 / np.pi)
    gate = np.tanh(c * a * (1 + 0.044715 * a * a))
    hidden = 0.5 * a * (1 + gate)
    y, inv3 = _normalize(residual + hidden @ params["ff2"])
    logits, features, grads, dz = _readout(y, params, dy)
    if grads is not None:
        dskip = _norm_grad(dz, y, inv3)
        grads["ff2"] = _product(hidden, dskip)
        da = (dskip @ params["ff2"].T) * 0.5 * (
            1 + gate + a * (1 - gate * gate) * c * (1 + 3 * 0.044715 * a * a)
        )
        grads["ff1"] = _product(second, da)
        dr = dskip + _norm_grad(da @ params["ff1"].T, second, inv2)
        grads["proj"] = _product(attended, dr)
        dc = _split_heads(dr @ params["proj"].T, heads)
        dv = weights.swapaxes(-2, -1) @ dc
        dw = dc @ v.swapaxes(-2, -1)
        ds = scale * weights * (dw - (weights * dw).sum(axis=-1, keepdims=True))
        dq, dk = ds @ k, ds.swapaxes(-2, -1) @ q
        dqkv = np.concatenate([_join_heads(b) for b in (dq, dk, dv)], axis=-1)
        grads["qkv"] = _product(first, dqkv)
        dtokens = dr + _norm_grad(dqkv @ params["qkv"].T, first, inv1)
        grads["input"] = _product(x, dtokens)
        grads["offset"] = dtokens.sum(axis=(0, 1))
    return logits, features, grads, {}


def run(kind, params, X, dy=None):
    """Forward pass, optionally with an external logit gradient for the VJP."""
    if kind in ("lif", "tanh"):
        return _recurrent(kind, params, X, dy)
    if kind in ("transformer", "wide"):
        return _transformer(kind, params, X, dy)
    raise ValueError(f"Unknown baseline {kind!r}")
