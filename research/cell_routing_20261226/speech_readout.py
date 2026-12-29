"""Shared waveform readouts and equal-code controls. CPU float64 estimation."""
from dataclasses import dataclass
from time import perf_counter_ns as ns

import torch

from speech_replay import require

RIDGE = (1e-6, 1e-4, 1e-2, 1.)
METHODS = ("pair", "current", "terminal", "pca", "cosine")


def frames(x):
    return x.double().reshape(-1, 64, 64)


def history(x):
    return torch.cat((torch.zeros_like(x[:, :1]), x[:, :-1]), dim=1)


def extract(model, x):
    pieces = []
    for batch in x.split(16):
        out = model.stem(batch.reshape(-1, 64, 64), return_edit_cache=True)
        blocks = out["cache"]["blocks"]
        require(set(blocks) == {0, 1}, "layers")
        pieces.append(torch.cat([blocks[i][name] for i in (0, 1) for name in ("b", "ready")], dim=-1))
    result = torch.cat(pieces)
    require(result.shape == (len(x), 64, 128) and torch.isfinite(result).all(), "states")
    return result


def features(key, z, lengths, donor=False):
    if key == "terminal":
        last = (lengths-1)//64
        return z[torch.arange(len(last)), last].double()
    if key == "current":
        return z.double()
    require(key == "pair", "encoder kind")
    past = history(z)
    return torch.cat((z, past.roll(1, dims=0) if donor else past), dim=-1).double()


def mse(y, split):
    x, lens, _ = split
    mask = torch.arange(4096) < lens[:, None]
    err = ((x.double()-y.double()).square()*mask).sum(1)
    require(bool(torch.isfinite(err).all()) and y.shape == x.shape, "prediction")
    return float(err.sum()/lens.sum()), err


@dataclass
class Dictionary:
    center: torch.Tensor
    axes: torch.Tensor

    def encode(self, raw):
        return (frames(raw)-self.center)@self.axes

    def decode(self, code):
        require(code.dtype == torch.float32 and code.shape[1:] == (64, 2), "fixed code")
        require(torch.isfinite(code).all(), "code values")
        y = code.double()@self.axes.T+self.center
        return y.clamp(-1, 1).reshape(len(code), 4096)


def cosine():
    n = torch.arange(64, dtype=torch.float64)+.5
    q = torch.stack([torch.ones_like(n)/8, torch.cos(n*torch.pi/64)/(32**.5)], dim=1)
    return Dictionary(torch.zeros(64, dtype=torch.float64), q)


def weights(data, ids):
    x, lengths, _ = data
    counts = torch.bincount(ids, minlength=len(x))
    full = torch.arange(1, 65)*64 <= lengths[:, None]
    rows = counts[:, None]*full
    discarded = int((lengths[ids] % 64).sum())
    meta = dict(unique=int((counts > 0).sum()), full_frames=int(rows.sum()),
                partial_frames=int((lengths[ids] % 64 != 0).sum()),
                omitted_samples=discarded, total=int(lengths[ids].sum()))
    require(meta["total"] == meta["full_frames"]*64+discarded, "full frame count")
    return rows.double(), counts.double(), meta


def learn(x, weight):
    raw = frames(x)[weight > 0]
    w = weight[weight > 0].reshape(-1, 1)/weight.sum()
    mean = (w*raw).sum(0)
    centered = raw-mean
    cov = centered.T@(w*centered)
    var, rotation = torch.linalg.eigh((cov+cov.T)/2)
    require(var[-2] > var[-3] and var[-2] > 0, "PCA gap")
    return Dictionary(mean, rotation[:, -2:].flip(1)), float(var[-2:].sum()/var.sum())


@dataclass
class Readout:
    key: str
    dictionary: Dictionary
    xm: object = None
    sd: object = None
    ym: object = None
    beta: object = None

    def encode(self, x, lengths, z, donor=False):
        if self.key in ("cosine", "pca"):
            return self.dictionary.encode(x).float()
        source = features(self.key, z, lengths, donor)
        code = ((source-self.xm)/self.sd)@self.beta+self.ym
        return code.reshape(len(z), 64, 2).float()


def ridge_grid(key, dictionary, x, lengths, z, rows, counts):
    width = 128 if key == "terminal" else 2
    wt = counts if key == "terminal" else rows
    used = wt > 0
    xx = features(key, z, lengths)[used]
    yy = dictionary.encode(x).reshape(*used.shape, width)[used]
    w = wt[used].reshape(-1, 1)/wt.sum()
    require(w.shape == (len(xx), 1), "weight vector")
    xm, ym = (w*xx).sum(0), (w*yy).sum(0)
    sd = ((xx-xm).square()*w).sum(0).sqrt().clamp_min(1e-12)
    scaled = (xx-xm)/sd
    gram, rhs = scaled.T@(w*scaled), scaled.T@(w*(yy-ym))
    eye = torch.eye(len(xm), dtype=gram.dtype)
    for lam in RIDGE:
        beta = torch.linalg.solve(gram+lam*eye, rhs)
        require(bool(torch.isfinite(beta).all()), "finite ridge")
        yield lam, Readout(key, dictionary, xm, sd, ym, beta)


def select(train, val, z, zv, ids):
    best, trace, stats, costs = {}, {k: [] for k in METHODS}, {}, {k: 0 for k in (*METHODS, "dictionary")}
    x, lengths, _ = train

    def offer(key, steps, lam, arm):
        code = arm.encode(*val[:2], zv)
        score = mse(arm.dictionary.decode(code), val)[0]
        trace[key].append([steps, lam, score])
        if key not in best or score < best[key][0]:
            best[key] = (score, steps, lam, arm)

    start = ns()
    offer("cosine", 0, 0., Readout("cosine", cosine()))
    costs["cosine"] += ns()-start
    for steps in (50, 100):
        start = ns()
        rows, counts, meta = weights(train, ids[:16*steps])
        d, share = learn(x, rows)
        stats[str(steps)] = dict(meta, retained_variance=share)
        costs["dictionary"] += ns()-start
        for key in METHODS[:-1]:
            start = ns()
            if key == "pca":
                offer(key, steps, 0., Readout(key, d))
            else:
                for lam, arm in ridge_grid(key, d, x, lengths, z, rows, counts):
                    offer(key, steps, lam, arm)
            costs[key] += ns()-start
    return best, trace, stats, costs
