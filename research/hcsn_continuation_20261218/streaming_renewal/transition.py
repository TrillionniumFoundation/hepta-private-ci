"""Causal chunk execution, preserving the pinned aggregate finite-grid map."""

import math
from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr

from .state import StreamModel, StreamState, make_state
from moving_boundary import hit_and_survival, killed_kernel
from renewal_transport import affine_hit_density


@dataclass(frozen=True)
class ChunkTape:
    model: StreamModel
    initial: StreamState
    final: StreamState
    boundary: np.ndarray
    density: np.ndarray
    intensity: np.ndarray


@dataclass(frozen=True)
class ChunkResult:
    state: StreamState
    intensity: np.ndarray
    tape: object
    diagnostics: dict


def advance(model, state, next_boundary, record=False):
    """Consume new knot heights without supplying the seam knot twice.

    Physical parameters are bound to the state. The initial atom is injected
    only at global step zero. Recording retains this chunk's density history
    for a state-complete adjoint; inference retains one live density.
    """
    if not isinstance(model, StreamModel) or not isinstance(state, StreamState):
        raise TypeError("StreamModel and StreamState required")
    if state.model_id != model.model_id or type(record) is not bool:
        raise ValueError("model identity and explicit recording flag required")
    state = make_state(model, state.step, state.boundary, state.density,
                       state.queue, state.count)
    if getattr(next_boundary, "requires_grad", False):
        raise ValueError("NumPy boundary values must be ordinary inputs")
    heights = np.array(next_boundary, dtype=np.float64, copy=True)
    p, q = model.profile, model.profile.quadrature
    if (heights.ndim != 1 or not len(heights) or not np.isfinite(heights).all()
            or state.step + len(heights) > p.max_steps):
        raise ValueError("nonempty finite new boundary knots within the horizon required")
    k, m, dt = len(heights), p.nodes, p.dt
    estimate = 8 * (16 * m * m + 36 * m + 4 * (q.delay_steps + 1)
                    + 8 * (k + 1) + ((k + 1) * m if record else 0))
    if estimate > p.array_budget_bytes:
        raise MemoryError("chunk exceeds the explicit named-array budget")
    boundary = np.concatenate(([state.boundary], heights))
    rates = model.drift - np.diff(boundary) / dt
    if not np.isfinite(rates).all():
        raise ValueError("relative drift overflow")
    history = np.empty((k + 1, m), dtype=float) if record else None
    if record:
        history[0] = state.density
    values = np.empty(k, dtype=float)
    current = state
    maximum_partition = maximum_tail = 0.0
    minimum_defect, maximum_defect = math.inf, -math.inf
    for offset, rate in enumerate(rates):
        initial = current.step == 0
        mass = current.density * q.weights
        released = dt * current.queue[0] if current.step >= q.delay_steps else 0.0
        flux = float(mass @ affine_hit_density(q.grid, rate, model.sigma, dt))
        flux += released * float(affine_hit_density(model.reset_margin, rate, model.sigma, dt))
        if initial:
            flux += float(affine_hit_density(model.initial_margin, rate, model.sigma, dt))
            rho = killed_kernel(model.initial_margin, q.grid, rate, model.sigma, dt)
        else:
            kernel = killed_kernel(q.grid[:, None], q.grid[None, :], rate, model.sigma, dt)
            rho = mass @ kernel
            del kernel
        if released != 0:
            rho += released * killed_kernel(model.reset_margin, q.grid, rate, model.sigma, dt)
        if (not np.isfinite(rho).all() or not math.isfinite(flux)
                or np.any(rho < 0) or flux < 0):
            raise ArithmeticError("nonfinite or negative aggregate state")

        hg, sg = hit_and_survival(q.grid, rate, model.sigma, dt)
        hr, sr = hit_and_survival(model.reset_margin, rate, model.sigma, dt)
        hi, si = hit_and_survival(model.initial_margin, rate, model.sigma, dt) if initial else (0.0, 0.0)
        incoming = float(mass.sum() + released + float(initial))
        hit = float(mass @ hg + released * hr + hi)
        survival = float(mass @ sg + released * sr + si)
        grid_mass = float(rho @ q.weights)
        partition, defect = incoming - hit - survival, survival - grid_mass
        scale = model.sigma * math.sqrt(dt)
        tail = float(mass @ ndtr((q.grid + rate * dt - p.cutoff) / scale))
        tail += released * float(ndtr((model.reset_margin + rate * dt - p.cutoff) / scale))
        if initial:
            tail += float(ndtr((model.initial_margin + rate * dt - p.cutoff) / scale))
        allowance = p.mass_tolerance * max(1.0, incoming)
        if (not all(math.isfinite(v) for v in (incoming, hit, survival, grid_mass, partition, defect, tail))
                or min(incoming, hit, survival, grid_mass, tail) < 0
                or abs(partition) > allowance or defect < -allowance or defect > tail + allowance):
            raise ArithmeticError("aggregate spatial mass unresolved; refine nodes or cutoff")
        maximum_partition = max(maximum_partition, abs(partition))
        maximum_tail = max(maximum_tail, tail)
        minimum_defect, maximum_defect = min(minimum_defect, defect), max(maximum_defect, defect)
        count = current.count + 0.5 * dt * (current.queue[-1] + flux)
        recent = np.concatenate((current.queue[1:], [flux]))
        current = make_state(model, current.step + 1, boundary[offset + 1], rho, recent, count)
        values[offset] = flux
        if record:
            history[offset + 1] = rho
    boundary.setflags(write=False)
    values.setflags(write=False)
    if record:
        history.setflags(write=False)
    tape = ChunkTape(model, state, current, boundary, history, values) if record else None
    return ChunkResult(current, values, tape, {
        "estimated_chunk_array_bytes": estimate,
        "live_state_array_bytes": current.state_array_bytes,
        "saved_density_bytes": history.nbytes if record else 0,
        "maximum_local_partition_error": maximum_partition,
        "maximum_local_free_endpoint_tail_bound": maximum_tail,
        "minimum_local_quadrature_defect": minimum_defect,
        "maximum_local_quadrature_defect": maximum_defect,
        "model_scope": "original uncorrected aggregate finite quadrature",
        "budget_scope": "named arrays, excluding interpreter/library caches and caller tapes",
    })
