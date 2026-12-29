"""Exact policy derivatives and a 20-coordinate non-enumerating dual gap."""
import math

import numpy as np

from ..finite_ndu_hcsn_bridge_20261229.finite_control import (
    Profile, admissible_law, logcosh, projection, risk_penalty, roots,
)


def support(gradient):
    """Linear support and one attaining point in the complete policy polytope."""
    gradient = np.asarray(gradient, dtype=float)
    if gradient.shape[-2:] != (5, 4) or not np.isfinite(gradient).all():
        raise ValueError("finite (...,5,4) policy gradient required")
    flat = gradient.reshape(-1, 5, 4); vertex = np.zeros_like(flat)
    late_max = np.maximum(0, flat[:, 1:].max(axis=2)); total = late_max.sum(axis=1)
    early_index = flat[:, 0].argmax(axis=1); early_max = flat[:, 0].max(axis=1)
    for n in range(len(flat)):
        if early_max[n] > total[n]:
            vertex[n, 0, early_index[n]] = 1
        else:
            for j in range(4):
                if late_max[n, j] > 0:
                    vertex[n, j+1, flat[n, j+1].argmax()] = 1
    return np.maximum(total, early_max).reshape(gradient.shape[:-2]), vertex.reshape(gradient.shape)


def feasible(q, tolerance=2e-13):
    q = np.asarray(q)
    return (np.isfinite(q).all() and q.shape[-2:] == (5, 4)
            and q.min() >= -tolerance
            and np.max(q[..., :1, :].sum(axis=-1)+q[..., 1:, :].sum(axis=-1)) <= 1+tolerance)


class PolicyBatch:
    """Batched contexts; all contexts share the same NDU driver coefficients."""

    def __init__(self, profiles):
        self.profiles = tuple(profiles); self.p = self.profiles[0]
        shared = lambda p: (p.dt, p.discount, p.utility_curvature, p.risk_weight, p.noise_profile)
        if any(shared(p) != shared(self.p) for p in self.profiles) or self.p.noise_profile != "complete":
            raise ValueError("shared complete-risk NDU driver required")
        laws = [admissible_law(p) for p in self.profiles]
        self.probability = np.array([law[0] for law in laws])
        self.xi = np.array([law[1]-law[0]@law[1] for law in laws])
        self.inverse_xi = np.array([projection(np.zeros(8), law[0], law[1])[4] for law in laws])
        self.margin = np.array([law[3] for law in laws])
        self.alpha = np.array([51*p.budget/160 for p in self.profiles])
        if np.max(self.alpha) >= math.log(2):
            raise ValueError("strict terminal-concavity gate failed")
        self.denominator = -np.expm1(-self.alpha)
        self.cost = np.array([p.service_cost*p.budget for p in self.profiles])

    def evaluate(self, q, tolerance=4e-14, check_feasible=True):
        q = np.asarray(q, dtype=float)
        if q.shape != (len(self.profiles), 5, 4) or not np.isfinite(q).all():
            raise ValueError("one finite (5,4) policy per context required")
        if check_feasible and not feasible(q):
            raise ValueError("policy violates carry budget")
        p, d = self.p, self.cost; early, late = q[:, 0], q[:, 1:]
        final = early[:, None, :]+late
        g0 = -np.expm1(-self.alpha[:, None]*early)/self.denominator[:, None]
        g1 = -np.expm1(-self.alpha[:, None, None]*final)/self.denominator[:, None, None]
        gp0 = self.alpha[:, None]*np.exp(-self.alpha[:, None]*early)/self.denominator[:, None]
        gp1 = self.alpha[:, None, None]*np.exp(-self.alpha[:, None, None]*final)/self.denominator[:, None, None]
        deadline = 2*g0-1-np.sum(g0*g0, axis=1)[:, None]
        terminal = -np.sum((g1-np.eye(4))**2, axis=2)
        late_rhs = terminal-d[:, None]*late.sum(axis=2)
        u1, _, _ = roots(late_rhs, 0, 0, p, tolerance)
        successors = np.concatenate((deadline, u1), axis=1)
        mean = np.sum(successors*self.probability, axis=1)
        z = np.einsum("ne,ne,nek->nk", successors, self.probability, self.inverse_xi)
        norm = np.linalg.norm(z, axis=1); early_cost = d*early.sum(axis=1)
        value, _, _ = roots(mean, -early_cost/p.dt, norm, p, tolerance)
        h0 = 1+p.dt*p.discount+p.dt*p.utility_curvature*np.tanh(value)
        h1 = 1+p.dt*p.discount+p.dt*p.utility_curvature*np.tanh(u1)
        fz = -p.risk_weight*z/np.hypot(1, norm)[:, None]
        w = self.probability*(1+p.dt*np.einsum("nk,nek->ne", fz, self.inverse_xi))/h0[:, None]
        a0 = 2*gp0[:, None, :]*(np.eye(4)-g0[:, None, :])
        a1 = 2*gp1*(np.eye(4)-g1)
        factor = w[:, 4:]/h1
        gx = (w[:, :4, None]*a0).sum(axis=1)+(factor[:, :, None]*a1).sum(axis=1)-d[:, None]/h0[:, None]
        gy = factor[:, :, None]*(a1-d[:, None, None])
        gradient = np.concatenate((gx[:, None, :], gy), axis=1)
        support_value, vertex = support(gradient)
        gap = support_value-np.sum(gradient*q, axis=(1, 2))
        h = lambda u: (1+p.dt*p.discount)*u+p.dt*p.utility_curvature*logcosh(u)
        r1 = np.max(abs(h(u1)-late_rhs), axis=1)
        r0 = abs(h(value)-mean+early_cost+p.dt*p.risk_weight*risk_penalty(norm))
        a = p.root_slope_lower; e1 = r1/a; e0 = r0/a+e1/a
        inverse_norm = np.linalg.norm(self.inverse_xi, axis=2)
        ez = e1*np.sum(self.probability[:, 4:]*inverse_norm[:, 4:], axis=1)
        dh0 = p.dt*p.utility_curvature*e0/a**2; dh1 = p.dt*p.utility_curvature*e1/a**2
        dw = self.probability*(p.dt*p.risk_weight*inverse_norm*ez[:, None]/a
                              +(1+p.dt*p.risk_weight*inverse_norm)*dh0[:, None])
        product_error = dw[:, 4:]/a+abs(w[:, 4:])*dh1[:, None]
        lg = self.alpha/self.denominator
        ex = 2*lg*(dw[:, :4].sum(axis=1)+product_error.sum(axis=1))+d*dh0
        ey = (2*lg+d)*product_error.max(axis=1)
        gradient_budget = np.maximum(ex, ey)
        return {"value": value, "gradient": gradient, "z": z, "late_value": u1,
                "gap": gap, "vertex": vertex, "root_residual": r0, "late_residual": r1,
                "root_value_budget": e0, "root_gradient_budget": gradient_budget,
                "observed_root_budgeted_gap": gap+8*gradient_budget,
                "numerical_scope": "exact-aggregation root contribution; observed F64, not interval certified"}


def symmetric_policy(uv):
    uv = np.asarray(uv, dtype=float); shape = uv.shape[:-1]
    if uv.shape[-1] != 2:
        raise ValueError("last dimension must contain (u,v)")
    q = np.zeros(shape+(5, 4)); q[..., 0, :] = uv[..., :1]
    q[..., 1:, :] = uv[..., 1, None, None]*np.eye(4)
    return q


def symmetric_gradient(gradient):
    return np.stack((gradient[..., 0, :].sum(axis=-1),
                     np.trace(gradient[..., 1:, :], axis1=-2, axis2=-1)), axis=-1)


def largest_remainder(shares, units):
    shares = np.asarray(shares, dtype=float)
    if (not np.isfinite(shares).all() or shares.min() < -2e-13
            or abs(shares.sum()-1) > 2e-12 or units < 0):
        raise ValueError("probability shares and nonnegative integer units required")
    scaled = np.maximum(shares, 0)*units; counts = np.floor(scaled).astype(int)
    left = int(units-counts.sum())
    if not 0 <= left <= len(shares):
        raise ArithmeticError("largest-remainder rounding failed")
    counts[np.argsort(-(scaled-counts), kind="stable")[:left]] += 1
    return counts


def quantize(q, units):
    q = np.asarray(q, dtype=float)
    if q.shape != (5, 4) or not feasible(q) or isinstance(units, bool) or not isinstance(units, int) or units < 1:
        raise ValueError("one feasible policy and positive integer units required")
    reserve = max(0.0, 1-q[0].sum())
    early = largest_remainder(np.append(q[0], reserve), units)[:4]
    remaining = units-int(early.sum()); late = np.zeros((4, 4), dtype=int)
    if remaining and reserve > 0:
        for j in range(4):
            shares = np.append(q[j+1], max(0.0, reserve-q[j+1].sum()))/reserve
            late[j] = largest_remainder(shares, remaining)[:4]
    result = np.vstack((early, late))/units
    if not feasible(result, tolerance=0):
        if np.max(early.sum()+late.sum(axis=1)) > units:
            raise AssertionError("integer carry violation")
    return result, early, early[None, :]+late
