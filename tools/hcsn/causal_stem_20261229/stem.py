"""CPU-assigned temporal event model. A codebook stores exact F32 rotation fields.
All dense matrices are materialized per layer. No sampled parameter values.
"""
import hashlib
import math
from pathlib import Path
import numpy as np

SIZES = {"compact": (6, 192), "0.1B": (24, 1024), "0.5B": (30, 2048), "1B": (38, 2560)}
HEADS = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
F = np.float32
Q = 1 << 24


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(arr):
    return hashlib.sha256(memoryview(np.ascontiguousarray(arr)).cast("B")).hexdigest()


def codebook(d):
    t = np.arange(4*d, dtype=np.float64)
    table = np.cos(np.pi*t/(2*d))*math.sqrt(2/d)
    table[[d, 3*d]] = 0
    return np.concatenate([table, [1/math.sqrt(d)]]).astype('<f4')


def basis(book, d):
    row = 2*np.arange(d, dtype=np.int32)[:, None]+1
    index = (row*np.arange(d, dtype=np.int32)) % (4*d)
    index[:, 0] = 4*d
    return book[index]


def law(drive, clock):
    """Bounded specialization of the two-state flow. dt from .05 to 1."""
    x = .825-drive
    y = np.maximum(x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*np.exp(-4*y)-gap)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(x >= 0, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.minimum(x, 0)))
    hit = np.clip(hit, 0, 1)
    dt = .05+.95/(1+np.exp(-np.clip(clock, -50, 50)))
    rate = .5+hit
    eq = .5/rate
    db, da = np.exp(-.75*dt), np.exp(-rate*dt)
    r = abs(rate-.75)*dt
    blend = np.divide(-np.expm1(-r), r, out=np.ones_like(r), where=r>0)
    g = .1875*hit*dt*np.maximum(db, da)*blend
    steady = (3*np.clip(call, 0, 1)+9*put+4*eq*hit)/16
    return db, g, (1-db)*steady-g*eq, da, (1-da)*eq


def rest():
    db, g, rb, da, ra = law(np.float64(0), np.float64(0))
    a = ra/(1-da)
    return F((rb+g*a)/(1-db)), F(a)


def word(x):
    return np.floor(x.astype(np.float64)*Q).astype(np.int64)


def step(q, b, a):
    db, g, rb, da, ra = q
    return ((db*b+g*a+Q//2)//Q+rb, (da*a+Q//2)//Q+ra)


class Stem:
    def __init__(self, preset, gain=.25, weights=None):
        self.preset = preset
        self.layers, d = SIZES[preset]
        self.d = d
        self.gain = F(gain)
        check(0 < self.gain <= 2, "gain")
        self.book = codebook(d) if weights is None else weights['book'].copy()
        check(self.book.shape == (4*d+1,) and self.book.dtype == F and
              np.isfinite(self.book).all(), "invalid basis")
        self.C = basis(self.book, d)
        # A fixed alternating row phase prevents input alignment with the DC mode.
        rows = np.arange(d, dtype=np.int32)
        self.phase = np.where(((rows*73+rows**2*17) % 199) < 99, 1, -1).astype(F)
        self.input = np.ascontiguousarray(self.C[:, :32]*self.phase[:, None]*F(math.sqrt(d)/4))
        self.receipts = []
        self.head = None if weights is None else weights['head'].copy()
        if self.head is not None:
            check(self.head.shape == (28, d+1) and self.head.dtype == F and
                  np.isfinite(self.head).all(), "invalid head")

    def matrix(self, layer, site):
        # Distinct, signed, permuted DCTs. Powers of two give exact F32 rescaling.
        d = self.d
        s = 4*layer+site+1
        m = self.C.T if site == 3 else self.C
        m = np.roll(m, (17*s+1, 31*s+3), axis=(0, 1))
        m = np.ascontiguousarray(m)
        m *= np.roll(self.phase, 13*s)[:, None]
        m *= np.roll(self.phase, -7*s)[None, :]
        m *= (.25, .125, .25, 1.)[site]
        return m

    def bias(self, layer, site):
        t = ((np.arange(self.d)+37*layer) % self.d+.5)/self.d
        if site == 1:
            return (-2.5+4*t).astype(F)
        if site == 2:
            return (.25-.5*t).astype(F)
        return np.zeros(self.d, F)

    def tensors(self):
        yield "input", self.input
        for layer in range(self.layers):
            for site in range(4):
                yield f"block.{layer}.{site}.W", self.matrix(layer, site)
                yield f"block.{layer}.{site}.bias", self.bias(layer, site)
        check(self.head is not None, "heads missing")
        yield "head", self.head

    def materialize(self, path=None):
        """Write one flat F32 stream if requested. Record exact expanded tensor hashes."""
        from contextlib import nullcontext
        h = hashlib.sha256()
        rows = []
        with (Path(path).open("xb") if path else nullcontext()) as f:
            for name, a in self.tensors():
                raw = memoryview(np.ascontiguousarray(a, dtype="<f4")).cast("B")
                h.update(raw)
                if f is not None:
                    check(f.write(raw) == len(raw), "short weight write")
                rows.append([name, list(a.shape), a.size, hashlib.sha256(raw).hexdigest()])
        count = sum(r[2] for r in rows)
        check(count == 32*self.d+4*self.layers*(self.d+1)*self.d+28*(self.d+1), "count")
        return dict(weights=count, bytes=4*count, sha256=h.hexdigest(), tensors=rows)

    def save(self, path):
        check(self.head is not None, "uncompiled head")
        with Path(path).open("xb") as f:
            np.savez_compressed(f, version=1, preset=self.preset, gain=self.gain,
                                book=self.book, head=self.head)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as w:
            check(int(w["version"]) == 1, "version")
            return cls(str(w["preset"]), float(w["gain"]), w)

    def run(self, events, state=None, *, native=None, trace=None, reset_each=False):
        """CPU dense forward, Q24 states. Optional native callback on each step."""
        x = np.asarray(events, dtype=F)
        check(x.ndim == 3 and x.shape[2] == 32 and min(x.shape) > 0 and
              np.all(np.abs(x) <= 1), "events must be finite [B,T,32] in [-1,1]")
        n, t, _ = x.shape
        d = self.d
        if state is not None:
            check(state.shape == (self.layers, 2, n, d) and state.dtype == np.int64 and
                  state.min() >= 0 and state.max() <= Q, "state")
        h = x.reshape(-1, 32) @ self.input.T
        end = np.empty((self.layers, 2, n, d), np.int64)
        b0, a0 = rest()
        for l in range(self.layers):
            def affine(v, site):
                m, u = self.matrix(l, site), self.bias(l, site)
                if trace is not None:
                    trace.extend([digest(m), digest(u)])
                return v @ m.T + u
            drive = affine(h, 0)
            clock = affine(h, 1)
            gate = affine(h, 2)
            mix = np.empty_like(h).reshape(n, t, d)
            b, a = (state[l] if state is not None else
                    (np.full((n,d), int(b0*Q), np.int64), np.full((n,d), int(a0*Q), np.int64)))
            initial = b, a
            # Bound coefficient storage independently of batch and sequence length.
            for k in range(t):
                if reset_each:
                    b, a = initial
                q = tuple(word(v) for v in law(drive[k::t], clock[k::t]))
                db, g, rb, da, ra = q
                check(all(v.min() >= 0 for v in q) and (db+g+rb).max() <= Q and
                      (da+ra).max() <= Q and max((db+g).max(), da.max()) <= Q*122//125,
                      "Q24 row invariance or contraction failed")
                b, a = step(q, b, a) if native is None else native(q, b, a, l, k)
                mix[:, k] = (b.astype(F)*(6/Q)-6*b0)/(1+np.exp(-np.clip(gate[k::t], -50, 50)))
            end[l] = b, a
            del drive, clock, gate
            h += (self.gain/F(math.sqrt(self.layers)))*affine(mix.reshape(-1, d), 3)
        check(np.isfinite(h).all(), "nonfinite hidden state")
        return np.pad(h.reshape(n, t, d), ((0,0),(0,0),(0,1)), constant_values=1), end

    def predict(self, keys):
        check(self.head is not None, "uncompiled model")
        return (keys @ self.head.T).reshape(*keys.shape[:-1], 7, 4)
