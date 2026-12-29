"""Two-date finite-budget control with a concave non-entropic NDU driver."""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Profile:
    units: int = 12
    budget: float = 1.0
    deadline_probability: float = 0.35
    dt: float = 0.5
    discount: float = 0.4
    utility_curvature: float = 0.15
    risk_weight: float = 0.3
    service_cost: float = 0.15
    noise_profile: str = "complete"

    def __post_init__(self):
        if isinstance(self.units, bool) or not isinstance(self.units, int) or not 1 <= self.units <= 32:
            raise ValueError("integer budget units in [1,32] required")
        values = (self.budget, self.deadline_probability, self.dt, self.discount,
                  self.utility_curvature, self.risk_weight, self.service_cost)
        if any(isinstance(v, bool) or not math.isfinite(v) for v in values):
            raise ValueError("finite numeric profile required")
        if not 0.25 <= self.budget <= 2 or not 1e-6 <= self.dt <= 2:
            raise ValueError("budget/duration outside the declared finite profile")
        if not 0 < self.deadline_probability < 1 or not 0 <= self.service_cost <= 1:
            raise ValueError("interior deadline probability and cost in [0,1] required")
        if not self.discount > self.utility_curvature >= 0 or self.risk_weight < 0:
            raise ValueError("require discount > curvature >= 0 and risk weight >= 0")
        if self.noise_profile not in ("complete", "deadline"):
            raise ValueError("noise profile must be complete or deadline")

    @property
    def root_slope_lower(self):
        return 1+self.dt*(self.discount-self.utility_curvature)

    @property
    def unit_cost(self):
        return self.service_cost*self.budget/self.units


def logcosh(u):
    return np.logaddexp(u, -u)-math.log(2)


def risk_penalty(z_norm):
    z_norm = np.asarray(z_norm)
    return z_norm*(z_norm/(np.hypot(1, z_norm)+1))


def roots(mean, reward, z_norm, p, tolerance=4e-14):
    """Solve A*u+dt*curvature*logcosh(u)=v without an analytic U oracle."""
    v = np.asarray(mean)+p.dt*(np.asarray(reward)-p.risk_weight*risk_penalty(z_norm))
    a, b = 1+p.dt*p.discount, p.dt*p.utility_curvature
    low = np.where(v >= 0, v/(a+b), v/(a-b)); high = v/a; u = high.copy()
    for iteration in range(65):
        residual = a*u+b*logcosh(u)-v
        active = abs(residual) > tolerance*(1+abs(u))
        if not np.isfinite(u).all() or not np.isfinite(residual).all():
            raise ArithmeticError("nonfinite implicit root")
        if not active.any():
            return u, float(abs(residual).max()), iteration
        if iteration == 64:
            raise ArithmeticError("root residual tolerance not reached")
        low, high = np.where(residual < 0, u, low), np.where(residual > 0, u, high)
        proposal = u-residual/(a+b*np.tanh(u))
        inside = (proposal > low) & (proposal < high) & np.isfinite(proposal)
        u = np.where(active, np.where(inside, proposal, low+(high-low)/2), u)
    raise AssertionError("unreachable")


def event_law(p):
    """Eight (deadline,target) outcomes and their complete or ablated basis."""
    d = p.deadline_probability
    probability = np.repeat([d/4, (1-d)/4], 4)
    b = np.repeat([math.sqrt((1-d)/d), -math.sqrt(d/(1-d))], 4)
    chi = np.tile([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], (2, 1))
    xi = math.sqrt(p.dt)*np.column_stack((b, chi, b[:, None]*chi))
    if p.noise_profile == "deadline":
        xi = xi[:, :1]
    return probability, xi


def projection(successors, probability, xi):
    """Use actual covariance, including for non-orthonormal innovation bases."""
    xi = xi-probability@xi
    covariance = (xi.T*probability)@xi
    spectrum = np.linalg.eigvalsh(covariance)
    if (not np.isfinite(covariance).all()
            or spectrum.min() <= 64*np.finfo(float).eps*max(1.0, spectrum.max())):
        raise ValueError("innovation covariance must be positive definite")
    inverse_xi = np.linalg.solve(covariance, xi.T).T
    mean = successors@probability
    z = successors@(probability[:, None]*inverse_xi)
    remainder = successors-mean[..., None]-z@xi.T
    return mean, z, remainder, covariance, inverse_xi


def admissible_law(p):
    probability, xi = event_law(p)
    _, _, _, covariance, inverse_xi = projection(np.zeros(8), probability, xi)
    margin = 1-p.dt*p.risk_weight*np.linalg.norm(inverse_xi, axis=1).max()
    if margin <= 64*np.finfo(float).eps:
        raise ValueError("finite-event monotonicity gate failed")
    return probability, xi, covariance, float(margin)


def simplex_states(units):
    states = [(a, b, c, d) for a in range(units+1) for b in range(units-a+1)
              for c in range(units-a-b+1) for d in range(units-a-b-c+1)]
    states.sort(key=lambda x: (sum(x), x))
    return np.asarray(states, dtype=np.int16)


def analytic_output_table(p):
    """Pinned HCSN closed-form reference, not a U/Z oracle."""
    alpha = 51*p.budget/160
    return -np.expm1(-alpha*np.arange(p.units+1)/p.units)/(-np.expm1(-alpha))


def terminal_values(states, table):
    output = table[states]
    return 2*output-1-np.sum(output*output, axis=1)[:, None]


def solve(p, output_table=None):
    """Optimize all integer early/late allocations; no imposed symmetry."""
    probability, xi, covariance, margin = admissible_law(p)
    states = simplex_states(p.units); totals = states.sum(axis=1)
    table = analytic_output_table(p) if output_table is None else np.asarray(output_table, dtype=float)
    if table.shape != (p.units+1,) or not np.isfinite(table).all():
        raise ValueError("one finite HCSN output per integer count required")
    terminal = terminal_values(states, table); best = terminal-p.unit_cost*totals[:, None]
    final_choice = np.broadcast_to(np.arange(len(states))[:, None], best.shape).copy()
    index = {tuple(k): i for i, k in enumerate(states)}; edges = 0
    # This graph enumerates a single late allocation; it adds no BSDE time steps.
    for i in range(len(states)-1, -1, -1):
        if totals[i] == p.units:
            continue
        for coordinate in range(4):
            child = states[i].copy(); child[coordinate] += 1; j = index[tuple(child)]
            improve = best[j] > best[i]
            best[i] = np.where(improve, best[j], best[i])
            final_choice[i] = np.where(improve, final_choice[j], final_choice[i])
            edges += 1
    # Independent deterministic profile: next value is known, innovation absent, Z=0.
    late, late_residual, late_iterations = roots(best+p.unit_cost*totals[:, None], 0.0, 0.0, p)
    successors = np.concatenate((terminal, late), axis=1)
    mean, z, remainder, _, _ = projection(successors, probability, xi)
    candidates, root_residual, root_iterations = roots(mean, -p.unit_cost*totals/p.dt, np.linalg.norm(z, axis=1), p)
    selected = int(np.argmax(candidates)); final = states[final_choice[selected]]
    if (final < states[selected]).any() or (final.sum(axis=1) > p.units).any():
        raise AssertionError("computed policy exceeded its carry budget")
    error_budget = root_residual/p.root_slope_lower+late_residual/(p.root_slope_lower**2)
    return {
        "states": states, "output_table": table, "terminal_values": terminal,
        "late_values": late, "late_final_indices": final_choice, "root_values": candidates,
        "root_z": z, "selected": selected, "value": float(candidates[selected]),
        "early_counts": states[selected], "late_final_counts": final,
        "root_remainder": remainder, "event_probability": probability, "event_xi": xi,
        "diagnostics": {"states": len(states), "late_edges": edges, "noise_dimension": xi.shape[1],
            "covariance_minus_dt_identity": float(abs(covariance-p.dt*np.eye(xi.shape[1])).max()),
            "root_slope_lower": p.root_slope_lower, "monotonicity_factor_margin": margin,
            "root_residual": root_residual, "late_residual": late_residual,
            "root_iterations": root_iterations, "late_iterations": late_iterations,
            "root_control_gap": float(candidates.max()-candidates[selected]),
            "max_orthogonal_remainder_variance": float(((remainder*remainder)@probability).max()),
            "max_remainder_mean": float(abs(remainder@probability).max()),
            "max_remainder_noise_covariance": float(abs(remainder@(probability[:, None]*xi)).max()),
            "root_error_budget_exact_aggregation": error_budget,
            "policy_gap_budget_exact_aggregation": 2*error_budget},
    }


def best_blind(p, solved):
    """Exact no-target-feedback baseline in the same evaluation filtration."""
    if p.units > 12:
        raise ValueError("blind pair enumeration profile is limited to K<=12")
    states, terminal = solved["states"], solved["terminal_values"]
    totals = states.sum(axis=1); best_value = -math.inf; best_pair = None; pairs = 0
    probability, xi = event_law(p)
    for i, k in enumerate(states):
        allowed = np.flatnonzero((states >= k).all(axis=1)); pairs += len(allowed)
        late, _, _ = roots(terminal[allowed], -p.unit_cost*(totals[allowed]-totals[i])[:, None]/p.dt, 0.0, p)
        successors = np.concatenate((np.broadcast_to(terminal[i], late.shape), late), axis=1)
        mean, z, _, _, _ = projection(successors, probability, xi)
        values, _, _ = roots(mean, -p.unit_cost*totals[i]/p.dt, np.linalg.norm(z, axis=1), p)
        j = int(np.argmax(values))
        if values[j] > best_value:
            best_value, best_pair = float(values[j]), (i, int(allowed[j]))
    return {"value": best_value, "early_counts": states[best_pair[0]].tolist(),
            "final_counts": states[best_pair[1]].tolist(), "enumerated_pairs": pairs}


def evaluate_policy(p, early, final, output_table=None):
    """Evaluate a declared feedback policy without the budget dynamic program."""
    early, final = np.asarray(early), np.asarray(final)
    if (early.shape != (4,) or final.shape != (4, 4)
            or early.dtype.kind not in "iu" or final.dtype.kind not in "iu"
            or (early < 0).any() or (final < early).any()
            or early.sum() > p.units or (final.sum(axis=1) > p.units).any()):
        raise ValueError("integer early/final policy violates the carry budget")
    probability, xi, _, _ = admissible_law(p)
    table = analytic_output_table(p) if output_table is None else np.asarray(output_table, dtype=float)
    if table.shape != (p.units+1,) or not np.isfinite(table).all():
        raise ValueError("finite output table required")
    early_output, final_output = table[early], table[final]
    deadline = 2*early_output-1-np.sum(early_output*early_output)
    terminal = -np.sum((final_output-np.eye(4))**2, axis=1)
    late, late_residual, _ = roots(terminal, -p.unit_cost*(final.sum(axis=1)-early.sum())/p.dt, 0.0, p)
    mean, z, remainder, _, _ = projection(np.concatenate((deadline, late)), probability, xi)
    value, root_residual, _ = roots(mean, -p.unit_cost*early.sum()/p.dt, np.linalg.norm(z), p)
    return {"value": float(value), "z": z, "remainder": remainder,
            "root_residual": root_residual, "late_residual": late_residual}
