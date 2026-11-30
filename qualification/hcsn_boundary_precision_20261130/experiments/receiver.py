"""Four-bin Hepta receiver from #7536, with four temporal pools for 8-row digits.

Upstream model.py and quotes.json at TrillionniumFoundation/hepta-private-ci
f400d2384831a3fb704fb0c2cff0e8a6175e00e4,
qualification/hcsn_prospective_walls_20261130/coco_pairs/.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.special import ndtr

GAIN = .2935240822179327
DT, SIGMA = .25, .23
MU = .08 - .02 - SIGMA**2 / 2
GRID = np.array([.075, .225, .375, .525])
RESET = np.array([0., .5, .5, 0.])
QUOTES = np.array([
    [[1.7969588717988791,15.910294171353643],[12.217979608290548,10.958983997546367],
     [26.297233279468433,7.548529836407124],[41.44404894338913,5.199414717996306]],
    [[2.759323304504984,29.13099816664368],[19.268100815159666,20.065382783154366],
     [42.39478559197524,13.821002079342595],[68.08197667993564,9.519883101236463]]])


def transfer_kernel():
    axis = np.linspace(-4, 4, 1025)
    v = axis[:, None]
    x = GRID[None, :]
    vol = SIGMA * np.sqrt(DT)
    tilt = np.exp(-2 * v * x / SIGMA**2)
    pos, reflected = x + v * DT, -x + v * DT
    fire = ndtr(-pos / vol) + tilt * ndtr(reflected / vol)

    def mass(mean, lo, hi):
        l, r = (lo - mean) / vol, (hi - mean) / vol
        return np.where(l > 0, ndtr(-l) - ndtr(-r), ndtr(r) - ndtr(l))

    edges = [0, .15, .30, .45, np.inf]
    bins = [mass(pos, a, b) - tilt * mass(reflected, a, b) for a, b in zip(edges[:-1], edges[1:])]
    p = np.maximum(np.stack([fire, *bins], -1), 0)
    p /= p.sum(axis=-1, keepdims=True)
    return PchipInterpolator(axis, p, axis=0)


def features(images, arm, seed, batch_size=64):
    if arm == "pixels":
        return images.reshape(len(images), -1), {}
    rng = np.random.default_rng(seed)
    proj = rng.normal(size=(8, 16)) / np.sqrt(8)
    bias = rng.normal(scale=.12, size=16)
    recurrent = rng.normal(size=(16, 16)) / np.sqrt(16)
    kernel = None if arm == "lif" else transfer_kernel()
    output = []
    max_mass_error = 0.
    for start in range(0, len(images), batch_size):
        seq = (images[start:start + batch_size] - .2) @ proj + bias
        n, _, width = seq.shape
        wall = np.zeros((n, width))
        live = np.broadcast_to(RESET, (n, width, 4)).copy()
        refrac = np.zeros_like(wall)
        equity, put = RESET @ QUOTES.mean(0)
        mem, spk = np.zeros_like(wall), np.zeros_like(wall)
        signals = []
        for x in seq.transpose(1, 0, 2):
            if arm == "lif":
                voltage = 1 / (1 + np.exp(-1)) * mem + x + spk @ recurrent
                spk = (voltage >= 1.).astype(float)
                mem = voltage - spk
                signals.append(spk + .5 * mem)
                continue
            drive = np.tanh(x + wall @ recurrent + .25 * refrac)
            next_wall = np.log1p(GAIN * drive)
            center = (live @ GRID) / np.maximum(live.sum(-1), 1e-9)
            force = np.logaddexp(0., -1.5) * (np.tanh(equity / 20) * (.3 - center) - np.tanh(put / 20))
            drift = MU - .7 * drive + (force if arm == "physical" else 0.) + (wall - next_wall) / DT
            p = np.maximum(kernel(np.clip(drift, -4, 4)), 0.)
            p /= p.sum(-1, keepdims=True)
            absorb_and_live = np.einsum('bwg,bwgj->bwj', live, p)
            live = absorb_and_live[:, :, 1:] + refrac[:, :, None] * RESET
            refrac = absorb_and_live[:, :, 0]
            max_mass_error = max(max_mass_error, float(abs(live.sum(-1) + refrac - 1).max()))
            table = QUOTES[0] + ((drive + 1) / 2)[:, :, None, None] * (QUOTES[1] - QUOTES[0])
            equity, put = np.einsum('bwg,bwgc->cbw', live, table)
            signals.append(next_wall / GAIN + .4 * refrac + .15 * np.tanh(equity / 20) - .15 * np.tanh(put / 20))
            wall = next_wall
        output.append(np.stack(signals, axis=1).reshape(n, 4, 2, width).mean(2).reshape(n, 64))
    return np.concatenate(output), {"max_mass_error":max_mass_error}
