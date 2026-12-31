"""Joint-scale logical stream to F32 pages. NumPy + standard library only."""
from pathlib import Path
import base64
import hashlib
import json
import zlib
import numpy as np

HERE = Path(__file__).resolve().parent
SIZES = {"05": (30, 2048), "10": (38, 2560)}
MANIFEST = {
    "05": "80ca591c227260a5d264fd6ce4adee02c0dd6842c434fd91cce5465a7faddbe9",
    "10": "b553636fdfcdfb5001afa2ff04236e8d1f1ae8cf767ff1fa6aaf662bea8cb418",
}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(width):
    """Index of the absolute DCT angle, plus separate DC normalisation."""
    r, c = np.arange(width, dtype="i8")[:, None], np.arange(60, dtype="i8")[None, :]
    angle = ((2 * r + 1) * c) % (4 * width)
    half = np.minimum(angle, 4 * width - angle)
    t = np.minimum(half, 2 * width - half)
    t[:, 0] = width + 1
    return t, half > width


def load(tier, folder=HERE):
    layers, width = SIZES[tier]
    n = width // 128
    spec = json.loads((folder / "SEEDS.json").read_bytes())[tier]
    m = spec["metadata"]
    encoded = (folder / (tier + ".b64")).read_bytes()
    check(sha(encoded) == spec["encoded"], "seed file changed")
    raw = zlib.decompress(base64.b64decode(encoded.strip(), validate=True))
    check(sha(raw) == spec["raw"], "wrong seed")
    items, offset = {}, 0
    for name, dtype, shape in [
        ("packed", "u1", (layers * width * 28 // 8,)),
        ("base", "<i8", (width + 2,)),
        ("residual", "u1", (4, width * 60)),
        ("inverse", "<f8", (n, n)),
        ("coeff", "<f8", (6,)),
    ]:
        a = np.frombuffer(raw, dtype=dtype, offset=offset, count=int(np.prod(shape))).reshape(shape)
        check(sha(a.tobytes()) == spec["parts"][name], "bad part " + name)
        items[name] = a
        offset += a.nbytes
    check(offset == len(raw), "trailing payload")
    data = np.unpackbits(items["packed"], bitorder="little").reshape(layers, width, 28)
    check(sha(data) == m["target"], "logic digest")
    t, neg = canon(width)
    delta = items["residual"].T.copy().view("<i4").reshape(width, 60)
    bits = np.ascontiguousarray(items["base"][t] + delta, dtype="<i8")
    q = bits.view("<f8")
    q[neg] *= -1
    check(sha(q) == m["basis"], "DCT digest")
    return m, data, q, items["inverse"], items["coeff"]


def ordered(a, b):
    """One binary64 multiply and one add per term in ascending order."""
    check(a.shape[1] == b.shape[0], "dot dimensions")
    out = np.zeros((a.shape[0], b.shape[1]), dtype="f8")
    tmp = np.empty_like(out)
    for j in range(a.shape[1]):
        np.multiply(a[:, j:j+1], b[j:j+1], out=tmp, dtype="f8")
        np.add(out, tmp, out=out)
    return out


def fused_entry(row, col):
    """Correctly rounded binary64 product plus previous partial sum in each step."""
    from fractions import Fraction
    acc = 0.
    for x, y in zip(row, col):
        acc = float(Fraction(float(x)) * Fraction(float(y)) + Fraction(acc))
    return acc


class Portable:
    """No BLAS, FMA, libm, original weights, or cached exception coordinates."""
    def __init__(self):
        self.checked = 0
        self.replayed = 0
        self.changed = 0

    def __call__(self, a, b):
        value = ordered(a, b)
        k = a.shape[1]
        if k in (16, 20):
            # Only inverse @ signs. Every multiplication is exact, no F32 cast here.
            return value
        check(k in (28, 32), "unexpected product")
        f = value.astype("f4")
        direction = np.where(value < f, np.float32(-np.inf), np.float32(np.inf))
        step = np.nextafter(f, direction).astype("f8") - f
        # Include the opposite half interval even at a power-of-two binade edge.
        gap = np.minimum(abs((value - f) - .5 * step), .25 * abs(step))
        bound = (4 * k * 2.**-53) * abs(a).max(1)[:, None] * abs(b).sum(0)[None, :]
        hard = np.argwhere((gap <= bound) | (f == 0))
        self.checked += f.size
        self.replayed += len(hard)
        for i, j in hard:
            value[i, j] = fused_entry(a[i], b[:, j])
            if np.float32(value[i, j]).view("u4") != f[i, j].view("u4"):
                self.changed += 1
        return value


def gate(i, d, alpha, beta):
    tags = [12, 13, 14, 15, 16] + ([31] if d == 2560 else [])
    z = np.zeros((128, 32))
    z[:, tags] = alpha * (2 * ((i >> np.arange(len(tags))) & 1) - 1)
    z[:, 20:27] = beta * (2 * ((np.arange(128)[:, None] >> np.arange(7)) & 1) - 1)
    return z


def response(p, inverse, scale, product):
    width = len(p)
    x = (2 * p.astype("f8") - 1).reshape(width // 128, 128 * 28)
    return np.ascontiguousarray((product(inverse, x) * scale).reshape(width, 28).T)


def out_pages(blend, encoded, product):
    for r in range(0, len(blend), 128):
        yield product(blend[r:r + 128], encoded)


def tensors(weights, product):
    """Each page is consumed before advancing to the next tensor."""
    m, t, q, inverse, coeff = weights
    amplitude, alpha, beta, scale, tb, gb = coeff
    layers, d, _ = t.shape
    n = d // 128
    lift, blend = q[:, :32], q[:, 32:]
    yield "input_projection.weight", (d, 32), 0, (lift,)
    yield "input_projection.bias", (d,), 0, (np.zeros(d),)
    x = np.zeros((n, 32))
    sites = list(range(12)) + [17, 18, 19, 27, 28, 29, 30, 0]
    x[np.arange(n), sites[:n]] = amplitude
    if n == 20:
        x[-1, 0] *= -1
    drive = product(x, lift.T)
    time = product(.25 * x, lift.T)
    for i in range(layers):
        prefix = "blocks." + str(i) + "."
        for name, values, bias in [("drive", drive, 0.), ("time", time, tb)]:
            pages = (np.broadcast_to(row, (128, d)) for row in values)
            yield prefix + name + ".weight", (d, d), i, pages
            yield prefix + name + ".bias", (d,), i, (np.full(d, bias),)
        chunk = product(gate(i, d, alpha, beta), lift.T)
        yield prefix + "gate.weight", (d, d), i, (chunk,) * n
        yield prefix + "gate.bias", (d,), i, (np.full(d, gb),)
        encoded = response(t[i], inverse, scale, product)
        yield prefix + "out.weight", (d, d), i, out_pages(blend, encoded, product)
        yield prefix + "out.bias", (d,), i, (np.zeros(d),)
    for i, name in enumerate(m["order"]):
        head = blend.T[4*i:4*i+4] * 4096.
        yield "heads." + name + ".weight", (4, d), 0, (head,)
        yield "heads." + name + ".bias", (4,), 0, (np.zeros(4),)
