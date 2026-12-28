"""Finite Poisson action for a state, its cumulative rewards, and one JVP.

This is an isolated research kernel. It does not modify the HCSN implementation.
The plan is frozen before differentiation: rate, duration, order, and substeps
are constants. No automatic differentiation or finite differences are used.
The returned bounds concern exact arithmetic truncation. Their floating-point
evaluation and the action's floating-point rounding are NOT included in those
bounds. See THEORY.zh-CN.md for the statement, proof, and source provenance.
"""

from dataclasses import asdict, dataclass
import math
from typing import Any

import numpy as np


@dataclass(frozen=True)
class FrozenPlan:
    rate: float
    duration: float
    order: int
    substeps: int = 1

    def __post_init__(self) -> None:
        if not math.isfinite(self.rate) or self.rate <= 0:
            raise ValueError("rate must be finite and strictly positive")
        if not math.isfinite(self.duration) or self.duration < 0:
            raise ValueError("duration must be finite and nonnegative")
        if type(self.order) is not int or self.order < 0:
            raise ValueError("order must be a nonnegative integer")
        if type(self.substeps) is not int or self.substeps < 1:
            raise ValueError("substeps must be a positive integer")
        if self.rate * self.duration / self.substeps > 32:
            raise ValueError("Poisson mean per substep exceeds 32; freeze more substeps")


def _finite_array(value: Any, name: str) -> np.ndarray:
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must contain only finite values")
    return result


def poisson_tail_upper(mean: float, first: int) -> float:
    """Chernoff upper bound on P(Poisson(mean) >= first).

    Evaluated in binary64; it is not an outward-rounded interval routine.
    The exact formula is an upper bound; using 1 below the mean is deliberate.
    """
    if not math.isfinite(mean) or mean < 0 or type(first) is not int:
        raise ValueError("invalid Poisson tail arguments")
    if first <= 0:
        return 1.0
    if mean == 0:
        return 0.0
    if first <= mean:
        return 1.0
    log_bound = -mean + first * (1.0 + math.log(mean / first))
    return min(1.0, math.exp(log_bound))


def _row_norm(matrix: np.ndarray) -> float:
    return float(np.max(np.sum(np.abs(matrix), axis=1)))


def _vector_norm(vector: np.ndarray) -> float:
    return float(np.sum(np.abs(vector)))


def _local_bounds(
    plan: FrozenPlan,
    transition_norm: float,
    direction_norm: float,
    reward_norm: float,
    reward_direction_norm: float,
) -> dict[str, float]:
    h = plan.duration / plan.substeps
    z = plan.rate * h
    c = max(1.0, transition_norm)
    tilted_mean = c * z
    growth = math.exp((c - 1.0) * z)
    tail_next = poisson_tail_upper(tilted_mean, plan.order + 1)
    tail_now = poisson_tail_upper(tilted_mean, plan.order)
    tail_prev = poisson_tail_upper(tilted_mean, plan.order - 1)
    return {
        "growth": growth,
        "state": growth * tail_next,
        "state_direction": growth * h * direction_norm * tail_now,
        "reward": growth * h * reward_norm * tail_now,
        "reward_direction": growth
        * (h * reward_direction_norm * tail_now
           + 0.5 * h * h * direction_norm * reward_norm * tail_prev),
        "tilted_poisson_mean": tilted_mean,
        "tail_order_plus_one_upper": tail_next,
        "tail_order_upper": tail_now,
        "tail_order_minus_one_upper": tail_prev,
    }


def flow_reward_jvp(
    generator: Any,
    rewards: Any,
    initial: Any,
    generator_direction: Any,
    rewards_direction: Any,
    initial_direction: Any,
    plan: FrozenPlan,
    preserve_accumulated_rewards: bool = False,
) -> dict[str, Any]:
    """Return p exp(tQ), integral_0^t p exp(sQ) R ds, and their JVPs.

    Q and dQ are n-by-n; p and dp are length n. R and dR are n-by-s
    (or both length n for a single channel). A signed p is allowed, which
    covers the signed marks in the fixed HCSN capsule. General finite Q is
    accepted: c=max(1, ||I+Q/rate||_infinity) replaces the Markov c=1 bound.
    For a neuron generator, generator diagnostics must still be inspected.
    By default each substep applies the full truncated augmentation, matching
    the pinned HCSN action. True uses a different split variant that preserves
    previously accrued reward instead of multiplying it by retained mass.
    """
    q = _finite_array(generator, "generator")
    e = _finite_array(generator_direction, "generator_direction")
    r = _finite_array(rewards, "rewards")
    dr = _finite_array(rewards_direction, "rewards_direction")
    p = _finite_array(initial, "initial")
    dp = _finite_array(initial_direction, "initial_direction")
    if q.ndim != 2 or q.shape[0] != q.shape[1] or q.shape[0] < 1:
        raise ValueError("generator must be a nonempty square matrix")
    n = q.shape[0]
    if e.shape != q.shape or p.shape != (n,) or dp.shape != (n,):
        raise ValueError("generator direction and initial state shapes do not match")
    if r.ndim == 1:
        r = r[:, None]
    if dr.ndim == 1:
        dr = dr[:, None]
    if r.ndim != 2 or r.shape[0] != n or r.shape[1] < 1 or dr.shape != r.shape:
        raise ValueError("reward and reward direction shapes do not match")
    if not isinstance(plan, FrozenPlan):
        raise ValueError("a FrozenPlan is required")
    if type(preserve_accumulated_rewards) is not bool:
        raise ValueError("preserve_accumulated_rewards must be Boolean")

    state, tangent = p.copy(), dp.copy()
    accumulated = np.zeros(r.shape[1], dtype=np.float64)
    accumulated_tangent = np.zeros_like(accumulated)
    bound = dict(state_l1=0.0, state_direction_l1=0.0,
                 reward_linf=0.0, reward_direction_linf=0.0)
    transition = np.eye(n) + q / plan.rate
    dtransition = e / plan.rate
    c = max(1.0, _row_norm(transition))
    enorm, rnorm, drnorm = _row_norm(e), float(np.max(np.abs(r))), float(np.max(np.abs(dr)))
    offdiag = q.copy()
    np.fill_diagonal(offdiag, 0.0)
    diagnostics = {
        "transition_row_norm": _row_norm(transition),
        "power_norm_bound": c,
        "smallest_offdiagonal": float(np.min(offdiag)),
        "largest_generator_row_sum": float(np.max(np.sum(q, axis=1))),
        "largest_exit_rate": float(np.max(-np.diag(q))),
        "roundoff_included_in_bounds": False,
        "bound_evaluation": "binary64 evaluation of exact-arithmetic expressions",
        "no_tail_renormalization": True,
        "accumulation_mode": "preserve" if preserve_accumulated_rewards else "raw_augmented",
    }
    if plan.duration == 0:
        return dict(state=state, state_direction=tangent, reward=accumulated,
                    reward_direction=accumulated_tangent, bounds=bound,
                    diagnostics=diagnostics, plan=asdict(plan), retained_mass_per_step=1.0)
    local = _local_bounds(plan, c, enorm, rnorm, drnorm)
    h = plan.duration / plan.substeps
    z = plan.rate * h
    weights = [math.exp(-z)]
    for k in range(1, plan.order + 1):
        weights.append(weights[-1] * z / k)
    retained_mass = math.fsum(weights)
    lost_mass_bound = poisson_tail_upper(z, plan.order + 1)

    for _ in range(plan.substeps):
        # These are bounds for propagation of exact truncation defects. All
        # right-hand sides use the pre-step state and error quantities.
        pn, vn = _vector_norm(state), _vector_norm(tangent)
        ep, ev = bound["state_l1"], bound["state_direction_l1"]
        ec, ew = bound["reward_linf"], bound["reward_direction_linf"]
        a = local["growth"]
        old_reward_defect = 0.0 if preserve_accumulated_rewards else lost_mass_bound * float(np.max(np.abs(accumulated)))
        old_tangent_defect = 0.0 if preserve_accumulated_rewards else lost_mass_bound * float(np.max(np.abs(accumulated_tangent)))
        bound = {
            "state_l1": a * ep + pn * local["state"],
            "state_direction_l1": a * ev + vn * local["state"]
                + a * h * enorm * ep + pn * local["state_direction"],
            "reward_linf": ec + old_reward_defect + a * h * rnorm * ep + pn * local["reward"],
            "reward_direction_linf": ew + old_tangent_defect + a * h * rnorm * ev
                + vn * local["reward"]
                + a * (h * drnorm + 0.5 * h * h * enorm * rnorm) * ep
                + pn * local["reward_direction"],
        }
        u, du = state.copy(), tangent.copy()
        b = np.zeros_like(accumulated)
        db = np.zeros_like(accumulated_tangent)
        out, dout = weights[0] * u, weights[0] * du
        inc, dinc = np.zeros_like(b), np.zeros_like(db)
        for k in range(1, plan.order + 1):
            # Reward update uses u_{k-1}; matrix action update then gives u_k.
            b = b + (u @ r) / plan.rate
            db = db + (du @ r + u @ dr) / plan.rate
            du_next = du @ transition + u @ dtransition
            u = u @ transition
            du = du_next
            out += weights[k] * u
            dout += weights[k] * du
            inc += weights[k] * b
            dinc += weights[k] * db
        state, tangent = out, dout
        if not preserve_accumulated_rewards:
            accumulated *= retained_mass
            accumulated_tangent *= retained_mass
        accumulated += inc
        accumulated_tangent += dinc
    if not all(np.isfinite(x).all() for x in
               (state, tangent, accumulated, accumulated_tangent)):
        raise FloatingPointError("nonfinite action result")
    diagnostics["local_bounds"] = local
    return dict(state=state, state_direction=tangent, reward=accumulated,
                reward_direction=accumulated_tangent, bounds=bound,
                diagnostics=diagnostics, plan=asdict(plan),
                retained_mass_per_step=retained_mass)

