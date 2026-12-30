"""Recovery implementation. Run 24 complete layers for each isolated snapshot."""
from hashlib import sha256
from types import SimpleNamespace
import numpy as np
from tools.hcsn.grounded_stem_20261230 import plastic_fast as f
from tools.hcsn.grounded_stem_20261230 import scale_replay as r

o = f.o
require = f.require


def build(mother, t):
    f.valid_table(t)
    # Materialize a read-only replacement through the same permitted 8x4 window.
    patch = np.array(t.T, dtype="<f4", order="C", copy=True)
    require(patch.nbytes == 128, "patch")
    raw = f.bytes_of(mother.w[f.OUT])
    pieces = []
    for i, (lo, hi, _, _) in enumerate(mother.protected):
        pieces.append(raw[lo:hi])
        if i < 8:
            pieces.append(f.bytes_of(patch[i]))
    w = np.frombuffer(b"".join(pieces), dtype="<f4").reshape(mother.w[f.OUT].shape)
    state = mother._view(w)
    return state, mother.check(state, t)


def decode(state, hidden):
    require(hidden.shape == (4, 1024) and hidden.dtype.str == "<f4", "readout shape")
    require(np.isfinite(hidden).all(), "nonfinite")
    raw = (hidden[:, o.DST].astype(float) - state.initial[:, o.DST]) / state.factor
    t = np.rint(raw).astype(np.int64)
    error = float(np.max(np.abs(raw-t)))
    require(error < .25 and np.array_equal(t, state.table), "controller readout")
    return t, error, sha256(hidden.tobytes(order="C")).hexdigest()


def separate(state):
    return o.dense_history(state.w, state.config, state.x[:, None])[:, 0]


def pair(left, right):
    a, b = left.w, right.w
    cfg = left.config
    require(cfg is right.config and cfg.layers == 24 and cfg.width == 1024
            and left.x is right.x and left.initial is right.initial
            and left.factor == right.factor and not left.x.flags.writeable
            and not left.initial.flags.writeable, "unexpected input relationship")
    require(a.keys() == b.keys() and f.OUT == "blocks.0.out.weight"
            and a[f.OUT] is not b[f.OUT], "unexpected edited matrix")
    for k in a:
        require(not a[k].flags.writeable and not b[k].flags.writeable
                and (k == f.OUT or a[k] is b[k]), "shared trunk mismatch")
    first = SimpleNamespace(layers=1, width=cfg.width, rms_eps=cfg.rms_eps,
                            effective_residual_scale=cfg.effective_residual_scale)
    h = np.concatenate([o.dense_history(s.w, first, s.x[:, None]) for s in (left, right)], axis=0)
    shape = (8, 1, cfg.width)
    require(h.shape == shape, "context shape")
    for layer in range(1, 24):
        def linear(name, x):
            key = f"blocks.{layer}.{name}"
            return x @ a[key+".weight"].T + a[key+".bias"]
        z = h.reshape(-1, cfg.width)
        z = z / np.sqrt((z*z).mean(axis=1, keepdims=True) + cfg.rms_eps)
        flow = r.flow(linear("drive", z).reshape(shape), linear("time", z).reshape(shape))
        gate = r.sigmoid(linear("gate", z))
        h += cfg.effective_residual_scale * linear(
            "out", gate * (6 * (flow.reshape(z.shape) - .375))).reshape(shape)
    return h[:4, 0], h[4:, 0]


def exact(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and np.array_equal(a, b) and a.tobytes() == b.tobytes()


def controls(mother, parent, proposal):
    from dataclasses import replace
    from types import MappingProxyType
    child, _ = build(mother, proposal)
    a, b = pair(child, parent)
    y, x = pair(parent, child)
    require(exact(a, x) and exact(b, y) and exact(a, separate(child))
            and exact(b, separate(parent)) and not exact(a, b), "batch permutation")
    # A value-identical but separately owned later matrix cannot be fused.
    key = "blocks.1.out.weight"
    weights = MappingProxyType({**parent.w, key:f.immutable(parent.w[key])})
    try:
        pair(child, replace(parent, w=weights))
    except ValueError:
        return dict(swapped=True, independent=True, distinct_later_object_rejected=True)
    raise ValueError("accepted unshared trunk")
