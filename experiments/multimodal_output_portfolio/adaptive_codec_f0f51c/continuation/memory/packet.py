"""Fixed causal state packets. Only shared weights, constants and packets reach emit()."""

import numpy as np
import torch
import torch.nn.functional as F
from boundary import LOW, SPAN
from quantize_ieo import render

LENGTH = {"double": 64, "short": 16, "original": 3136, "fine": 3088, "rgb": 64, "y": 64}
YUV = np.array(
    [[0.299, 0.587, 0.114], [-0.168736, -0.331264, 0.5], [0.5, -0.418688, -0.081312]]
)
INV = np.linalg.inv(YUV)
SHIFT = np.array([0, 127.5, 127.5])


def byte(x, scale=255):
    return np.rint(x * (scale / 255)).clip(0, scale).astype("u1")


def pool(rgb, k):
    s = 32 // k
    return rgb.reshape(len(rgb), k, s, k, s, -1).mean((2, 4))


def zoom(v):
    if v.shape[1] != v.shape[2]:
        raise ValueError("non-square grid")
    x = ((np.arange(32) + 0.5) * v.shape[1] / 32 - 0.5).clip(0, v.shape[1] - 1)
    lo, hi = np.floor(x).astype(int), np.ceil(x).astype(int)
    t = (x - lo)[None, :, None, None]
    v = v[:, lo] * (1 - t) + v[:, hi] * t
    t = t.swapaxes(1, 2)
    return v[:, :, lo] * (1 - t) + v[:, :, hi] * t


def image_code(frame, kind):
    n = len(frame)
    if frame.dtype != np.uint8 or frame.shape != (n, 32, 32, 3):
        raise ValueError("invalid raw frame")
    if kind == "rgb":
        return byte(pool(frame, 4)).reshape(n, 48)
    if kind == "y":
        a = byte(pool(frame, 8) @ YUV[0], 31).reshape(n, 64)
        y = np.packbits(
            ((a[..., None] >> np.arange(5, dtype="u1")) & 1).reshape(n, 320),
            axis=1,
            bitorder="little",
        )
        uv = byte(pool(frame, 2) @ YUV[1:].T + SHIFT[1:]).reshape(n, 8)
        return np.hstack((y, uv))
    if kind in ("original", "fine"):
        return frame.reshape(n, -1)
    raise ValueError("unknown image codec")


def image_decode(v, kind):
    n = len(v)
    if kind == "rgb":
        return byte(zoom(v.reshape(n, 4, 4, 3)))
    if kind == "y":
        a = np.unpackbits(v[:, :40], axis=1, bitorder="little").reshape(n, 8, 8, 5)
        y = zoom((a @ (1 << np.arange(5)))[..., None] * (255 / 31))
        uv = zoom(v[:, 40:].reshape(n, 2, 2, 2))
        return byte((np.concatenate((y, uv), axis=-1) - SHIFT) @ INV.T)
    if kind in ("original", "fine"):
        return v.reshape(n, 32, 32, 3).copy()
    raise ValueError("unknown image codec")


def start(model, observed):
    x = torch.as_tensor(observed, dtype=torch.float64)
    grant = torch.zeros(len(x), dtype=torch.long)
    return (
        (
            LOW
            + SPAN
            * model.encode(torch.cat((x, F.one_hot(grant, 3).to(x)), 1)).sigmoid()
        )
        .detach()
        .numpy()
    )


def check(b):
    if (
        b.ndim != 2
        or b.shape[1] != 8
        or not len(b)
        or not np.all((b >= LOW) & (b <= LOW + SPAN))
    ):
        raise ValueError("bad boundary")


def pack(b, frame, kind):
    check(b)
    if kind not in LENGTH:
        raise ValueError("unknown encoding")
    if kind in ("original", "double"):
        x = b.astype("<f8", order="C").view("u1")
    else:
        x = np.rint((b - LOW) * (65535 / SPAN)).astype("<u2", order="C").view("u1")
    if kind in ("double", "short"):
        if frame is not None:
            raise ValueError("unexpected reference")
    else:
        x = np.hstack((x, image_code(frame, kind)))
    if x.shape != (len(b), LENGTH[kind]):
        raise ValueError("wrong packed dimensions")
    return tuple(row.tobytes() for row in x)


def rows(packets, width):
    if not packets or any(type(p) is not bytes or len(p) != width for p in packets):
        raise ValueError("invalid packet length or type")
    return np.frombuffer(b"".join(packets), dtype="u1").reshape(-1, width)


def unpack(packets, kind):
    if kind not in LENGTH:
        raise ValueError("unknown decoding")
    x = rows(packets, LENGTH[kind])
    if kind in ("original", "double"):
        b = x[:, :64].copy().view("<f8")
        size = 64
    else:
        b = LOW + SPAN * (x[:, :16].copy().view("<u2").astype(np.float64) / 65535)
        size = 16
    check(b)
    frame = None if size == x.shape[1] else image_decode(x[:, size:], kind)
    return b, frame


def heads(model, b):
    check(b)
    return model.emit(model.core.advance(torch.from_numpy(b), 1)[0])


@torch.inference_mode()
def emit(model, template, packets, kind):
    b, anchor = unpack(packets, kind)
    return render(heads(model, b), template, anchor)
