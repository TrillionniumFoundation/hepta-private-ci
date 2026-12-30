"""Fixed-BASE HX -> opposed renewal -> raw positive theta memory -> readout.

Only the byte-to-distance chart and readout are trainable. The financial
boundary and parameters are fixed. This is a declared neural composition,
not a financial moving-boundary solution or an endogenous stochastic closure.
"""
import hashlib
import importlib.util
import math
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[3]
PINS = {
    "hx": ("tools/hcsn/hx_renewal_20261229/model.py", "e5b51df43b62437990803d17732fc302db7724a2"),
    "opposed": ("tools/hcsn/hx_opposed_20261229/model.py", "3ad1e14da0d8ed0fafde1c54ad4e205d10408132"),
    "memory": ("tools/hcsn/theta_memory_20261229/memory.py", "b65e4ad9439284301ed2e1b6d898b758874d5517"),
    "readout": ("tools/parameter_field/observable_readout.py", "da657b41854b7a69cb48e432234a4a27bd949eca"),
    "corpus": ("research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py", "43953d7a18602c8836589b3dd2468b505a814b0e"),
    "risk": ("tools/hcsn/renewal_risk_20261229/model.py", "2faed2071f1a38e21528f4ca77d952941825aaf5"),
}


def load_source(name):
    relative, expected = PINS[name]
    path = ROOT / relative
    data = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected:
        raise ImportError(f"source pin mismatch: {relative}")
    module_name = "integrated_hx_theta_source_" + name
    if module_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    return sys.modules[module_name]


class FixedHX(nn.Module):
    """Original raw-equity branch at one source-bound parameter tuple.

    x>=0.005 is above the original blend's upper limit (at most 0.002).
    Removable-denominator branches are absent at this fixed BASE. Autograd
    differentiates the implemented formulas in x, not a lookup table.
    """
    def __init__(self):
        super().__init__()
        hx = load_source("hx")
        kernel = hx.kernel
        hx.features(kernel.BASE, 0.1)
        scalar = kernel.FullHX([kernel.Dual(v, np.zeros(1)) for v in kernel.BASE])
        self.constants = {name: float(getattr(scalar, name).v) for name in (
            "r", "delta", "alpha", "m", "s2", "R", "a", "z", "zt", "eta",
            "gamma", "s", "c", "p", "q", "discount", "cost", "b")}
        c = self.constants
        for y in (c["a"], c["zt"]):
            if any(abs(c["z"] - u) < 0.01 * (1 + c["z"]) for u in (y, -y)):
                raise ValueError("fixed specialization requires a removable-denominator branch")

    @staticmethod
    def phi(x):
        return 0.5 * torch.erfc(-x / math.sqrt(2))

    @staticmethod
    def exp_cdf(exponent, argument):
        return torch.exp(exponent + torch.special.log_ndtr(argument))

    def interval(self, exponent, lo, hi):
        hi = torch.full_like(lo, hi)
        big = torch.where(lo > 0, torch.special.log_ndtr(-lo), torch.special.log_ndtr(hi))
        small = torch.where(lo > 0, torch.special.log_ndtr(-hi), torch.special.log_ndtr(lo))
        return torch.exp(exponent + big) * (-torch.expm1(small - big))

    def A(self, x, y):
        c = self.constants
        z, a, s, gamma, eta = (c[k] for k in ("z", "a", "s", "gamma", "eta"))
        result = torch.zeros_like(x)
        for u in (y, -y):
            exponent = 0.5 * (z * z - u * u) * s * s
            common = -self.interval(exponent - gamma * x, z * s - x / s, z * s)
            common = common + self.exp_cdf(exponent + eta * x, -x / s - z * s)
            positive = self.exp_cdf(-(a + u) * x, -x / s + u * s)
            negative = self.exp_cdf(-(a - u) * x, -x / s - u * s)
            constant = 0.5 * math.erfc(-u * s / math.sqrt(2))
            result = result + (torch.exp(-gamma * x) * constant + common - positive - negative) / (z - u)
        return result

    def forward(self, x):
        if x.dtype != torch.float64 or not torch.isfinite(x).all() or torch.any((x < .005) | (x > 1)):
            raise ValueError("fixed HX requires finite F64 distances in [0.005,1]")
        c = self.constants
        a, z, zt, s, gamma, eta, b = (c[k] for k in ("a", "z", "zt", "s", "gamma", "eta", "b"))
        hit = self.phi(-x / s - a * s) + self.exp_cdf(-2 * a * x, -x / s + a * s)
        put = self.exp_cdf((-a + zt) * x, -x / s - zt * s)
        put = put + self.exp_cdf((-a - zt) * x, -x / s + zt * s)
        equity = b * torch.exp(x) - c["delta"] * b / (z * c["s2"]) * torch.exp(-gamma * x) / (gamma + 1)
        equity = equity - c["cost"] / (z * c["s2"]) * (1 / eta - torch.expm1(-gamma * x) / gamma)
        equity = equity + (c["discount"] * c["q"] * self.A(x, a)
            - (c["alpha"] * b / c["m"] - c["c"] / c["R"]) * self.A(x, zt)) / (z * c["s2"])
        return torch.stack((equity / (equity + b), put, hit), dim=-1)


def _phi1(x):
    near = x.abs() < 1e-4
    safe = torch.where(near, torch.ones_like(x), x)
    series_x = torch.where(near, x, torch.zeros_like(x))
    series = 1 + series_x * (-.5 + series_x * (1/6 + series_x * (-1/24 + series_x * (1/120 - series_x/720))))
    return torch.where(near, series, -torch.expm1(-x) / safe)


def opposed_flow(channels, initial, dt=.125):
    """Frozen triangular map; tiny equal-rate quotient uses a bounded series."""
    call, put, hit = channels.unbind(-1)
    lam = .5 + hit
    eq = .5 / lam
    da = torch.exp(-lam * dt)
    db = torch.full_like(da, math.exp(-.75 * dt))
    integral = dt * db * _phi1((lam - .75) * dt)
    g = .75 * .25 * hit * integral
    rb = -math.expm1(-.75 * dt) * ((3 * (1 - call) + 9 * put) / 16 + .25 * hit * eq) - g * eq
    ra = -torch.expm1(-lam * dt) * eq
    maps = (db, g, rb, da, ra)
    step = 1
    while step < channels.shape[1]:
        d2, g2, b2, a2, r2 = (v[:, step:] for v in maps)
        d1, g1, b1, a1, r1 = (v[:, :-step] for v in maps)
        after = (d2*d1, d2*g1+g2*a1, d2*b1+g2*r1+b2, a2*a1, a2*r1+r2)
        maps = tuple(torch.cat((v[:, :step], tail), dim=1) for v, tail in zip(maps, after))
        step *= 2
    db, g, rb, da, ra = maps
    z0, a0 = initial
    z = db*z0[:, None] + g*a0[:, None] + rb
    ready = da*a0[:, None] + ra
    previous = torch.cat((a0[:, None], ready[:, :-1]), dim=1)
    events = hit * (eq*dt + (previous-eq)*(-torch.expm1(-lam*dt))/lam)
    return z, ready, events


class IntegratedHX(nn.Module):
    """One input-conditioned renewal layer and its carried positive memory."""
    def __init__(self, width=8):
        super().__init__()
        self.width, self.dt = width, .125
        self.hx = FixedHX()
        self.embedding = nn.Embedding(256, width, dtype=torch.float64)
        nn.init.normal_(self.embedding.weight, mean=-1., std=.5)
        self.head = nn.Linear(4*width+1, 256, bias=False, dtype=torch.float64)
        nn.init.normal_(self.head.weight, std=.01)
        bank = load_source("memory").from_tolerance(1e-5)
        self.memory_bound = bank.uniform_error_bound
        self.register_buffer("rates", torch.tensor(bank.rates.copy()))
        self.register_buffer("weights", torch.tensor(bank.weights.copy()))
        self.register_buffer("feature_mean", torch.zeros(4*width, dtype=torch.float64))
        self.register_buffer("feature_scale", torch.ones(4*width, dtype=torch.float64))

    def memory(self, drive, initial):
        """Exact bank response to ZOH post-renewal samples, not continuous z(s)."""
        length = drive.shape[1]
        times = torch.arange(length, device=drive.device, dtype=torch.float64) * self.dt
        decay = torch.exp(-times[:, None] * self.rates)
        gain = -torch.expm1(-self.rates*self.dt) / self.rates
        response = (decay*gain) @ self.weights
        positions = torch.arange(length, device=drive.device)
        lag = positions[:, None] - positions[None, :]
        triangular = response[lag.clamp_min(0)] * (lag >= 0)
        initial_decay = torch.exp(-(times[:, None]+self.dt)*self.rates)
        output = torch.einsum("ts,bsw->btw", triangular, drive)
        output = output + torch.einsum("bwm,tm->btw", initial, initial_decay*self.weights)
        final = initial*initial_decay[-1] + torch.einsum("btw,tm->bwm", drive, decay.flip(0)*gain)
        return output, final

    def features_from_preact(self, preact, state=None):
        if preact.ndim != 3 or preact.shape[-1] != self.width or preact.shape[1] < 1:
            raise ValueError("nonempty [batch,time,width] preactivation required")
        batch = preact.shape[0]
        if state is None:
            z0 = torch.full((batch, self.width), .5, device=preact.device, dtype=torch.float64)
            a0 = z0.clone()
            q0 = torch.zeros((batch, self.width, len(self.rates)), device=preact.device, dtype=torch.float64)
        else:
            z0, a0, q0 = state
        distance = .005 + .995 * torch.sigmoid(preact)
        channels = self.hx(distance)
        z, ready, events = opposed_flow(channels, (z0, a0), self.dt)
        memory, final_q = self.memory(z, q0)
        raw = torch.cat((z, ready, events, memory), dim=-1)
        normalized = (raw - self.feature_mean) / self.feature_scale
        hidden = torch.cat((normalized, torch.ones_like(normalized[..., :1])), dim=-1)
        return dict(hidden=hidden, raw_features=raw, state=(z[:, -1], ready[:, -1], final_q),
                    distance=distance, channels=channels, preact=preact)

    def forward(self, tokens, state=None):
        result = self.features_from_preact(self.embedding(tokens), state)
        result["logits"] = self.head(result["hidden"])
        return result
