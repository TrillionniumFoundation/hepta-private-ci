"""Persistent first-passage/reset filtering on a declared finite diffusion grid.

The fitted Markov generator is a spatial approximation to a Brownian neuron.
Uniformization evaluates its continuous-time transitions with an explicit
Poisson truncation budget. The upper grid endpoint is reflecting.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.special import gammainc


def bernoulli_rate(z):
    """Return B(z)=z/expm1(z) and its derivative, including the zero limit."""
    z = np.asarray(z, dtype=np.float64)
    if not np.isfinite(z).all() or np.any(np.abs(z) > 12):
        raise ValueError("finite fitted-drift coordinate with abs(z)<=12 required")
    small = np.abs(z) <= .05
    value, derivative = np.empty_like(z), np.empty_like(z)
    s = z[small]
    value[small] = 1-s/2+s*s/12-s**4/720+s**6/30240-s**8/1209600
    derivative[small] = -.5+s/6-s**3/180+s**5/5040-s**7/151200
    s = z[~small]
    em1 = np.expm1(s)
    value[~small] = s/em1
    derivative[~small] = (em1-s*(em1+1))/(em1*em1)
    return value, derivative


@dataclass(frozen=True)
class Grid:
    spacing: float
    cells: int
    reset_distance: float
    sigma: float
    drift_limit: float

    def __post_init__(self):
        values = (self.spacing, self.reset_distance, self.sigma, self.drift_limit)
        if not all(math.isfinite(v) and v > 0 for v in values):
            raise ValueError("positive finite grid parameters required")
        if isinstance(self.cells, bool) or not isinstance(self.cells, int) or not 4 <= self.cells <= 1024:
            raise ValueError("4..1024 cells required")
        ratio = self.reset_distance/self.spacing
        diffusion = .5*self.sigma*self.sigma
        scale = diffusion/self.spacing/self.spacing
        if (not math.isfinite(ratio) or not math.isfinite(diffusion) or diffusion <= 0
                or not math.isfinite(scale) or scale <= 0 or not math.isfinite(1/self.spacing)):
            raise ValueError("grid scale outside finite arithmetic contract")
        node = round(ratio)
        if not 1 <= node <= self.cells or abs(ratio-node) > 2e-12:
            raise ValueError("reset distance must be an exact declared positive grid node")
        coordinate = self.drift_limit*self.spacing/diffusion
        if not math.isfinite(coordinate) or coordinate > 12:
            raise ValueError("fitted-rate domain exceeded")
        object.__setattr__(self, "reset_index", node-1)
        up, down, _, _ = self.rates(np.array([self.drift_limit]))
        rate = float((up[0]+down[0])*1.05)
        if not math.isfinite(rate) or rate <= 0:
            raise ValueError("invalid uniformization rate")
        object.__setattr__(self, "uniform_rate", rate)

    def rates(self, drift):
        mu = np.asarray(drift, dtype=np.float64)
        if not np.isfinite(mu).all() or np.any(np.abs(mu) > self.drift_limit*(1+2e-14)):
            raise ValueError("drift outside fixed grid contract")
        diffusion = .5*self.sigma*self.sigma
        z = mu*self.spacing/diffusion
        bp, dbp = bernoulli_rate(z)
        bm, dbm = bernoulli_rate(-z)
        scale = diffusion/self.spacing/self.spacing
        return scale*bm, scale*bp, -dbm/self.spacing, dbp/self.spacing


@dataclass(frozen=True)
class Observation:
    features: np.ndarray
    durations: np.ndarray
    symbols: np.ndarray
    labels: np.ndarray


class PersistentWrite:
    """Endpoint-symbol likelihood with continuous membrane state between windows.

    All windows use the same fixed spatial grid, diffusion and reset location.
    Only the linear drift weights are learned. ``memory='restart'`` is an
    explicit comparator that reinitializes position at every window boundary.
    """
    def __init__(self, observation, grid, *, lam=.2, memory="persistent", tail_budget=1e-13):
        features = np.array(observation.features, dtype=np.float64, copy=True)
        if features.ndim != 3 or min(features.shape) < 1 or not np.isfinite(features).all():
            raise ValueError("finite N x K x d features required")
        n, steps, dim = features.shape
        if n > 4096 or steps > 256 or dim > 64:
            raise ValueError("observation exceeds implementation shape budget")
        symbols = np.array(observation.symbols, dtype=np.float64, copy=True)
        labels = np.array(observation.labels, dtype=np.float64, copy=True)
        if (symbols.shape != (n, steps+1) or labels.shape != (n,)
                or not np.isin(symbols, [-1., 1.]).all()
                or not np.isin(labels, [-1., 1.]).all()):
            raise ValueError("binary initial/candidate symbols and endpoint labels required")
        durations = np.array(np.broadcast_to(np.asarray(observation.durations, dtype=np.float64), (n, steps)), copy=True)
        if not np.isfinite(durations).all() or np.any(durations <= 0):
            raise ValueError("positive finite window durations required")
        if not math.isfinite(lam) or lam <= 0 or memory not in ("persistent", "restart"):
            raise ValueError("positive ridge and explicit membrane memory mode required")
        if not math.isfinite(tail_budget) or not 1e-15 <= tail_budget <= 1e-8:
            raise ValueError("tail budget outside declared range")
        self.X, self.durations, self.symbols, self.labels = features, durations, symbols, labels
        self.grid, self.lam, self.memory = grid, float(lam), memory
        self.n, self.steps, self.dim = n, steps, dim
        self.match = (symbols == labels[:, None]).astype(np.int64)
        with np.errstate(over="ignore", invalid="ignore"):
            raw_counts = np.ceil(grid.uniform_rate*durations.max(axis=0)/16)
        if not np.isfinite(raw_counts).all() or np.any(raw_counts < 1) or raw_counts.sum() > 4096:
            raise ValueError("uniformization split budget exceeded")
        counts = raw_counts.astype(np.int64)
        self.plans = []
        self.tail_bound = np.zeros(n)
        tolerance = tail_budget/int(counts.sum())
        for j, chunks in enumerate(counts):
            z = grid.uniform_rate*durations[:, j]/chunks
            terms = int(math.ceil(float(z.max())))
            while gammainc(terms+1, float(z.max())) > tolerance:
                terms += 1
                if terms > 128:
                    raise ArithmeticError("Poisson series budget exceeded")
            weights = np.empty((n, terms+1))
            weights[:, 0] = np.exp(-z)
            for k in range(1, terms+1):
                weights[:, k] = weights[:, k-1]*z/k
            tail = gammainc(terms+1, z)
            self.tail_bound += chunks*tail
            weights.setflags(write=False)
            self.plans.append((int(chunks), weights))
        for value in (self.X, self.durations, self.symbols, self.labels, self.match, self.tail_bound):
            value.setflags(write=False)

    def _operator(self, value, up, down, mark, diagonal):
        full = (self.n,)+(1,)*(value.ndim-1)
        edge = (self.n,)+(1,)*(value.ndim-2)
        reset = (self.n,)+(1,)*(value.ndim-3)
        out = value*diagonal.reshape(full)
        out[:, :, 1:, ...] += value[:, :, :-1, ...]*up.reshape(full)
        out[:, :, :-1, ...] += value[:, :, 1:, ...]*down.reshape(full)
        out[:, :, -1, ...] += value[:, :, -1, ...]*up.reshape(edge)
        crossing = value[:, :, 0, ...].sum(axis=1)*down.reshape(reset)
        out[np.arange(self.n), mark, self.grid.reset_index, ...] += crossing
        return out

    def state(self, weights, *, gradient=False):
        w = np.asarray(weights, dtype=np.float64)
        if w.shape != (self.dim,) or not np.isfinite(w).all():
            raise ValueError("finite drift weights required")
        with np.errstate(over="ignore", invalid="ignore"):
            drift = self.X @ w
        self.grid.rates(drift)
        value = np.zeros((self.n, 2, self.grid.cells))
        value[np.arange(self.n), self.match[:, 0], self.grid.reset_index] = 1
        tangent = np.zeros(value.shape+(self.dim,)) if gradient else None
        rate = self.grid.uniform_rate
        for j, (chunks, poisson) in enumerate(self.plans):
            if self.memory == "restart" and j:
                mass = value.sum(axis=2)
                value.fill(0)
                value[:, :, self.grid.reset_index] = mass
                if gradient:
                    mass_tangent = tangent.sum(axis=2)
                    tangent.fill(0)
                    tangent[:, :, self.grid.reset_index, :] = mass_tangent
            up, down, dup, ddown = (r/rate for r in self.grid.rates(drift[:, j]))
            diagonal = 1-up-down
            if np.any(diagonal < 0):
                raise ArithmeticError("uniformization rate does not dominate exit rates")
            mark = self.match[:, j+1]
            for _ in range(chunks):
                power = value
                value = poisson[:, 0, None, None]*power
                if gradient:
                    d_power = tangent
                    tangent = poisson[:, 0, None, None, None]*d_power
                for k in range(1, poisson.shape[1]):
                    if gradient:
                        local = self._operator(power, dup, ddown, mark, -dup-ddown)
                        d_power = (self._operator(d_power, up, down, mark, diagonal)
                                   + local[:, :, :, None]*self.X[:, j, None, None, :])
                    power = self._operator(power, up, down, mark, diagonal)
                    value += poisson[:, k, None, None]*power
                    if gradient:
                        tangent += poisson[:, k, None, None, None]*d_power
        mass_error = np.abs(value.sum(axis=(1, 2))-1)
        if (not np.isfinite(value).all() or np.any(value < 0)
                or np.any(mass_error > self.tail_bound+2e-11)):
            raise ArithmeticError("transition probability invariant failed")
        if gradient and not np.isfinite(tangent).all():
            raise ArithmeticError("state sensitivity is non-finite")
        return value, tangent, mass_error

    def objective_gradient(self, weights):
        value, tangent, mass_error = self.state(weights, gradient=True)
        evidence = value[:, 1, :].sum(axis=1)
        if np.any(evidence < 1e-180):
            raise ArithmeticError("endpoint evidence outside numerical contract")
        with np.errstate(over="ignore", invalid="ignore"):
            gradient = -(tangent[:, 1, :, :].sum(axis=1)/evidence[:, None]).sum(axis=0)+self.lam*np.asarray(weights)
            loss = -np.log(evidence).sum()+.5*self.lam*np.dot(weights, weights)
        if not math.isfinite(loss) or not np.isfinite(gradient).all():
            raise ArithmeticError("objective or gradient is non-finite")
        return float(loss), gradient

    def evidence(self, weights):
        value, _, _ = self.state(weights)
        return value[:, 1, :].sum(axis=1)

    def objective(self, weights):
        evidence = self.evidence(weights)
        if np.any(evidence < 1e-180):
            raise ArithmeticError("endpoint evidence outside numerical contract")
        with np.errstate(over="ignore", invalid="ignore"):
            loss = -np.log(evidence).sum()+.5*self.lam*np.dot(weights, weights)
        if not math.isfinite(loss):
            raise ArithmeticError("objective is non-finite")
        return float(loss)
