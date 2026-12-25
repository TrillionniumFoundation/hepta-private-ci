"""Realize supplied boundary-target anchors through an affine controller edit.

This solves a regularized realization problem. It does not infer useful task
targets or optimize an unobserved end-to-end loss. No neural VJP is called.
"""
from dataclasses import dataclass
import math
from pathlib import Path
from types import MappingProxyType
import sys
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE/'fixed_upper_closed_loop_20261222'))
from closed_loop import frozen
from coupled import sigmoid


@dataclass(frozen=True)
class Edit:
    configuration: tuple
    parameters: dict
    design: np.ndarray
    target_drives: np.ndarray
    target_costs: np.ndarray
    input_anchors: np.ndarray
    state_anchors: np.ndarray
    prior: np.ndarray
    edited: np.ndarray
    drive_residual: np.ndarray
    diagnostics: dict


def realize(network, parameters, inputs, summaries, target_costs, *, strength=1e-4):
    """Return a new U/bias candidate; all other controller arrays stay fixed."""
    u, s, target = frozen(inputs), frozen(summaries), frozen(target_costs)
    if u.ndim != 2 or len(u) < 1 or u.shape[1] != network.input_size:
        raise ValueError('nonempty input anchors required')
    if s.shape != (len(u), network.n) or target.shape != s.shape:
        raise ValueError('one state and cost target per anchor/cell required')
    if not math.isfinite(strength) or strength <= 0:
        raise ValueError('positive finite regularization required')
    layer = network.controller
    if np.any(target <= layer.lower) or np.any(target >= layer.upper):
        raise ValueError('target costs must lie strictly inside the controller box')
    supplied, actual = network.parameters(parameters)
    scalar_start = layer.scalar_solves_total
    drives = []
    for row_u, row_s, costs in zip(u, s, target):
        x = layer.x_lower+(layer.H-layer.x_lower)*sigmoid(row_s+actual['E']@row_u+actual['xi'])
        fields = layer.fields(costs, x)
        probability = (costs-layer.lower)/layer.span
        logit = np.log(probability)-np.log1p(-probability)
        drives.append(logit-actual['V']@row_s-np.einsum('aij,aj->i', actual['W'], fields.features))
    design = np.column_stack((u, np.ones(len(u))))
    prior = np.vstack((supplied['U'].T, supplied['bias'][None, :]))
    targets = np.array(drives)
    residual0 = design@prior-targets
    augmented = np.vstack((design, math.sqrt(strength)*np.eye(design.shape[1])))
    rhs = np.vstack((-residual0, np.zeros_like(prior)))
    delta, _, rank, singular = np.linalg.lstsq(augmented, rhs, rcond=None)
    edited = prior+delta
    residual = design@edited-targets
    normal = design.T@residual+strength*delta
    denominator = 1+np.max(np.abs(design.T@residual0))
    normal_error = float(np.max(np.abs(normal))/denominator)
    if not np.isfinite(edited).all() or normal_error > 1e-10:
        raise ArithmeticError('affine edit failed its numerical optimality check')
    candidate = {key: np.array(value, copy=True) for key, value in supplied.items()}
    candidate['U'], candidate['bias'] = edited[:-1].T.copy(), edited[-1].copy()
    retained, _ = network.parameters(candidate)
    diagnostics = dict(strength=strength, objective_before=float(np.sum(residual0**2)),
        objective_after=float(np.sum(residual**2)+strength*np.sum(delta**2)),
        rank=int(rank), singular_values=singular.tolist(), normal_scaled_residual=normal_error,
        edited_parameters=int(edited.size), frozen_keys=sorted(set(supplied)-{'U', 'bias'}),
        scalar_inverse_calls=layer.scalar_solves_total-scalar_start,
        least_squares_solves=1, neural_vjp_calls=0,
        target_source='caller-supplied anchors; useful task targets are not inferred')
    return Edit(network.configuration(), MappingProxyType(dict(retained)), frozen(design),
                frozen(targets), target, u, s, frozen(prior), frozen(edited),
                frozen(residual), diagnostics)


def verify_realization(network, edit):
    """Resolve the edited equilibrium and its anchor-specific error bounds.

    Endpoint derivative bounds are the existing inflated binary64 bounds, not
    outward interval bounds. This is a numerical check of the exact-real theorem.
    """
    if edit.configuration != network.configuration():
        raise ValueError('edit belongs to a different operator configuration')
    layer = network.controller
    _, actual = network.parameters(edit.parameters)
    gbar = layer.span[:, None]/4*np.einsum('aij,aj->ij', np.abs(actual['W']), layer.L)
    resolvent = np.linalg.solve(np.eye(network.n)-gbar, np.eye(network.n))
    if np.min(resolvent) < -1e-14:
        raise ArithmeticError('nonnegative contraction resolvent unavailable')
    results, start = [], layer.scalar_solves_total
    for u, s, target, residual in zip(edit.input_anchors, edit.state_anchors,
                                    edit.target_costs, edit.drive_residual):
        solution = layer.solve(s, u, actual)
        error = np.abs(solution.cost-target)
        forcing = layer.span/4*np.abs(residual)+solution.residual
        cost_bound = resolvent@forcing
        boundaries = np.array([layer.inverse(m, k).boundary for m, k in zip(layer.models, target)])
        boundary_error = np.abs(solution.fields.boundary-boundaries)
        boundary_bound = layer.B*cost_bound
        results.append(dict(cost=solution.cost.tolist(), target_cost=target.tolist(),
            absolute_cost_error=error.tolist(), cost_error_bound=cost_bound.tolist(),
            absolute_boundary_error=boundary_error.tolist(), boundary_error_bound=boundary_bound.tolist(),
            controller_residual=solution.residual, controller_iterations=solution.iterations))
    return dict(anchors=results, contraction_row_sum=float(np.max(gbar.sum(axis=1))),
        gbar=gbar.tolist(), inverse=np.asarray(resolvent).tolist(),
        scalar_inverse_calls=layer.scalar_solves_total-start, neural_vjp_calls=0,
        scope='specified state/input anchors; not a free-running task-improvement guarantee')

def costs_for_next_boundaries(network, current_boundaries, desired_next_boundaries):
    """Convert strictly reachable next physical boundaries to target costs.

    The returned costs are anchors for realize(), with summaries computed from
    the same old population states. No clipping or instantaneous reset of b is
    performed. Finite controller drives require strictly interior targets.
    """
    current, desired = frozen(current_boundaries), frozen(desired_next_boundaries)
    if current.ndim != 2 or len(current) < 1 or current.shape[1] != network.n or desired.shape != current.shape:
        raise ValueError('matching nonempty boundary-anchor matrices required')
    layer = network.controller
    low = np.array([layer.inverse(m, k).boundary for m, k in zip(layer.models, layer.upper)])
    high = np.array([layer.inverse(m, k).boundary for m, k in zip(layer.models, layer.lower)])
    if np.any(current < low) or np.any(current > high):
        raise ValueError('current boundaries are outside the invariant box')
    alpha = np.array([cell.alpha for cell in network.cells])
    reachable_low = (1-alpha)*current+alpha*low
    reachable_high = (1-alpha)*current+alpha*high
    if np.any(desired <= reachable_low) or np.any(desired >= reachable_high):
        raise ValueError('desired next boundary is outside the strictly reachable interval')
    target = (desired-(1-alpha)*current)/alpha
    if np.any(target <= low) or np.any(target >= high):
        raise ValueError('desired next boundary is outside the strictly reachable interval')
    costs = np.array([[model.fields(float(boundary)).cost for model, boundary in zip(layer.models, row)]
                      for row in target])
    if np.any(costs <= layer.lower) or np.any(costs >= layer.upper):
        raise ArithmeticError('target cost is unresolved inside its strict numerical box')
    return frozen(costs)
