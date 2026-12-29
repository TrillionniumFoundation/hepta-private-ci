"""Research-only full-width HIA projection followed by numerical Cell heads."""
import ctypes as ct
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re
import struct
import numpy as np

from ..evidence_consumer_20261228 import runtime_contract as c

Q = 1 << 24
SIZES = {"0.1B": 1024, "0.5B": 2048, "1B": 2560}
ROLES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
PROFILE = "research.hcsn.external-event40.q24.v1"
HIA = "57da1c115aa860d0c545f6534ed3608aa80e0ed1d587e35fef8bc3e707c3fd92"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return sha256(raw).hexdigest()


def quantize(a):
    z = np.asarray(a)
    require(z.dtype.kind in "fiu" and z.size > 0, "numeric input")
    z = z.astype(np.float64)
    require(np.isfinite(z).all() and np.abs(z).max() <= 8., "Q24 range")
    return np.rint(z*Q).astype("<i8")


def check_words(a):
    require(type(a) is np.ndarray and a.dtype == np.dtype("<i8") and a.size > 0
            and int(a.min()) >= -8*Q and int(a.max()) <= 8*Q, "invalid Q24 words")


def bounded(x, w, bias=None):
    check_words(x)
    check_words(w)
    require(x.ndim == w.ndim == 2 and x.shape[1] == w.shape[1] and x.shape[1] <= 4096, "shape")
    bound = int(np.abs(x).max()) * int(np.abs(w).sum(1).max())
    if bias is not None:
        check_words(bias)
        require(bias.shape == (len(w),), "bias")
        bound += int(np.abs(bias).max()) * Q
    require(bound < 1 << 63, "signed accumulator bound")
    return bound


def nearest(a):
    magnitude = np.abs(a)
    integer, fraction = divmod(magnitude, Q)
    bump = (fraction > Q//2) | ((fraction == Q//2) & (integer % 2 == 1))
    return np.sign(a)*(integer+bump)


def truncate(a):
    return np.sign(a)*(np.abs(a)//Q)


def coefficients(d):
    """Rows of C[:,0:40].T times 8/sqrt(d), with exact cosine zeros."""
    require(type(d) is int and d in SIZES.values(), "unexpected hidden width")
    i = np.arange(d, dtype=np.int64)[None, :]
    j = np.arange(40, dtype=np.int64)[:, None]
    a = np.cos((math.pi/d)*(i+.5)*j)*math.sqrt(2./d)
    a[((2*i+1)*j)%(2*d) == d] = 0
    a[0] = 1/math.sqrt(d)
    return a/(math.sqrt(d)/8)


def native_rows(dll, x, w):
    """Run all coordinates through the checked HIA signed dot and verify every sum."""
    bound = bounded(x, w)
    dot = dll.q24_dot
    dot.argtypes = (ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_uint64)
    dot.restype = ct.c_uint64
    pairs = np.empty((x.shape[1], 2), "<i8")
    output = np.empty(1, "<i8")
    sums = np.empty((len(x), len(w)), "<i8")
    for j, row in enumerate(w):
        pairs[:, 1] = row
        for i, features in enumerate(x):
            pairs[:, 0] = features
            code = dot(pairs.ctypes.data, pairs.nbytes, output.ctypes.data, output.nbytes)
            require(code == 0, "native dot")
            sums[i, j] = output[0]
    require(np.array_equal(sums, x @ w.T), "native integer sum mismatch")
    y = nearest(sums)
    check_words(y)
    return y, bound


def legacy_digest(pins, w, b):
    """Reference digest layout from PinnedQ24ProjectionV1 for a new external source."""
    check_words(w)
    check_words(b)
    require(w.ndim == 2 and w.shape[1] <= 1024 and w.shape[0] <= 512
            and b.shape == (len(w),), "V1 width or bias")
    require(len(pins) == 5 and all(type(s) is str and re.fullmatch("[0-9a-f]{64}", s) and int(s, 16) for s in pins),
            "source pins")
    raw = bytearray(b"hepta.infer.pinned-q24-projection.v1")
    for item in pins:
        raw.extend(bytes.fromhex(item))
    raw.extend(struct.pack(">QQ", w.shape[1], w.shape[0]))
    for a in (w, b):
        raw.extend(struct.pack(">Q", a.size))
        raw.extend(a.astype(">i8").tobytes())
    projection = sha256(raw).digest()
    normalized = sha256(b"hepta.infer.projected-normalizer.v1"+bytes.fromhex(pins[3])+projection).hexdigest()
    return projection.hex(), normalized


@dataclass(frozen=True)
class External40:
    width: int
    parent: str

    def __post_init__(self):
        require(type(self.width) is int and self.width in SIZES.values(), "unknown width")
        require(type(self.parent) is str and re.fullmatch("[0-9a-f]{64}", self.parent) and int(self.parent, 16),
                "parent digest")

    def encode(self, dll, h):
        require(type(h) is np.ndarray and h.dtype == np.float32 and h.ndim == 2 and
                h.shape[1] == self.width, "full F32 state required")
        return native_rows(dll, quantize(h), quantize(coefficients(self.width)))

    def describe(self):
        weights = quantize(coefficients(self.width))
        digest = sha256(weights.tobytes()).hexdigest()
        encoder = identity([PROFILE, self.width, self.parent, digest, HIA, "nearest-even"])
        pins = (encoder, identity("no tokenization, floating event states"),
                identity([PROFILE, "DCT-II, first 40 modes, no truncation of h"]),
                identity([self.width, "8/sqrt(D)"]), identity("signed Q24 nearest even [-8,8]"))
        projection, normalized = legacy_digest(pins, np.eye(40, dtype="<i8")*Q, np.zeros(40, "<i8"))
        return dict(profile=PROFILE, parent=self.parent, source_width=self.width, feature_width=40,
                    direct_v1_width_fit=self.width <= 1024, weights_q24_sha256=digest,
                    source_pins=list(pins), legacy_identity_projection=projection, projected_normalizer=normalized)

    def downstream(self, descriptor, generation=1):
        require(descriptor == self.describe(), "unrecognized encoder descriptor")
        return c.FeatureBinding(
            encoder_digest=descriptor["source_pins"][0], weights_digest=descriptor["weights_q24_sha256"],
            generation=generation, observation_schema_digest=identity([PROFILE, self.width, 40]),
            feature_schema_digest=identity([PROFILE, list(range(40))]),
            normalization_digest=descriptor["projected_normalizer"], input_units_digest=identity("Q24"),
            objective_digest=identity(list(ROLES)), input_width=40, output_schema_digest=identity([PROFILE, 40, "coordinates"]),
            output_width=40, port="legacy_neuron_runtime_v1")


def heads(prices):
    p = np.asarray(prices)
    require(p.shape == (4,) and p.dtype.kind in "iuf" and ((p >= 0) & (p <= 2)).all(), "prices")
    v = np.eye(40)
    observed, cost, legal, fast, slow = (v[j:j+4] for j in [0, 8, 12, 32, 36])
    pred = (fast+slow)/4
    ctrl = pred - p[:, None]*cost
    w = np.vstack([observed, slow, pred, ctrl, legal, ctrl+4*legal, fast-slow])
    b = np.repeat([0., 0., .5, .5, -.5, -3.5, 0.], 4)
    return quantize(w), quantize(b)


def evaluate(x, w, b):
    bounded(x, w, b)
    raw = x @ w.T + b*Q
    result = truncate(raw)
    check_words(result)
    return result.reshape(len(x), len(ROLES), 4)
