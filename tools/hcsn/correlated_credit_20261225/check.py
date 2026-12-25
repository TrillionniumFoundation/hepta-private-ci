"""Independent identities and numerical checks for shared-pressure credit."""

import itertools
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr
from model import ROOT, SharedPressure, sample


def audit():
    checks = {}
    zeros = np.zeros((1, 2, 1))
    signs = np.array([[-1.0, 1.0, -1.0]])
    y = np.ones(1)
    arcsine = []
    for rho in [0.0, 0.25, 0.5, 0.75]:
        kappa = 0.25 * np.sqrt(rho / (1 - rho))
        exact = 0.25 - np.arcsin(rho) / (2 * np.pi)
        value = SharedPressure((zeros, signs, y), nodes=128).terms(
            np.zeros(1), kappa
        )["evidence"][0]
        arcsine.append({
            "rho": rho, "exact": float(exact), "quadrature": float(value),
            "independent_prediction": 0.25, "absolute_error": float(abs(value - exact)),
        })
    checks["two_event_arcsine"] = arcsine
    if max(r["absolute_error"] for r in arcsine) > 2e-11:
        raise AssertionError("correlated event identity")

    rng = np.random.default_rng(20261225)
    w = np.array([0.14, -0.18, 0.08])
    kappa = 0.27
    data = sample(rng, 9, 4, w, kappa)
    model = SharedPressure(data, nodes=20)
    terms = model.terms(w, kappa)
    X, d, y = data
    t = (X @ w)[:, None, :] + kappa * model.nodes[None, :, None]
    t /= model.tau
    p, q = ndtr(t), ndtr(-t)
    moment = model.tau * np.exp(-t * t / 2) / ROOT
    sums = np.zeros((len(X), len(model.nodes)))
    exposed = np.zeros_like(p)
    first = np.zeros_like(p)
    for bits in itertools.product([0, 1], repeat=4):
        bits = np.asarray(bits)
        last = int(np.max(np.arange(1, 5) * bits))
        matches = (d[:, last] == y)[:, None]
        factors = np.where(bits[None, None, :], p, q)
        mass = matches * factors.prod(axis=2)
        sums += mass
        exposed += mass[:, :, None] * (np.arange(1, 5) >= last)
        for j in range(4):
            other = np.delete(factors, j, axis=2).prod(axis=2)
            first[:, :, j] += (
                matches * (2 * bits[j] - 1) * moment[:, :, j] * other
            )
    evidence = sums @ model.weights
    e = np.sum(exposed * model.weights[None, :, None], axis=1) / evidence[:, None]
    b = np.sum(first * model.weights[None, :, None], axis=1) / evidence[:, None]
    bz = np.sum(
        first * (model.weights * model.nodes)[None, :, None], axis=1
    ) / evidence[:, None]
    checks["enumeration_max_error"] = {
        "evidence": float(np.max(abs(evidence - terms["evidence"]))),
        "suffix_exposure": float(np.max(abs(e - terms["e"]))),
        "latent_shift": float(np.max(abs(b - terms["b"]))),
        "pressure_shift": float(np.max(abs(bz - terms["bz"]))),
    }
    if max(checks["enumeration_max_error"].values()) > 2e-12:
        raise AssertionError("history enumeration")

    theta = np.r_[w, kappa]
    exact = model.objective_gradient(w, kappa, joint=True)[1]
    difference = np.empty_like(theta)
    for j in range(len(theta)):
        plus, minus = theta.copy(), theta.copy()
        plus[j] += 1e-5
        minus[j] -= 1e-5
        difference[j] = (
            model.objective_gradient(plus[:-1], plus[-1], joint=True)[0]
            - model.objective_gradient(minus[:-1], minus[-1], joint=True)[0]
        ) / 2e-5
    checks["gradient_max_error"] = float(np.max(abs(exact - difference)))
    if checks["gradient_max_error"] > 2e-7:
        raise AssertionError("joint gradient")

    independent = SharedPressure(data, nodes=1)
    many = SharedPressure(data, nodes=64)
    checks["independent_limit"] = float(np.max(abs(
        independent.terms(w, 0)["b"] - many.terms(w, 0)["b"]
    )))
    if checks["independent_limit"] > 2e-14:
        raise AssertionError("independent limit")

    trajectories = {}
    for mode, joint in [("full", False), ("suffix", False), ("suffix", True)]:
        guess, pressure = w * 0.5, kappa * 0.6
        values = [model.objective_gradient(guess, pressure, joint=joint)[0]]
        for _ in range(30):
            guess, pressure = model.em_step(guess, pressure, joint=joint, mode=mode)
            values.append(model.objective_gradient(guess, pressure, joint=joint)[0])
        increase = float(np.max(np.diff(values)))
        if increase > 2e-10:
            raise AssertionError("EM posterior objective increased")
        trajectories[mode + ("_joint" if joint else "_known")] = {
            "maximum_objective_increase": increase,
            "initial": values[0], "final": values[-1], "pressure": pressure,
        }
    checks["em_monotonicity"] = trajectories
    rejected = 0
    for bad in [np.nan, np.inf, -0.1]:
        try:
            model.terms(w, bad)
        except ValueError:
            rejected += 1
    if rejected != 3:
        raise AssertionError("invalid pressure accepted")
    checks["invalid_pressure_rejected"] = rejected
    return checks


if __name__ == "__main__":
    result = audit()
    Path("checks.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
