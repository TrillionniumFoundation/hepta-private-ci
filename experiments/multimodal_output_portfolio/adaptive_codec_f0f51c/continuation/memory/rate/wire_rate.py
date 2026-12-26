"""Header-aware fixed-width coding. No per-person state is installed at the receiver."""

import numpy as np
import packet

from allocate import CODES, SHAPE


def expand(x):
    return np.unpackbits(x, axis=1, bitorder="little")


def contract(x):
    return np.packbits(x, axis=1, bitorder="little")


def encode(plan, frame):
    words = plan.codes(frame)
    payload = np.zeros((len(frame), plan.budget), dtype="u1")
    if plan.kind == "G":
        payload[:, :24] = expand(np.rint(frame.mean((1, 2))).astype("u1"))
    values = (words[:, plan.slots] >> plan.shifts) & 1
    payload[:, plan.used - values.shape[1] : plan.used] = values
    return payload


def decode(plan, bits, raw=False):
    n = len(bits)
    if (
        bits.dtype != np.uint8
        or bits.shape != (n, plan.budget)
        or bits[:, plan.used :].any()
        or bits.max() > 1
    ):
        raise ValueError("payload")
    dc = contract(bits[:, :24]) if plan.kind == "G" else None
    v = bits[:, plan.used - len(plan.slots) : plan.used].astype(np.int32) << plan.shifts
    y = np.add.reduceat(v, np.flatnonzero(plan.shifts == 0), axis=1)
    x = plan.image(y, dc)
    return x if raw else packet.byte(x)


def reconstruct(plan, frame):
    bits = encode(plan, frame)
    image = decode(plan, bits)
    error = np.square(image.astype(float) - frame).mean((1, 2, 3))
    return bits, image, error


def visual(plans, frame, mode):
    if mode in CODES:
        return contract(encode(plans[(mode, 384)], frame))
    if mode != "route":
        raise ValueError("unknown visual mode")
    codes = []
    errors = []
    for k in CODES:
        bits, _, loss = reconstruct(plans[k, 382], frame)
        codes.append(bits)
        errors.append(loss)
    fixed = packet.byte(plans["D", 382].fixed)
    errors.append(np.square(fixed.astype(float) - frame).mean((1, 2, 3)))
    codes.append(np.zeros((len(frame), 382), dtype="u1"))
    selected = np.argmin(errors, axis=0)
    header = (selected[:, None] >> np.arange(2)) & 1
    payload = np.stack(codes)[selected, np.arange(len(frame))]
    return contract(np.hstack((header.astype("u1"), payload)))


def restore(plans, x, mode):
    if x.shape != (len(x), 48) or x.dtype != np.uint8:
        raise ValueError("wire")
    u = expand(x)
    if mode in CODES:
        return decode(plans[mode, 384], u), np.full(len(x), CODES.index(mode))
    if mode != "route":
        raise ValueError("unknown mode")
    selected = u[:, 0] + 2 * u[:, 1]
    out = np.empty((len(x), *SHAPE), dtype="u1")
    for i, k in enumerate(CODES):
        where = selected == i
        if where.any():
            out[where] = decode(plans[k, 382], u[where, 2:])
    if u[selected == 3, 2:].any():
        raise ValueError("nonzero padding")
    out[selected == 3] = packet.byte(plans["D", 382].fixed)
    return out, selected


def join(b, x):
    body = packet.pack(b, None, "short")
    if x.shape != (len(b), 48) or x.dtype != np.uint8:
        raise ValueError("picture width")
    return tuple(q + r.tobytes() for q, r in zip(body, x, strict=True))


def open_packet(plans, wire, mode):
    rows = packet.rows(wire, 64)
    b = packet.unpack(tuple(t[:16] for t in wire), "short")[0]
    img, which = restore(plans, rows[:, 16:], mode)
    return b, img, which
