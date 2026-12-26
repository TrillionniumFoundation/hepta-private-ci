"""Local message encoding for a fixed-size simulation. One precision per job."""
import zlib

import numpy as np

from laplace import D, MU, describe, require
from tree_messages import HEADER

MODES = ("original", "lossless", "single", "short", "half")
WIDTHS = (8, 8, 4, 3, 2)
F = 1 << 36
STEP = 1 << 12


def encode(wire, mode):
    require(mode in MODES and wire[:4] == b"HG01" and len(wire) > HEADER.size
            and (len(wire)-HEADER.size) % 8 == 0, "message")
    if mode == "original":
        return wire
    i = MODES.index(mode)
    values = np.frombuffer(wire, "<f8", offset=HEADER.size)
    require(np.isfinite(values).all(), "input values")
    if mode == "short":
        # Retain sign + exponent + 15 mantissa bits. Truncate low byte.
        single = values.astype("<f4")
        require(np.isfinite(single).all(), "range")
        packed = single.view(np.uint8).reshape(len(values), 4)[:, 1:]
    else:
        low = values.astype(f"<f{WIDTHS[i]}")
        require(np.isfinite(low).all(), "range")
        packed = low.view(np.uint8).reshape(len(values), WIDTHS[i])
    plain = packed.T.tobytes()
    body = zlib.compress(plain, level=1)
    use = int(len(body) < len(plain))
    return b"HC"+bytes((i, use))+wire[4:HEADER.size]+(body if use else plain)


def decode(data, mode, expected):
    require(mode in MODES and HEADER.size < len(data) <= expected
            and (expected-HEADER.size) % 8 == 0, "encoded length")
    if mode == "original":
        require(data[:4] == b"HG01" and len(data) == expected, "original length")
        return data
    i = MODES.index(mode)
    require(data[:3] == b"HC"+bytes([i]) and data[3] in (0, 1), "codec mismatch")
    size = (expected-HEADER.size)//8 * WIDTHS[i]
    body = data[HEADER.size:]
    if data[3] == 1:
        state = zlib.decompressobj()
        body = state.decompress(body, size+1)
        require(state.eof and not state.unused_data and not state.unconsumed_tail, "compressed frame")
    require(len(body) == size, "plane size")
    planes = np.frombuffer(body, np.uint8).reshape(WIDTHS[i], -1)
    if mode == "short":
        planes = np.vstack((np.zeros((1, planes.shape[1]), np.uint8), planes))
    values = np.frombuffer(planes.T.tobytes(), dtype=f"<f{len(planes)}").astype("<f8")
    require(np.isfinite(values).all(), "nonfinite frame")
    return b"HG01"+data[4:HEADER.size]+values.tobytes()


class CodecLink:
    def __init__(self, conn, mode):
        self.conn, self.mode = conn, mode
        self.sent = self.received = 0

    def send_bytes(self, wire):
        payload = encode(wire, self.mode)
        self.sent += len(payload)
        self.conn.send_bytes(payload)

    def poll(self, timeout):
        return self.conn.poll(timeout)

    def recv_bytes(self, maxlength):
        data = self.conn.recv_bytes(maxlength)
        self.received += len(data)
        return decode(data, self.mode, maxlength)


def certificate(raw, code, mu, weights):
    """Exact residual of a dyadic trial point under the original integer moments."""
    order = tuple(sorted(raw))
    pairs, degrees = describe(code, order)
    require(type(mu) is int and (mu in MU if code else mu == 0)
            and weights.shape == (len(order), D, raw[order[0]][1].shape[1])
            and 1 < weights.shape[2] <= 16 and np.abs(weights).max() <= 8, "certificate bounds")
    t = np.rint(weights*F).astype(np.int64)
    residual = 0
    for idx, owner in enumerate(order):
        gram, rhs = raw[owner]
        require(gram.dtype == rhs.dtype == np.int64
                and all(np.all((v >= 0) & (v <= 65536)) for v in (gram, rhs)), "moments range")
        r = gram@t[idx]+(4+mu*degrees[idx])*t[idx]-F*rhs
        for a, b in pairs:
            if owner in (a, b):
                r -= mu*t[order.index(a+b-owner)]
        residual = max(residual, max(sum(int(v)**2 for v in col) for col in r.T))
    # Q36 to Q24, exact binary division, nearest with ties to even.
    q = np.rint(t/STEP).astype(np.int64)
    return q, residual


def certain(k, margin, r2):
    """Strict sufficient test. The inputs are ordinary Python integers."""
    require(all(type(v) is int for v in (k, margin, r2)) and 1 <= k <= D
            and margin >= 0 and r2 >= 0, "margin domain")
    return margin > 2*k and ((margin-2*k)*2*STEP)**2 > k*r2


def assess(x, approximate, ref, r2):
    require(x.dtype == np.int64 and np.isin(x, (0, 1)).all() and (x[:, -1] == 1).all(),
            "observed features")
    logits = x@approximate
    actual = logits.argmax(1)
    baseline = (x@ref).argmax(1)
    highest = np.partition(logits, -2, axis=1)[:, -2:]
    margins = highest[:, -1]-highest[:, 0]
    checked = np.array([certain(int(k), int(gap), r2) for k, gap in zip(x.sum(1), margins)])
    require(np.array_equal(actual[checked], baseline[checked]), "certified mismatch to dense reference")
    return len(x), int((actual != baseline).sum()), int(checked.sum())
