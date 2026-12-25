"""Analytic temporal second moments and matched spike trials at fixed SHD representations."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
from time import process_time as cpu
import numpy as np
import torch
from torch import nn
from torch.nn.functional import one_hot
import renewal_correction as core
from renewal_correction import g, c, BIAS

POPS = (4, 32, 256)
BIASES = (0.25, 0.65)
METHODS = ("direct", "bp")
HEADS = (
    "original",
    "ridge",
    "isotropic",
    "diagonal",
    "temporal",
    "mean",
    "moment",
    "draw1",
    "draw8",
)
RIDGE = 0.005
REPS = 12


def charge(x):
    # Avoid evaluating unused slopes in the BP and sampling paths.
    y = x.clamp_min(0.0)
    z = (-y).exp()
    zz = z * z
    gap = -torch.expm1(-y)
    equity = (
        gap.square() * (core.A * (2 + z) + core.U * (3 + 2 * z + zz)) + core.W * (y * zz * zz - gap)
    ) / core.B
    put = (1 + 3 * y) * z * zz
    hit = torch.where(
        x >= 0.0, (0.625 + 0.5 * y) * zz, 1.0 - 0.375 * torch.exp(2 * x.clamp_max(0.0))
    )
    return (9 * equity + 27 * put) / 64, hit


def signal(b):
    return 6 * (b - 0.375)


def path(u):
    b = a = torch.full_like(u[:, 0], 0.5)
    out = []
    for v in u.unbind(1):
        s, f = charge(BIAS - v - g * b)
        b, a = 0.25 * b + s + c * a * f, 0.5 + 0.5 * a - a * f
        out.append(signal(b))
    return torch.stack(out, 1)


class Encoder(nn.Module):
    def __init__(self, seed, offset):
        super().__init__()
        torch.manual_seed(seed)
        self.blocks = nn.ModuleList([nn.Linear(70, 24), nn.Linear(24, 24)])
        self.head = nn.Linear(192, 20)
        self.offset = offset
        for layer in self.blocks:
            nn.init.normal_(layer.weight, std=0.2 / layer.in_features**0.5)
            nn.init.zeros_(layer.bias)

    def stage(self, layer, x):
        return path(layer(x) + self.offset)

    def last_input(self, x):
        return self.blocks[1](self.stage(self.blocks[0], x)) + self.offset

    def forward(self, x):
        return self.head(path(self.last_input(x)).flatten(1))


@torch.no_grad()
def moments(u, n):
    # Inter-unit covariances vanish conditional on the deterministic first layer.
    m, t, d = u.shape
    if n < 2 or n % 2 or t < 1 or u.dtype != torch.double:
        raise ValueError("moment dimensions")
    state = core.start(torch.full_like(u[:, 0], 0.5))
    wb = wa = u.new_empty(m, d, 0)
    H = u.new_zeros((t, d, t, d))
    eye = torch.arange(d)
    means = []
    margins = []
    for i, v in enumerate(u.unbind(1)):
        x = BIAS - v - g * state.b
        eps = (1.0 / 1024) / n
        s0, f0 = charge(x - eps)
        s1, f1 = charge(x + eps)
        ds, df = (s1 - s0) / (2 * eps), (f1 - f0) / (2 * eps)
        _, f = charge(x)
        aa, ab = 0.5 - f, g * state.a * df
        bb, ba = 0.25 - g * (ds + c * state.a * df), c * f
        wb, wa = (
            bb[:, :, None] * wb + ba[:, :, None] * wa,
            ab[:, :, None] * wb + aa[:, :, None] * wa,
        )
        margins.append(x)
        state = core.step(state, v, n)
        vb, bc, _ = state.cov
        wb = torch.cat((wb, vb[:, :, None]), 2)
        wa = torch.cat((wa, bc[:, :, None]), 2)
        block = 36 * wb.mean(0)
        for j in range(i + 1):
            H[i, eye, j, eye] = H[j, eye, i, eye] = block[:, j]
        means.append(signal(state.b + state.hb))
    return torch.stack(means, 1).flatten(1), H.reshape(t * d, t * d), torch.stack(margins, 1)


def terms(u):
    # Fast branch only for previously computed drives. No random values are cached.
    return [(BIAS - v) for v in u.unbind(1)]


@torch.no_grad()
def sample(drives, n, rng):
    if n < 2 or n % 2:
        raise ValueError("positive even population required")
    b = half = torch.full_like(drives[0], 0.5)
    r = half * n
    out = []
    for v in drives:
        s, f = charge(v - g * b)
        h = torch.binomial(r, f, generator=rng)
        l = torch.binomial(n - r, half, generator=rng)
        b = 0.25 * b + s + c * h / n
        r = r - h + l
        out.append(signal(b))
    return torch.stack(out, 1).flatten(1)


def stats(x, y):
    return (x.mean(0), x.T @ x / len(x), x.T @ y / len(x))


def solve(data, prior, C):
    center, G, A = data
    E = G - center[:, None] * center[None, :] + C
    E.diagonal().add_(RIDGE)
    b = A - center[:, None] * prior
    W = torch.cholesky_solve(b, torch.linalg.cholesky(E))
    err = (E @ W - b).abs().max()
    assert err < 1.0e-9
    return W, prior - center @ W


def energy(coeff, data, prior, C, penalty=False):
    # Independent expanded squared-error formula for one-hot outputs.
    W, b = coeff
    center, G, A = data
    loss = 1.0 + b @ b - 2 * b @ prior + 2 * (center @ W) @ b + (((G + C) @ W - 2 * A) * W).sum()
    if penalty:
        loss = loss + RIDGE * (W * W).sum()
    return float(loss)


def convert(pair, mean, scale):
    W, b = pair
    w = W / scale[:, None]
    return w, b - mean @ w


def measure(weights, x, y, h):
    scores = torch.einsum("nd,kdc->knc", x, weights[0]) + weights[1][:, None, :]
    scores[0] = scores[0].softmax(-1)
    assert bool(scores.isfinite().all())
    guess = scores.argmax(2)
    square = (scores - one_hot(y, 20)[None]).square().sum(2).mean(1)
    hits = guess == y[None]
    persons = (hits.double() @ one_hot(h.long(), 12).double()).long()
    return square, persons, guess.byte()


def joint(pairs):
    return tuple(torch.stack(v) for v in zip(*pairs, strict=True))


def fingerprint(x):
    return sha256(x.contiguous().numpy().tobytes()).hexdigest()


def report(scores):
    sq, who, guesses = (torch.stack(rows) for rows in zip(*scores, strict=True))
    # Paired per-repeat losses and counts, plus speaker totals over repeats.
    return dict(
        mse=sq.tolist(),
        hit=who.sum(2).tolist(),
        speaker=who.sum(0).tolist(),
        pred=fingerprint(guesses),
    )


@torch.no_grad()
def readouts(u, Y, test, y, h, source, seed, n, root, name, reps=REPS):
    prior = Y.mean(0)
    start = cpu()
    base = path(u).flatten(1)
    sd, mu = torch.std_mean(base, dim=0, correction=0)
    sd = sd.clamp_min(0.001)
    X = (base - mu) / sd
    A = stats(X, Y)
    zero = base.new_zeros(len(sd), len(sd))
    original = (source.weight.T.double(), source.bias.double())
    ridge = solve(A, prior, zero)
    base_time = cpu() - start
    start = cpu()
    mean, noise, margins = moments(u, n)
    C = noise / sd[:, None] / sd[None, :]
    Z = (mean - mu) / sd
    D = stats(Z, Y)
    timing = cpu() - start
    start = cpu()
    full = solve(D, prior, C)
    spent = cpu() - start
    s = C.diagonal()
    diag = s.diag()
    avg = torch.eye(len(s), dtype=s.dtype) * s.mean()
    coeff = [
        ridge,
        solve(A, prior, avg),
        solve(A, prior, diag),
        solve(A, prior, C),
        solve(D, prior, zero),
        full,
    ]
    minimum = float(torch.linalg.eigvalsh(C)[0])
    assert minimum > -1.0e-9
    start = cpu()
    rng = torch.Generator().manual_seed(203 * seed + n)
    drives = terms(u)
    accum = None
    empirical = []
    seconds = []
    for r in range(8):
        trial = stats((sample(drives, n, rng) - mu) / sd, Y)
        accum = trial if accum is None else tuple(a + b for a, b in zip(accum, trial, strict=True))
        if r in (0, 7):
            sample_stats = tuple(a / (r + 1) for a in accum)
            before = cpu()
            fitted = solve(sample_stats, prior, zero)
            empirical.append(fitted)
            seconds.append(cpu() - start)
            if r == 0:
                start += cpu() - before
    coeff += empirical
    regret = [energy(p, D, prior, C, True) - energy(full, D, prior, C, True) for p in coeff]
    assert min(regret) > -1.0e-10
    actual = [energy(p, sample_stats, prior, zero) for p in coeff]
    expected = [energy(p, D, prior, C) for p in coeff]
    weights = joint([original] + [convert(p, mu, sd) for p in coeff])
    data = torch.cat((weights[0], weights[1][:, None]), 1)
    sha = fingerprint(data)
    if root is not None:
        np.save(root / f"{name}_{n}.npy", data.numpy(), allow_pickle=False)
    continuous = report([measure(weights, path(test).flatten(1), y, h)])
    start = cpu()
    trials = []
    dr = terms(test)
    for j in range(reps):
        rng = torch.Generator().manual_seed(53100 + 311 * seed + 100000 * n + j)
        trials.append(measure(weights, sample(dr, n, rng), y, h))
    return dict(
        n=n,
        mean_rms=float((Z - X).square().mean().sqrt()),
        near=float((margins.abs() < 0.1).double().mean()),
        trace=float(C.trace()),
        low=minimum,
        off=float((C - diag).norm() / C.norm()),
        residual=regret,
        train=actual,
        theory=expected,
        model=sha,
        clock=[base_time, timing, spent, *seconds, cpu() - start],
        continuous=continuous,
        events=report(trials),
    )


def fit_model(x, y, seed, offset, method):
    import roll_audio as common

    start = cpu()
    net = Encoder(seed, offset)
    if method == "bp":
        loss = common.fit(net, x, y, seed)
    else:
        f, Y = common.project(net, x, y, seed, True)
        common.head(net, f, Y, 5)
        loss = []
    elapsed = cpu() - start
    assert sum(p.numel() for p in net.parameters()) == 6164
    net.eval()
    return net, elapsed, loss


def benchmark(root, dest, split, i, smoke=False):
    from roll_audio import features, folder, SEEDS

    x, y, e, z, h = folder(root, i) if split == "fold" else features(root, "bands")
    seed = SEEDS[i]
    assert (len(x), x.shape[1], x.shape[2]) == (len(y), 8, 70)
    assert max(h) < 12 and y.min() == 0 and y.max() == 19
    if smoke:
        x, y, e, z, h = x[:768], y[:768], e[:64], z[:64], h[:64]
    jobs = [(m, b) for m in METHODS for b in BIASES]
    random.Random(744 + seed).shuffle(jobs)
    dest.mkdir(exist_ok=True, parents=True)
    for m, b in jobs:
        name = f"{split}_{i}_{m}_{round(100*b)}"
        net, elapsed, loss = fit_model(x, y, seed, b, m)
        with torch.no_grad():
            start = cpu()
            u = net.last_input(x).double()
            forward = cpu() - start
            v = net.last_input(e).double()
            state = {k: a.numpy() for k, a in net.state_dict().items()}
            sha = sha256(
                b"".join(k.encode() + state[k].tobytes() for k in sorted(state))
            ).hexdigest()
            np.savez(dest / f"{name}.npz", **state)
            cases = []
            for n in POPS:
                item = readouts(
                    u,
                    one_hot(y, 20).double(),
                    v,
                    z,
                    h,
                    net.head,
                    seed,
                    n,
                    dest,
                    name,
                    2 if smoke else REPS,
                )
                cases.append(item)
                print(
                    name,
                    n,
                    round(elapsed, 4),
                    np.mean(item["events"]["hit"], 0).round(1).tolist(),
                    flush=True,
                )
        doc = dict(
            split=split,
            index=i,
            seed=seed,
            method=m,
            bias=b,
            train=len(x),
            test=len(e),
            counts=torch.bincount(h.long(), minlength=12).tolist(),
            fit=elapsed,
            loss=loss,
            forward=forward,
            drive=fingerprint(u),
            held=fingerprint(v),
            model=sha,
            cases=cases,
        )
        (dest / f"{name}.json").write_text(
            json.dumps(doc, separators=(",", ":"), allow_nan=False) + "\n"
        )


def warm():
    gen = torch.Generator().manual_seed(3434)
    x = torch.randn(512, 8, 70, generator=gen)
    y = torch.arange(512) % 20
    for label in METHODS:
        net, _, _ = fit_model(x, y, 345, 0.25, label)
    with torch.no_grad():
        u = net.last_input(x).double()
        readouts(u, one_hot(y, 20).double(), u, y, y % 12, net.head, 31, 32, None, "warm", 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("split", choices=("official", "fold"))
    parser.add_argument("indices", nargs="+", type=int)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    warm()
    for index in args.indices:
        benchmark(args.root, args.dest, args.split, index, args.smoke)
