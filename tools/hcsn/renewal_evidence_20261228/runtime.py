"""NumPy full-width consumer for evidence v1. See upstream/model.py for the ODE."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import numpy as np

from ..direct_stem_20261227.program import config_for, tensor_specs, FAMILIES
from ..foundation_20261227.artifacts import CheckpointReader
from .program import SCHEMA


def coefficients(x, clock):
    # Explicit fractions from the frozen Erlang channel boundary conditions.
    d1 = Fraction(5, 9)
    d2 = (1+4*d1)/9
    r = (3*d2-Fraction(2, 3)*d1)/(3-Fraction(2, 3))
    j = 2*(d2-r)
    w = 3*j/5
    u = (j+6*w)/5
    k = 3-2*d2
    b = (k/2+u-w)/3
    a = k/4-b-u
    y = np.maximum(.825-x, 0)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = np.clip(gap**2*(float(a/b)*(2+z)+float(u/b)*(3+2*z+z*z))
                   + float(w/b)*(y*z**4-gap), 0, 1)
    put = np.clip((1+3*y)*np.exp(-3*y), 0, 1)
    hit = np.where(.825 >= x, (.625+.5*y)*z*z, 1-.375*np.exp(2*np.minimum(.825-x, 0)))
    dt = .05+.95/(1+np.exp(-clock))
    lam = .5+hit
    steady = .5/lam
    target = (3*call+9*put+4*steady*hit)/16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    v = (lam-.75)*dt
    near = abs(v) < 1.e-4
    phi = np.where(near, 1+v*(-.5+v*(1/6-v/24)), -np.expm1(-v)/np.where(near, 1., v))
    cross = .1875*hit*dt*db*phi
    return db, cross, -np.expm1(-.75*dt)*target-cross*steady, da, -np.expm1(-lam*dt)*steady


def scan(drive, clock, previous=None, reset=False):
    db, cross, rb, da, ra = coefficients(drive, clock)
    b = ready = np.full_like(drive[:, 0], .5)
    if previous is not None:
        b, ready = previous
        if any(v.shape != drive[:, 0].shape or v.dtype != np.float32 or
               not ((v >= 0) & (v <= 1)).all() for v in previous):
            raise ValueError("invalid renewal state")
    history = np.empty_like(drive)
    for t in range(drive.shape[1]):
        if reset:
            b = ready = .5
        b, ready = (db[:, t]*b+cross[:, t]*ready+rb[:, t], da[:, t]*ready+ra[:, t])
        history[:, t] = b
    if not (((history >= 0) & (history <= 1)).all() and ((ready >= 0) & (ready <= 1)).all()):
        raise ArithmeticError("state bound")
    return 6*(history-.375), (b, ready)


def linear(x, w, b):
    return (x.reshape(-1, x.shape[-1]) @ w.T + b).reshape(*x.shape[:-1], -1)


class Reader(CheckpointReader):
    def __init__(self, path):
        super().__init__(path, cache_chunks=2)
        self.identity = sha256((Path(path)/"manifest.json").read_bytes()).hexdigest()
        m = self.manifest["metadata"]
        if m["schema"] != SCHEMA:
            raise ValueError("wrong model")
        self.size = m["preset"]
        self.cfg = config_for(self.size)
        expected = {s.name:s.shape for s in tensor_specs(self.cfg)}
        if {n:tuple(v["shape"]) for n, v in self.tensors.items()} != expected:
            raise ValueError("wrong model layout")
        self.used = set()

    def weight(self, k):
        t = self.tensors[k]
        self.used.add(k)
        return self.read_slice(k, 0, t["numel"]).reshape(t["shape"]).copy()

    def pair(self, name):
        return self.weight(name+".weight"), self.weight(name+".bias")

    def forward(self, x, states=None, reset=False):
        if (x.ndim != 3 or min(x.shape) < 1 or x.shape[-1] != 32 or x.dtype != np.float32
                or not (abs(x) <= 1).all()):
            raise ValueError("invalid event tensor")
        if states is not None and len(states) != self.cfg.layers:
            raise ValueError("invalid layer count")
        h = linear(x, *self.pair("input_projection"))
        end = []
        for i in range(self.cfg.layers):
            prefix = f"blocks.{i}."
            z = h/np.sqrt((h*h).mean(axis=-1, keepdims=True)+self.cfg.rms_eps)
            drive = linear(z, *self.pair(prefix+"drive"))
            clock = linear(z, *self.pair(prefix+"time"))
            gate = linear(z, *self.pair(prefix+"gate"))
            boundary, state = scan(drive, clock, None if states is None else states[i], reset)
            end.append(state)
            mixed = boundary/(1+np.exp(-gate))
            h += self.cfg.effective_residual_scale * linear(mixed, *self.pair(prefix+"out"))
        heads = {name:linear(h, *self.pair("heads."+name)) for name in FAMILIES}
        if not all(np.isfinite(a).all() for a in [h, *heads.values()]):
            raise ArithmeticError("non-finite output")
        return h, heads, end
