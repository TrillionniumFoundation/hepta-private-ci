"""Finite feedback graph using the pinned 2026-12-14 financial field.

This generalizes the old one-edge clocked ODE. It is distinct from the newer
moving-boundary renewal operator. State order is (x, h, z) per neuron.
"""
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "reference"))
from liquidity_field import channels_numpy, condition_numpy, prepare_numpy


class Profile:
    def __init__(self, settings):
        self.settings = settings
        self.low, self.high = settings["clock_domain"]
        self.eta = np.asarray(settings["eta"], dtype=float)
        self.epsilon = np.asarray(settings["epsilon"], dtype=float)
        self.amplitude = np.asarray(settings["amplitude"], dtype=float)
        self.n = len(self.eta)
        if self.epsilon.shape != (self.n,) or self.amplitude.shape != (self.n,):
            raise ValueError("per-neuron parameters have different shapes")
        if np.any(self.eta <= 0) or np.any(self.epsilon <= 0) or np.any(self.amplitude <= 0):
            raise ValueError("positive adaptation, recovery and observable amplitude required")
        self.static = prepare_numpy(HERE / "reference/liquidity_field_table_v1.json",
            "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8")
        self.bpoly = self.static["matrix"][:, 0]
        self.bdpoly = chebder(self.bpoly) / self.static["half"]
        self.bddpoly = chebder(self.bdpoly) / self.static["half"]

    def q(self, x):
        return (x-self.low)*(self.high-x)/(-self.low*self.high)

    def qprime(self, x):
        return (self.low+self.high-2*x)/(-self.low*self.high)

    def fold(self, x, z):
        return self.qprime(x)*(2*x-z)+2*self.q(x)

    def boundary(self, z):
        z = np.asarray(z)
        tanh = np.tanh(z)
        ell = self.static["mid"]+self.amplitude*tanh
        normal = (ell-self.static["mid"])/self.static["half"]
        conditioned = condition_numpy(self.static, ell)
        bz = chebval(normal, self.bdpoly)*self.amplitude*(1-tanh*tanh)
        bzz = (chebval(normal, self.bddpoly)*self.amplitude**2*(1-tanh*tanh)**2
            -2*chebval(normal, self.bdpoly)*self.amplitude*tanh*(1-tanh*tanh))
        return conditioned, bz, bzz

    def boundary_one(self, z, node):
        ell = self.static["mid"]+self.amplitude[node]*np.tanh(z)
        normal = (ell-self.static["mid"])/self.static["half"]
        b = chebval(normal, self.bpoly)
        bz = chebval(normal, self.bdpoly)*self.amplitude[node]*(1-np.tanh(z)**2)
        return b, bz

    def guard(self, x):
        width, strength = self.settings["guard_width"], self.settings["guard_strength"]
        def smooth(value):
            middle = value*value*(3-2*value)
            return np.where(value <= 0, 0., np.where(value >= 1, 1., middle))
        return strength*(smooth((self.low+2*width-x)/width)
                         -smooth((x-(self.high-2*width))/width))

    def features(self, x, z):
        conditioned, bz, bzz = self.boundary(z)
        values = channels_numpy(conditioned, np.asarray(x))
        return {"b": conditioned["b"], "bz": bz, "bzz": bzz,
                "A": values[..., 1], "R": values[..., 2], "q": self.q(x),
                "message": conditioned["b"]/self.settings["message_scale"]}

    def known_force(self, times, phase):
        t = np.asarray(times)[..., None]
        frequencies = np.asarray(self.settings["forcing_frequencies"])
        phases = np.asarray(phase)
        amplitude = np.asarray(self.settings["forcing_amplitudes"])
        return amplitude*(np.sin(t*frequencies+phases)
            +.35*np.sin(t*(1.73*frequencies)+.5*phases))

    def rhs(self, t, state, weights, gains, phase):
        y = np.asarray(state).reshape(self.n, 3)
        x, h, z = y[:, 0], y[:, 1], y[:, 2]
        if not np.isfinite(y).all() or np.any(x <= self.low) or np.any(x >= self.high):
            raise ValueError("state outside financial field domain")
        c = self.features(x, z)
        raw_z = self.eta*(2*x-z)
        base = (-(1+.25*c["A"]/(1+c["A"]))* (x-self.settings["restoring_target"])
            +self.guard(x)+self.known_force(t, phase)-c["bz"]*raw_z)
        dx = c["q"]*(base-gains*c["R"]+h+weights@c["message"])
        dh = c["q"]*self.epsilon*(gains*c["R"]-h)
        dz = c["q"]*raw_z
        return np.stack((dx, dh, dz), axis=-1).ravel()
