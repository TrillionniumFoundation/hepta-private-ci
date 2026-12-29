"""Q48 nonnegative evidence for the frozen 8-role, 9-expert HIA selector."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import struct

import numpy as np
from scipy.special import softmax, logsumexp

HERE = Path(__file__).resolve().parent
PIN = "61fe16e5d6088d5cc3047546acd7156971accb2d6bca6612922cbc899bfa6e82"
Q = 1 << 48
MAX = 24900*Q
LIMIT = 745*Q
ROW = struct.Struct("<9Q")
FRAME = struct.Struct("<10Q")
EMPTY = bytes(8*ROW.size)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def evidence(p):
    """Round the host's binary64 negative logarithms to Q48, ties to even."""
    require(type(p) is np.ndarray and p.dtype == np.float64 and p.shape[-1:] == (9,)
            and p.size > 0 and np.isfinite(p).all() and np.all((p > 0) & (p <= 1)), "likelihood")
    cost = -np.log(p)
    require(cost.max() <= 745, "log range")
    return cost, np.rint(cost*Q).astype("<u8")


class Kernel:
    """Single-threaded. Reject a nonzero status and discard all staged output."""
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = (HERE / "role.hepta").read_bytes()
        require(sha256(src).hexdigest() == PIN, "source")
        with TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp) / "selector.so"
            result = build_core(assemble_program(src), path, kind="shared", backend="native",
                                foreign_buffer_exports=(("update", 656),))
            require(result["ok"] and sha256(path.read_bytes()).hexdigest() == result["artifact_sha256"],
                    "native library")
            self.identity = {k:result[k] for k in
                             ("core_sha256", "implementation_sha256", "artifact_sha256", "artifact_bytes")}
            self.identity["source_sha256"] = PIN
            self.lib = ct.CDLL(str(path))
        self.fn = self.lib.update
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*2
        self.fn.restype = ct.c_uint64
        self.staged = ct.create_string_buffer(len(EMPTY))
        self.calls = 0

    def __call__(self, state, event):
        require(type(state) is bytes and len(state)==576 and
                type(event) is bytes and len(event)==80, "shape")
        status = self.fn(state+event, 656, self.staged, 576)
        require(status == 0, "HIA input")
        self.calls += 1
        return self.staged.raw


def reference(state, event):
    """Direct 97*D in Python arbitrary precision. Inactive rows copied unchanged."""
    tag, *values = FRAME.unpack(event)
    require(tag < 8 and max(values) <= LIMIT, "integer event")
    k = tag*72
    row = ROW.unpack_from(state, k)
    ans = ROW.pack(*((97*x+50)//100+v for x, v in zip(row, values, strict=True)))
    return state[:k]+ans+state[k+72:]


class Selector:
    """No target is accepted until weights for the visible role are selected."""
    def __init__(self, kernel, reset=False):
        require(type(reset) is bool, "reset flag")
        self.kernel, self.reset = kernel, reset
        self.state, self.pending, self.position = EMPTY, None, 320

    def start(self):
        require(self.position == 320 and self.pending is None, "unfinished")
        if self.reset:
            self.state = EMPTY
        self.position = 0

    def select(self, role):
        require(type(role) is int and 0 <= role < 8 and self.position < 320
                and self.pending is None, "selection")
        prev = np.frombuffer(self.state, "<u8", count=9, offset=72*role)
        weights = softmax(-prev.astype("d")/Q)
        self.pending = (role, weights)
        return weights.copy()

    def reveal(self, p):
        require(self.pending is not None and type(p) is np.ndarray and
                p.shape == (9,), "order or dimensions")
        role, weights = self.pending
        raw, costs = evidence(p)
        prediction = float(weights @ p)
        if prediction < np.finfo("d").tiny*1024:
            # Positive binary64 likelihoods may underflow in a dot product.
            before = np.frombuffer(self.state, "<u8", count=9, offset=72*role)
            logits = -before.astype("d")/Q
            loss = float(logsumexp(logits)-logsumexp(logits-raw))
        else:
            require(prediction <= 1+1e-14, "mixture")
            loss = -math.log(prediction)
        self.state = self.kernel(self.state, FRAME.pack(role,*map(int,costs)))
        self.position += 1
        self.pending = None
        return loss
