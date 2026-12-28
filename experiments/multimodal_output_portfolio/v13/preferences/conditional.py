"""Conditional NDU with a nonnegative likelihood ratio. Binary64 reference."""

from typing import NamedTuple
import numpy as np


class Outcome(NamedTuple):
    value: np.ndarray       # utility
    weight: np.ndarray      # derivative w.r.t. child utilities
    threshold: np.ndarray   # c in r=(1+gamma*(c-v))_+
    dual: np.ndarray        # independent dual evaluation


def conditional(v, p, gamma):
    """Broadcast over leading axes. Final axis of v and p indexes physical outcomes."""
    v, p = np.asarray(v, float), np.asarray(p, float)
    if min(v.ndim,p.ndim) == 0 or v.shape[-1] != p.shape[-1] or not v.shape[-1]:
        raise ValueError("missing or unequal support")
    g = np.asarray(gamma, float)
    shape = np.broadcast_shapes(v.shape[:-1], p.shape[:-1], g.shape)
    v, p = (np.broadcast_to(z,shape+(v.shape[-1],)) for z in (v,p))
    g = np.broadcast_to(g,shape)[...,None]
    if (not np.isfinite(v).all()
            or not np.isfinite(p).all() or np.any(p < 0)
            or np.any(abs(p.sum(-1) - 1) > 1e-12)
            or not np.isfinite(g).all() or np.any(g < 0)):
        raise ValueError("invalid utilities, law or risk coefficient")
    p = p / p.sum(-1, keepdims=True)
    # Recenter. For positive gamma the Lagrange multiplier c solves
    # sum_i p_i [1 + gamma * (c-v_i)]_+ = 1. For gamma=0 use c=E v.
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        base = np.where(p > 0, v, np.inf).min(-1, keepdims=True)
        x = v - base
        order = np.argsort(np.where(p > 0, x, np.inf), axis=-1)
        s = np.take_along_axis(x, order, axis=-1)
        law = np.take_along_axis(p, order, axis=-1)
        mass = law.cumsum(-1)
        running = (law*s).cumsum(-1)
        # The last active rank has 1 + gamma * sum_{i<=j} p_i(v_i-v_j) > 0.
        active = (law > 0) & (1 + g * (running - mass*s) > 0)
        j = active.sum(-1, keepdims=True)-1
        pick = lambda y: np.take_along_axis(y, j, axis=-1)
        # Calculate the missing mass by summing excluded probabilities directly.
        # This avoids catastrophic cancellation as gamma approaches zero.
        excluded = np.where(active, 0, law).sum(-1, keepdims=True)
        safe = np.where(g > 0, g, 1)
        c = (pick(running) + excluded/safe) / pick(mass)
        dr = np.maximum(-1., g*(c-x))
        q = p*(1+dr)
        value = base + (q*x + .5*p*dr**2/safe).sum(-1, keepdims=True)
        dual = np.where(g > 0, base+c-(p*(dr/safe)*(1+.5*dr)).sum(-1, keepdims=True), base+c)
        if (np.any(abs(q.sum(-1) - 1) > 1.e-10)
                or np.any(abs(value - dual) > 1.e-10*(1+abs(value)))):
            raise ArithmeticError("unstable likelihood or duality residual")
    return Outcome(value[..., 0], q, (base+c)[..., 0], dual[..., 0])


def moment_check(v, p, gamma, dt=1.):
    """One finite law, one-hot contrasts. Return moments, reconstruction and NDU residuals."""
    v, p = np.asarray(v, float), np.asarray(p, float)
    if (v.ndim != 1 or v.shape != p.shape or not 2 <= v.size <= 33 or np.any(p <= 0)
            or not np.isfinite(dt) or not .001 <= dt <= 3600):
        raise ValueError("expected 2..33 positive supported outcomes and valid step in seconds")
    result = conditional(v, p, gamma)
    p = p/p.sum()
    m = np.eye(v.size)[:, :-1]
    m -= p @ m
    cov = m.T @ (p[:, None]*m)
    eig = np.linalg.eigvalsh(cov)
    if eig[0] < 1.e-9 or eig[-1]/eig[0] > 1.e6:
        raise ValueError("driver below profile floor or ill-conditioned")
    b = (p*(v-p@v)) @ m
    z = np.linalg.solve(cov,b)
    risk = conditional(m @ z, p, gamma)
    driver = risk.value / dt
    return dict(cov=cov, z=z, b=b, f=driver, min_eigen=eig[0], condition=eig[-1]/eig[0],
                moment_error=max(abs(z @ cov-b)), reconstruction=max(abs(v-p@v-m@z)),
                backward_error=abs(result.value - p@v - dt*driver))


def derivatives(v, p, gamma):
    """dT/dv, dT/dp on the probability tangent space, dT/dgamma for gamma>0."""
    if np.any(np.asarray(gamma) <= 0):
        raise ValueError("positive risk required for two-sided derivative")
    res = conditional(v, p, gamma)
    g = np.asarray(gamma, float)[..., None]
    delta = np.maximum(-1/g, res.threshold[..., None] - np.asarray(v))
    return res.weight, -delta*(1+.5*g*delta), -.5*(p*delta**2).sum(-1)
