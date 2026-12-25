"""Batched full-law HCSN with a differentiable, fixed hard-delay recurrence.

The forward discretization is inherited from PR 8033. This module adds learned
input/recurrent/readout weights and a task loss; it does not change the PDE.
"""
import importlib.util
from pathlib import Path

import numpy as np


SOURCE = (Path(__file__).resolve().parents[2] /
          "hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py")
spec = importlib.util.spec_from_file_location("frozen_dynamic", SOURCE)
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
DT, DELAY, CELLS, INPUTS = .025, 2, 8, 5


def solve(up, down, rhs, transpose=False):
    """Thomas solve of Id-dt*Q.T; transpose uses the same physical rates."""
    diagonal = 1 + DT * (up + down)
    lower = -DT * (down[..., 1:] if transpose else up[..., :-1])
    upper = -DT * (up[..., :-1] if transpose else down[..., 1:])
    diagonal, value = diagonal.copy(), rhs.copy()
    for k in range(1, rhs.shape[-1]):
        factor = lower[..., k-1] / diagonal[..., k-1]
        diagonal[..., k] -= factor * upper[..., k-1]
        value[..., k] -= factor * value[..., k-1]
    value[..., -1] /= diagonal[..., -1]
    for k in range(rhs.shape[-1]-2, -1, -1):
        value[..., k] = (value[..., k] - upper[..., k]*value[..., k+1]) / diagonal[..., k]
    return value


def killed(state, up, down):
    result = -(up+down)*state
    result[..., :-1] += down[..., 1:]*state[..., 1:]
    result[..., 1:] += up[..., :-1]*state[..., :-1]
    return result


def initialize(seed):
    rng = np.random.default_rng(seed)
    return {"input": rng.normal(0, 4, (CELLS, INPUTS)),
            "bias": np.linspace(-18, 18, CELLS),
            "recurrent": rng.normal(0, .3, (CELLS, 3*CELLS)),
            "readout": rng.normal(0, .1, 3*CELLS), "offset": np.zeros(1)}


class Network:
    def __init__(self, arm, grid=26):
        self.arm = arm
        self.geo = reference.geometry(grid)
        if arm == "generic_force":
            self.geo["force"] = self.geo["x"].copy()
        if arm in ("generic_rewards", "generic_force"):
            z = self.geo["x"] / reference.TOP
            self.geo["reward"] = np.column_stack([z, z*z])
        # Fixed, declared units. No labels or held-out rows set these scales.
        self.scale = np.array([10., 3., 2.])
        self.features = np.zeros((grid+DELAY, 3))
        self.features[:grid, 1:] = self.geo["reward"]
        self.features[grid:, 0] = 1.
        self.features *= self.scale
        self.features -= np.array([.2, .6, .5])
        self.state_size = grid+DELAY
        if arm == "tanh_state_matched":
            self.features[:] = 0
            for c, indices in enumerate(np.array_split(np.arange(self.state_size), 3)):
                self.features[indices, c] = 1/len(indices)
            self.alpha = 1-np.exp(-DT/np.geomspace(.05, 2, self.state_size))
            self.threshold = np.linspace(-1.5, 1.5, self.state_size)
            self.gain = np.where(np.arange(self.state_size) % 2, -1., 1.)

    def initial(self, batch):
        state = np.zeros((batch, CELLS, self.state_size))
        if self.arm != "tanh_state_matched":
            state[..., :self.state_size-DELAY] = self.geo["reset"]
        return state

    def rate(self, u):
        dx, diffusion = self.geo["dx"], reference.DIFFUSION
        pe = (reference.REFERENCE-diffusion/reference.TOP*u[..., None]-self.geo["force"])*dx/diffusion
        bp, dp = reference.bernoulli_with_derivative(pe)
        bm, dm = reference.bernoulli_with_derivative(-pe)
        scale = diffusion/dx**2
        up, down = scale*bm, scale*bp
        du, dd = scale*dm*dx/reference.TOP, -scale*dp*dx/reference.TOP
        up[..., -1], du[..., -1] = 0., 0.
        return up, down, du, dd

    def step(self, state, u):
        if self.arm == "tanh_state_matched":
            proposal = np.tanh(u[..., None]/10*self.gain+self.threshold+.5*state)
            return (1-self.alpha)*state+self.alpha*proposal, (proposal,)
        grid = self.state_size-DELAY
        p, age = state[..., :grid], state[..., grid:]
        up, down, du, dd = self.rate(u)
        v = solve(up, down, p)
        event = DT*down[..., 0]*v[..., 0]
        result = np.concatenate([v+self.geo["reset"]*age[..., 0, None],
                                 age[..., 1:], event[..., None]], axis=-1)
        return result, (v, up, down, du, dd)

    def reverse_step(self, state_bar, tape):
        if self.arm == "tanh_state_matched":
            derivative = self.alpha*(1-tape[0]**2)
            return state_bar*(1-self.alpha+.5*derivative), np.sum(state_bar*derivative*self.gain/10, axis=-1)
        grid = self.state_size-DELAY
        v, up, down, du, dd = tape
        pbar, agebar = state_bar[..., :grid], state_bar[..., grid:]
        vbar = pbar.copy()
        vbar[..., 0] += DT*down[..., 0]*agebar[..., -1]
        oldp = solve(up, down, vbar, transpose=True)
        oldage = np.concatenate([(pbar@self.geo["reset"])[..., None], agebar[..., :-1]], axis=-1)
        ubar = DT*(np.sum(oldp*killed(v, du, dd), axis=-1)
                  +agebar[..., -1]*dd[..., 0]*v[..., 0])
        return np.concatenate([oldp, oldage], axis=-1), ubar

    def forward(self, params, x, target=None, gradient=False):
        batch, steps = x.shape[:2]
        state, tape = self.initial(batch), []
        mass_error, minimum = 0., 0.
        for t in range(steps):
            y = (state@self.features).reshape(batch, -1)
            raw = x[:, t]@params["input"].T+params["bias"]+y@params["recurrent"].T
            u = 30*np.tanh(raw/30)
            state, step_tape = self.step(state, u)
            if gradient:
                tape.append((y, u, step_tape))
            if self.arm != "tanh_state_matched":
                mass_error = max(mass_error, float(np.max(abs(state.sum(-1)-1))))
                minimum = min(minimum, float(state.min()))
        final = (state@self.features).reshape(batch, -1)
        prediction = final@params["readout"]+params["offset"][0]
        result = {"prediction": prediction, "features": final,
                  "mass_error": mass_error, "minimum_state": minimum,
                  "final_state": state}
        if target is None:
            return result
        error = prediction-target
        result["loss"] = .5*float(error@error)/batch
        if not gradient:
            return result
        grad = {key: np.zeros_like(value) for key, value in params.items()}
        grad["readout"], grad["offset"][0] = final.T@error/batch, error.mean()
        output_bar = error[:, None]*params["readout"][None, :]/batch
        state_bar = output_bar.reshape(batch, CELLS, 3)@self.features.T
        for t in range(steps-1, -1, -1):
            y, u, step_tape = tape[t]
            state_bar, ubar = self.reverse_step(state_bar, step_tape)
            rawbar = ubar*(1-(u/30)**2)
            grad["input"] += rawbar.T@x[:, t]
            grad["bias"] += rawbar.sum(0)
            grad["recurrent"] += rawbar.T@y
            output_bar = rawbar@params["recurrent"]
            state_bar += output_bar.reshape(batch, CELLS, 3)@self.features.T
        result["gradient"] = grad
        return result

