"""A framed model message. Each direction uses the last version shared by its two ends."""
import numpy as np

from .....data import require
from ...context.explore import pack, unpack


def editable(base):
    return base & (base.sum(axis=1) > 1)[:, None]


def encode(mode, base, live):
    require(mode in ("F", "D") and base.shape == live.shape == (9, 18)
            and base.dtype == live.dtype == bool, "candidate mask")
    require(not (live & ~base).any() and live.any(axis=1).all(), "monotone, nonempty rows")
    if mode == "F":
        return pack(live)
    if np.array_equal(live, base):
        return b""
    return np.packbits((~live)[editable(base)]).tobytes()


def decode(mode, base, data):
    if mode == "F":
        live = unpack(data)
    else:
        live = base.copy()
        if data:
            active = editable(base)
            n = int(active.sum())
            require(len(data) == (n+7)//8, "delta width")
            live[active] = ~np.unpackbits(np.frombuffer(data, np.uint8), count=n).astype(bool)
    require(encode(mode, base, live) == data, "exact roundtrip")
    return live


def send(pipe, mode, base, live, last):
    payload = encode(mode, base, live)
    frame = bytes([(int(last) << 7) | len(payload)]) + payload
    n = pipe.write(frame)
    pipe.flush()
    require(n == len(frame), "complete write")
    return n


def receive(pipe, mode, base):
    head = pipe.read(1)
    require(len(head) == 1, "frame header")
    n = head[0] & 127
    payload = pipe.read(n)
    require(len(payload) == n, "complete read")
    return decode(mode, base, payload), bool(head[0] & 128), 1+n
