"""Separate speaker verification from recognition using training-only within-speaker geometry."""

from pathlib import Path
import json
import numpy as np
import torch
from torch.nn.functional import normalize
from relation_results import check
from stream_gate import PEOPLE
from spike_bins import ARCHIVES
from price_targets import digest
from vocab_model import timer

BANKS = ["joint", "fine", "period", "coarse", "unwhitened"]
METHODS = ["self", "rival", "nearest"]


def load_raw(cache, root):
    x, y, person = [], [], []
    meta = {}
    for key, pin in ARCHIVES.items():
        with np.load(Path(root) / (key + ".npz"), allow_pickle=False) as a:
            check(json.loads(str(a["sources"])))
            assert str(a["pin"]) == pin
            h, p, w, label = [
                torch.from_numpy(a[k]) for k in ("hist", "period", "who", "y")
            ]
            mask = (
                torch.ones_like(w, dtype=torch.bool)
                if key == "train"
                else (w == 4) | (w == 5)
            )
            x.append((h[mask], p[mask]))
            y.append(label[mask])
            person.append(w[mask])
            meta[key] = dict(
                clock=json.loads(str(a["times"])),
                hist=digest(h),
                period=digest(p),
                events=int(h.sum()),
                rows=len(h),
            )
    h, p = [torch.cat(r).double() for r in zip(*x, strict=True)]
    w, label = torch.cat(person), torch.cat(y)
    fine = normalize(h.sqrt())
    coarse = normalize(h.reshape(len(h), 70, 10).sum(-1).sqrt())
    joint = torch.cat([fine, p], 1) / 2**0.5
    for k in PEOPLE:
        assert torch.equal(label[w == k], cache["features"][k][1])
    return [joint, fine, p, coarse, joint], w, meta


def unit(x):
    return normalize(x, dim=-1)


def bank(x, persons, whiten):
    bg = torch.ones_like(persons, dtype=torch.bool)
    for k in PEOPLE:
        bg &= persons != k
    fit = x[bg]
    labels, idx, counts = persons[bg].unique(return_inverse=True, return_counts=True)
    n, d = fit.shape
    assert n == 7158 and len(labels) == 9
    mu = fit.mean(0)
    members = torch.zeros((len(labels), d), dtype=x.dtype)
    members.index_add_(0, idx, fit)
    center = members / counts[:, None]
    z = x - mu
    if whiten:
        residual = fit - center[idx]
        cov = residual.T @ residual / (n - len(labels))
        lam = 0.1 * cov.diagonal().mean()
        cov.diagonal().add_(lam)
        L = torch.linalg.cholesky(cov)
        z = torch.linalg.solve_triangular(L, z.T, upper=False).T
    z = unit(z)
    ref = z[bg]
    total = torch.zeros_like(members)
    total.index_add_(0, idx, ref)
    prototypes = unit(total)
    leave = unit(total[idx] - ref)
    rivals = ref @ prototypes.T
    rivals.scatter_(1, idx[:, None], -torch.inf)
    nearest = rivals.amax(1)
    correct = (leave * ref).sum(1)
    assert torch.allclose(
        leave[0],
        unit(ref[(idx == idx[0]) & (torch.arange(len(idx)) > 0)].sum(0)),
        atol=1e-10,
    )
    return (
        {k: z[persons == k] for k in PEOPLE},
        ref,
        prototypes,
        torch.maximum(correct, nearest),
        nearest,
    )


def prepare(cache, root):
    clocks = {}
    with timer(clocks, "load"):
        source, persons, meta = load_raw(cache, root)
    all_banks = []
    for key, x in zip(BANKS, source, strict=True):
        with timer(clocks, key):
            all_banks.append(bank(x, persons, key != "unwhitened"))
    return all_banks, dict(
        source=meta,
        clock=clocks,
        train=7158,
        speakers=9,
        widths=[x.shape[1] for x in source],
    )


def profiles(data, speaker, support, takes):
    estimates = []
    calibrated = []
    rawstats = []
    for z, ref, prototypes, corr, near in data:
        group = z[speaker][support]
        # No test utterance enters the center or the calibration location.
        total = group.sum(0)
        center = unit(total)
        a = (unit(total - group) * group).sum(1)
        assert torch.allclose(a[0], unit(group[1:].sum(0)) @ group[0], atol=1e-10)
        b = ref @ center
        g = (group @ prototypes.T).amax(1)
        query = torch.cat([z[p][take] for p, take in zip(PEOPLE, takes, strict=True)])
        u = query @ center
        r = (query @ prototypes.T).amax(1)
        for high, low, value in [
            (a, b, u),
            (a - g, b - corr, u - r),
            (a - g, b - near, u - r),
        ]:
            h, l = high.mean(), low.mean()
            mid, half = (h + l) / 2, (h - l) / 2
            rawstats.append([float(h), float(l), float(high.std()), float(low.std())])
            s = (
                ((value - mid) / half).clamp(-2, 2)
                if half > 0
                else value.new_full(value.shape, -2.0)
            )
            estimates.append(s)
            calibrated.append(float(half))
    scores = torch.stack(estimates)
    assert torch.isfinite(scores).all()
    return scores, calibrated, rawstats
