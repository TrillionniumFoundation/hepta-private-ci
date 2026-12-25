"""Directly fitted age-three receiver and matched speaker-transfer controls."""

import time

import torch
from hearing import CENTER, SLOPE, TABLE
from paired import RHO, kernel, speed
from torch.nn import functional as F

from hear_search import basis
from maturity import ages, lag, receiver

ARMS = ["linear", "projection", "accumulate", "young", "cross", "hybrid", "sighybrid"]


def project(x, y):
    mu = x.mean((0, 1))
    sd = x.std((0, 1), correction=0).clamp_min(1e-4)
    wb = basis((x - mu) / sd, y, "time", 0.45)
    w = wb[:-1] / sd[:, None]
    return w, wb[-1] - mu @ w


def features(z, arm):
    if arm == "projection":
        return z.flatten(1)
    v = torch.sigmoid(4 * SLOPE * z) if arm == "sighybrid" else speed(CENTER + z, TABLE)
    c = 2 * v - 1
    if arm in ("hybrid", "sighybrid"):
        a = ages(v)
    elif arm == "cross":
        a = 0
    elif arm == "young":
        a = (RHO / torch.pi) * torch.sin(2 * torch.pi * v)
    elif arm == "accumulate":
        s = v.cumsum(1)
        a = (RHO / torch.pi) * (
            torch.sin(2 * torch.pi * s) - torch.sin(2 * torch.pi * lag(s))
        )
    else:
        raise ValueError(arm)
    msg = kernel(16, v) @ torch.cat((c + a, c - a), -1)
    pair = receiver(msg, "hybrid")
    return pair.unflatten(1, (8, 2)).mean(2).flatten(1)


def transform(x, arm, proj):
    if arm == "linear":
        return x.flatten(1)
    w, b = proj
    return torch.cat([features(q @ w + b, arm) for q in x.split(192)])


def readout(x, y):
    mu = x.mean(0)
    z = F.normalize(x - mu)
    gram = z.T @ z
    cross = z.T @ F.one_hot(y, 20).float()
    w = torch.linalg.solve(gram + 3 * torch.eye(len(gram)), cross)
    return mu, w


def fit(x, y, arm, proj):
    start = time.perf_counter()
    mu, w = readout(transform(x, arm, proj), y)
    return (mu, w), time.perf_counter() - start


def zscore(scores):
    return (scores - scores.mean(0)) / scores.std(0, correction=0).clamp_min(1e-6)


def laplacian(space, k):
    if space.ndim != 2 or not k < len(space):
        raise ValueError("need more independent samples")
    z = F.normalize(space - space.mean(0))
    sim = z @ z.T
    sim.fill_diagonal_(-torch.inf)
    idx = sim.topk(k, 1).indices
    graph = torch.zeros_like(sim).scatter_(1, idx, 1 / k)
    a = (graph + graph.T) / 2
    return torch.diag(a.sum(1)) - a


def operators(space):
    for k in (8, 24):
        lap = laplacian(space, k)
        eye = torch.eye(len(space))
        for reg in (1, 4, 16):
            yield f"k{k}_reg{reg}", torch.linalg.cholesky(eye + reg * lap)


def combined(space, scores):
    """Each score matrix has 20 columns. Smoothing uses no labels or ordering."""
    data = {**scores, **{"scaled_" + k: zscore(s) for k, s in scores.items()}}
    result = {k + "_raw": z for k, z in data.items()}
    b = torch.cat(list(data.values()), 1)
    for name, ch in operators(space):
        out = torch.cholesky_solve(b, ch)
        for k, z in zip(data, out.split(20, 1), strict=True):
            result[k + "_" + name] = z
    return result


def hit(z, y):
    return int((z.argmax(1) == y).sum())
