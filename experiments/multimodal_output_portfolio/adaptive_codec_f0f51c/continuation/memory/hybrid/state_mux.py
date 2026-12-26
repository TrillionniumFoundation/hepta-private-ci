"""A 512-bit state with an embedded two-bit choice of visual basis."""

import numpy as np
import packet as p
import wire_rate as w
from boundary import LOW, SPAN

OPTIONS = ("P", "G", "y", "rgb")
TOP = np.array([32767, 32767, 65535, 65535, 65535, 65535, 65535, 65535], dtype="<u2")


def choose(costs):
    if (
        costs.dtype != np.int64
        or costs.ndim != 2
        or costs.shape[1] != 4
        or not ((costs >= 0) & (costs <= 3072 * 255 * 255)).all()
    ):
        raise ValueError("invalid reconstruction costs")
    return costs.argmin(1).astype("u1")


def encode_images(plans, frames):
    encoded = []
    errors = []
    for mode in OPTIONS:
        if mode in ("P", "G"):
            data = w.visual(plans, frames, mode)
            img = w.restore(plans, data, mode)[0]
        else:
            data = p.image_code(frames, mode)
            img = p.image_decode(data, mode)
        errors.append(np.square(img.astype(np.int64) - frames).sum((1, 2, 3)))
        encoded.append(data)
    costs = np.stack(errors, axis=1)
    return np.stack(encoded, axis=1), costs, choose(costs)


def write(b, which, data):
    p.check(b)
    if (
        which.dtype != np.uint8
        or which.shape != (len(b),)
        or (which > 3).any()
        or data.shape != (len(b), 48)
        or data.dtype != np.uint8
    ):
        raise ValueError("bad state")
    words = np.rint((b - LOW) * (TOP.astype(float) / SPAN)).astype("<u2", order="C")
    words[:, 0] |= (which.astype("<u2") & 1) << 15
    words[:, 1] |= (which.astype("<u2") >> 1) << 15
    body = words.view("u1")
    return tuple(row.tobytes() for row in np.hstack((body, data)))


def read(plans, wire):
    payload = p.rows(wire, 64)
    words = payload[:, :16].copy().view("<u2")
    which = ((words[:, 0] >> 15) + 2 * (words[:, 1] >> 15)).astype("u1")
    b = LOW + SPAN * ((words & TOP).astype(float) / TOP)
    p.check(b)
    rec = images(plans, which, payload[:, 16:])
    return b, rec, which


def images(plans, which, payload):
    rec = np.empty((len(which), 32, 32, 3), dtype="u1")
    for i, mode in enumerate(OPTIONS):
        sel = which == i
        if not sel.any():
            continue
        x = payload[sel]
        if mode in ("P", "G"):
            rec[sel] = w.restore(plans, x, mode)[0]
        else:
            rec[sel] = p.image_decode(x, mode)
    return rec


def video_bound(known, recon, actual, radii):
    # Inputs are byte pixels, with a separate candidate axis on 'actual'.
    ref = known.reshape(len(known), -1).astype(float)
    delivered = recon.reshape(len(known), -1).astype(float)
    options = actual.reshape(len(known), 4, -1).astype(float)
    bias = np.square(delivered - ref).mean(1)[:, None] - np.square(
        options - ref[:, None]
    ).mean(2)
    slope = 2 * np.sqrt(np.square(options - delivered[:, None]).mean(2))
    value = np.maximum(bias + radii[:, None] * slope, 0)
    return value / (255**2 * 0.0025 + value)


def gross(quality):
    return quality.sum(-1) / 8 + quality.min(-1) / 2


def regret(visible, chosen, outputs, target, qualities, selected):
    """Bound each alternative for observed radii *after* all options have rendered."""
    known = visible.astype(float)
    residual = target.astype(float) - known[:, None]
    d0 = np.sqrt(np.square(residual[:, 4]).mean((1, 2, 3)))
    dv = np.sqrt(np.square(residual[:, :4]).mean((1, 2, 3, 4)))
    still = video_bound(
        visible, chosen.image, np.stack([v.image for v in outputs], axis=1), d0
    )
    motion = video_bound(
        np.repeat(visible[:, None], 4, axis=1),
        chosen.video,
        np.stack([v.video for v in outputs], axis=1),
        dv,
    )
    bound = (still + motion) / 8 + np.maximum(still, motion) / 2
    gain = gross(qualities) - gross(selected)[:, None]
    if np.max(gain - bound) > 2e-14:
        raise ArithmeticError("regret certificate")
    err = bound.max(1)
    return np.exp(-4 * gross(selected)) * (-np.expm1(-4 * err)) / 4
