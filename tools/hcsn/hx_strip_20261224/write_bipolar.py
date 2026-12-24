"""One paired-moment edit to the entire 36 x 32 trainable matrix. No encoder gradients."""

from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from av_bipolar import AVBipolarMemory
import roll_channel as ch
import roll_switch as sw
import roll_fisher as field
from roll_decision import save


@torch.no_grad()
def features(views):
    return [
        AVBipolarMemory.encode_key(torch.from_numpy(v).flatten(0, 1))[0].numpy().reshape(v.shape)
        for v in views
    ]


def write(views, ridge_factor, mult):
    """Assumes diagonal training pairs. No other splits are accepted as input."""
    if len(views) != 2 or not (0 < ridge_factor < np.inf and 0 < mult < np.inf):
        raise ValueError("two training signals and a positive edit strength")
    for x, d in zip(views, (36, 32)):
        if x.shape != (168, 6, 8, d) or not np.isfinite(x).all():
            raise ValueError("training group dimensions")
    raw = [np.asarray(x, dtype=np.float64) for x in views]
    encoded = features(raw)
    u, sd = field.prepare(*encoded)
    z = field.design(*u)
    h, c = field.stats(z)
    reg = float(ridge_factor * h.trace() / len(c))
    if not reg > 0:
        raise ValueError("no training variation")
    w, err = field.quadratic(h, c, reg)
    w = (mult * w).reshape(36, 32) / np.outer(*sd)
    return w, err


def build():
    raw, g, u, t = ch.material()
    rows = ch.read()
    label = ch.select(rows, "write")["bipolar"]
    assert label == AVBipolarMemory._family
    selected = rows[label]["write"]
    i, j = selected["option"]
    # The two constants were selected by validation. Only training data enters the solve.
    matrix, err = write([v[:168] for v in raw], field.RIDGE[i], field.MULT[j])
    held = features([v[168:] for v in raw])
    s = field.reapply(held, matrix)
    val = sw.loss(s[g == 1], t[0, g == 1], 1, "set")
    assert abs(val - selected["val"]) < 1e-10
    fit = np.load(ch.cache(label, "write"), allow_pickle=False)
    assert sha256(fit.tobytes()).hexdigest() == selected["digest"]
    diff = float(abs(fit - s[g > 1]).max())
    assert diff < 1e-10
    record = dict(
        name=label,
        source=sw.read("roll_view_stats")["source"],
        option=[i, j],
        ridge=field.RIDGE[i],
        multiplier=field.MULT[j],
        residual=err,
        validation=val,
        reference_error=diff,
        matrix=matrix.tolist(),
        weights=sha256(matrix.astype("<f8").tobytes()).hexdigest(),
    )
    print({k: v for k, v in record.items() if k != "matrix"})
    save("bipolar", record)


if __name__ == "__main__":
    torch.set_num_threads(1)
    build()
