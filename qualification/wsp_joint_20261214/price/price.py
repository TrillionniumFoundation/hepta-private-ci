"""Historical PRICE circuit and same-day label-swap audit. No device or network I/O."""
from __future__ import annotations

import gzip
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
from numpy.linalg import norm
from scipy.special import expit, ndtr

DIGESTS = {
    "market.npz": "94cb77e571be63c74f69ed294b3042740650fc1d5943cb94850ed4e2d6cb14e5",
    "score1.npz": "d56cedb38ab2b5d4461559334ea053564040d130e5e2cfb469c2fd0bc6aa089c",
    "parent.safetensors": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
    "latest.safetensors": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "market.json": "7ea4669c0dc7f6542d026d7e357f53c62be5b06e061667f6b5e4722f17254d41",
    "bounds.gz": "29d2105266194ac079b908e1f5b8f2fdfdf0b0906b4f21834026677371b3ba5a",
}


def require(condition, desc):
    if not condition:
        raise ValueError(desc)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gelu(x):
    return x * ndtr(x)


def parse(data):
    """Read the pinned F32 adapter layout after digest verification by Archive."""
    end = 8 + int.from_bytes(data[:8], "little")
    entries = json.loads(data[8:end])
    arrays = {}
    spans = {}
    at = end
    for field, item in sorted(entries.items(), key=lambda k: k[1]["data_offsets"][0]):
        lo, hi = item["data_offsets"]
        require(item["dtype"] == "F32" and end + lo == at and hi > lo, "adapter layout")
        at = end + hi
        tag = field.removeprefix("model.scorer.")
        spans[tag] = slice(end + lo, end + hi)
        v = np.frombuffer(data[spans[tag]], "<f4").reshape(item["shape"])
        require(np.isfinite(v).all(), "nonfinite word")
        arrays[tag] = v.astype(float)
    require(at == len(data), "adapter length")
    return arrays, spans


def effective(attrs, layer):
    return attrs[str(layer) + ".B"] @ attrs[str(layer) + ".A"]


class Archive:
    def __init__(self, folder):
        folder = Path(folder)
        for name, want in DIGESTS.items():
            require(sha((folder / name).read_bytes()) == want, "bad input digest: " + name)
        meta = json.loads((folder / "market.json").read_text())
        radius = json.loads(gzip.decompress((folder / "bounds.gz").read_bytes()))
        self.r1, self.r3, _ = radius["r"]
        self.alpha = meta["alpha"]
        self.beta = np.array(meta["prior"]) - self.alpha * np.array(meta["mu"])
        self.raw = (folder / "latest.safetensors").read_bytes()
        self.cur, self.spans = parse(self.raw)
        self.par, _ = parse((folder / "parent.safetensors").read_bytes())
        self.P = effective(self.par, 1)
        self.p = effective(self.par, 3)[0]
        self.L = effective(self.cur, 1)
        self.l = effective(self.cur, 3)[0]
        self.B1 = self.cur["1.B"]
        self.B3 = self.cur["3.B"].item()
        with np.load(folder / "market.npz", allow_pickle=False) as m:
            self.H = m["H"].astype(float)
            self.w = m["W"].astype(float) + self.p
            self.bias = float(m["b"])
            self.y, self.day, ts = m["label"], m["day"], m["t"]
            self.days = np.unique(self.day)
            old = m["z"].astype(float)
        with np.load(folder / "score1.npz", allow_pickle=False) as s:
            self.Z, self.S = s["Z"].astype(float), s["S"].astype(float)
        self.H[:, :, :4] = gelu(self.S)
        self.zp = self.H @ self.w + self.bias
        self.Hcur = self.H.copy()
        self.Hcur[:, :, :4] = gelu(self.S + self.Z @ (self.L - self.P).T)
        self.z0 = self.Hcur @ (self.w + self.l - self.p) + self.bias
        self.err = float(np.abs(old - self.z0).max())
        require(self.err < 1e-6 and np.array_equal(old.argmax(1), self.z0.argmax(1)), "forward")
        require((np.diff(ts) > 0).all() and len(self.days) == 9, "time")
        require((ts[self.day < self.days[2]].max() + 311000 < ts[self.day == self.days[2]].min()
                 and ts[self.day == self.days[2]].max() + 311000 < ts[self.day > self.days[2]].min()),
                "forecast overlap")
        self.nundo = 0

    def preview(self, d1, d3, limit):
        """Request effective offsets from the parent. Only edit A in a scratch bytearray."""
        src = bytearray(self.raw)
        a1 = self.cur["1.A"] + np.linalg.lstsq(self.B1, d1 - (self.L - self.P), rcond=None)[0]
        a3 = self.cur["3.A"] + (d3 - (self.l - self.p))[None] / self.B3
        before = {}
        try:
            for name, a in [("1.A", a1), ("3.A", a3)]:
                before[name] = self.raw[self.spans[name]]
                src[self.spans[name]] = np.asarray(a, "<f4").tobytes()
            obj, spans = parse(src)
            require(spans == self.spans, "layout changed")
            stored1 = effective(obj, 1) - self.P
            stored3 = effective(obj, 3)[0] - self.p
            require(norm(stored1 - d1) < 1e-7 and norm(stored3 - d3) < 1e-7, "round-trip")
            require(norm(stored1) <= self.r1 and norm(stored3) <= limit, "outside research radius")
            changed = [int((obj[name] != self.cur[name]).sum()) for name in ("1.A", "3.A")]
            h = self.H.copy()
            h[:, :, :4] = gelu(self.S + self.Z @ stored1.T)
            z = h @ (self.w + stored3) + self.bias
            require(np.isfinite(z).all(), "forward failed")
            row = dict(n1=changed[0], n3=changed[1], norm1=norm(stored1), norm3=norm(stored3),
                       delta1=norm(stored1 + self.P - self.L), delta3=norm(stored3 + self.p - self.l),
                       candidate=sha(src))
            return z, row
        finally:
            for name, old in before.items():
                src[self.spans[name]] = old
            require(src == self.raw and sha(src) == DIGESTS["latest.safetensors"], "undo")
            self.nundo += 1


class Pairs:
    """Each observation is a pair. Days carry equal weight. Ties in the true labels are excluded."""
    def __init__(self, day, y):
        blocks = []
        for d in np.unique(day):
            pos = np.flatnonzero((day == d) & (y >= 0))
            i, j = np.triu_indices(len(pos), 1)
            keep = y[pos[i]] != y[pos[j]]
            i, j = pos[i[keep]], pos[j[keep]]
            require(len(i) > 0, "no informative pairs")
            blocks.append((i, j, np.full(len(i), 1.0 / len(i))))
        self.i, self.j, self.weights = map(np.concatenate, zip(*blocks, strict=True))
        self.weights /= len(blocks)
        self.a, self.b = y[self.i], y[self.j]
        self.n = len(y)

    def margin(self, x):
        i, j, a, b = self.i, self.j, self.a, self.b
        return (x[i, a] - x[i, b]) - (x[j, a] - x[j, b])

    def transpose(self, v):
        out = np.zeros((self.n, 7))
        i, j, a, b = self.i, self.j, self.a, self.b
        for u, c, val in [(i, a, v), (i, b, -v), (j, a, -v), (j, b, v)]:
            np.add.at(out, (u, c), val)
        return out

    def loss(self, z):
        return self.weights @ np.logaddexp(0, -self.margin(z))


def daily_bound(archive, day):
    """Global lower bound for the continuous, cached two-affine-layer PRICE graph."""
    ids = np.flatnonzero(archive.day == day)
    y = archive.y[ids].copy()
    z, h, s, x = (v[ids] for v in (archive.zp, archive.H, archive.S, archive.Z))
    # Slightly inflate real-valued radii, including display/rounding slack.
    r1, r3 = archive.r1 + 1e-6, archive.r3 + 1e-6
    w4 = norm(archive.w[:4])
    dx = norm(x[:, :, None] - x[:, None, :], axis=3)
    dg = np.max(abs(s[:, :, None] - s[:, None, :]), axis=3)
    scale = norm(x, axis=2)
    T = 1.13 * dx + .798 * dg * np.minimum(scale[:, :, None], scale[:, None, :])

    def calc(labels):
        pairs = Pairs(np.zeros(len(y)), labels)
        g = expit(-pairs.margin(z)) * pairs.weights
        c3 = norm(np.einsum("ij,ijk->k", pairs.transpose(g), h))
        c1 = g @ (T[pairs.i, pairs.a, pairs.b] + T[pairs.j, pairs.a, pairs.b])
        gap = pairs.loss(z) - np.log(2.)
        charge1, charge3 = (w4 + r3) * r1 * c1, r3 * c3
        # The last term covers independent per-logit evaluation errors <= 1e-6, if verified.
        lower = gap - charge1 - charge3 - 4e-6
        return dict(n_pairs=len(g), gap=gap, hidden=charge1, row=charge3, lower=lower,
                    c1=c1, c3=c3, w4=w4, r1=r1, r3=r3)

    out = calc(y)
    missing = np.flatnonzero(y < 0)
    require(len(missing) <= 2, "unexpected omitted-label count")
    all_bounds = []
    for comb in itertools.product(range(7), repeat=len(missing)):
        y[missing] = comb
        all_bounds.append(calc(y)["lower"])
    return dict(day=str(np.datetime64(int(day), "D")), missing=len(missing),
                completions=len(all_bounds), worst_completed=min(all_bounds), **out)


def necessary_radius(bounds):
    """Necessary average real-valued row budget, allowing hidden updates within their cap."""
    def avg(key):
        return np.mean([b[key] for b in bounds])
    c1, c3, w4, r1 = map(avg, ("c1", "c3", "w4", "r1"))
    return max(0., (avg("gap") - w4 * r1 * c1 - 4e-6) / (c3 + r1 * c1))


def refined_bound(archive, day, knots=65):
    """One-dimensional mean axis, rigorous linear interpolation and transverse Taylor remainders."""
    ids = np.flatnonzero(archive.day == day)
    y = archive.y[ids].copy()
    z, h, s, x = (v[ids] for v in (archive.zp, archive.H, archive.S, archive.Z))
    r1, r3 = archive.r1 + 1.e-6, archive.r3 + 1.e-6
    w4 = abs(archive.w[:4])
    u = x.mean((0, 1))
    u /= norm(u)
    a = (x @ u).ravel()
    e = x.reshape(-1, x.shape[-1]) - a[:, None] * u
    en = norm(e, axis=1)
    t = np.linspace(-r1, r1, knots)
    step = t[1] - t[0]
    p = s.reshape(-1, 4)[:, :, None] + a[:, None, None] * t
    diff = gelu(p) - gelu(s.reshape(-1, 4)[:, :, None])
    dg = ndtr(p) + p * np.exp(-.5 * p**2) / np.sqrt(2 * np.pi)
    rho = np.sqrt(np.maximum(0., r1**2 - np.minimum(abs(t[1:]), abs(t[:-1]))**2))
    rho[(t[1:] >= 0) & (t[:-1] <= 0)] = r1

    def calc(labels):
        pairs = Pairs(np.zeros(len(y)), labels)
        g = expit(-pairs.margin(z)) * pairs.weights
        q = pairs.transpose(g).ravel()
        v3 = q @ h.reshape(-1, 768)
        # On each interval the error in interpolating g is bounded by max |g''| step² / 8.
        # For g' use its Lipschitz constant and max nearest endpoint distance step/2.
        f = np.abs(np.einsum("i,ikt->kt", q, diff))
        ferr = .798 * step**2 / 8 * (abs(q) @ (a*a))
        b = norm((dg.reshape(len(q), -1).T @ (q[:, None] * e)).reshape(4, knots, -1), axis=-1)
        berr = .798 * step / 2 * (abs(q * a) @ en)
        # Trace upper bound for the transverse weighted Gram matrix.
        terr = .399 * (abs(q) @ (en**2))
        eta = (np.maximum(f[:, 1:], f[:, :-1]) + ferr
               + rho * (np.maximum(b[:, 1:], b[:, :-1]) + berr) + terr * rho**2).max(1)
        c1 = w4 @ eta
        # ETA bounds the change to the first four coordinates. Keep other coordinates separate.
        c3 = np.sqrt(norm(v3[4:])**2 + norm(abs(v3[:4]) + eta)**2)
        gap = pairs.loss(z) - np.log(2.)
        lower = gap - c1 - r3*c3 - 4e-6
        return dict(gap=gap, hidden=c1, row=r3*c3, row_coef=c3, lower=lower)

    out = calc(y)
    missing = np.flatnonzero(y < 0)
    require(len(missing) <= 2 and knots >= 3, "unexpected inputs")
    completions = []
    for comb in itertools.product(range(7), repeat=len(missing)):
        y[missing] = comb
        completions.append(calc(y))
    return {**out, "worst_completed": min(x["lower"] for x in completions),
            "max_completed_coef": max(x["row_coef"] for x in completions)}
