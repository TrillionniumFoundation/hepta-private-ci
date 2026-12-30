"""Coordinate-bound weighted QR summaries for stable distributed readout repair."""
from dataclasses import dataclass
import math
import numpy as np
from . import mergeable_readout as qr
from .stable_transport import IllConditionedReadoutError, StableReadout, _matrix, solve_stable_readout


@dataclass(frozen=True)
class WeightedSummary:
    quadratic: qr.Summary
    weight_contract_id: str
    weight_mass: float


def summarize_stable(hidden, target_logits, row_weights, row_ids, *,
                     coordinate_id, weight_contract_id):
    """Compress explicit weighted observations without worker-local normalization.

    coordinate_id must identify the shared frozen feature coordinates.
    weight_contract_id must identify one globally agreed weighting rule.
    Identity strings bind declared contracts; they do not authenticate a worker.
    """
    h, target = _matrix(hidden, 'hidden'), _matrix(target_logits, 'target_logits')
    if h.shape[0] != target.shape[0] or target.shape[1] < 2:
        raise ValueError('incompatible observation dimensions')
    raw = np.asarray(row_weights)
    if raw.shape != (len(h),):
        raise ValueError('explicit row_weights must match observations')
    weights = _matrix(raw[None, :], 'row_weights')[0]
    if np.any(weights < 0) or not np.any(weights > 0):
        raise ValueError('row weights must have positive total mass and no negative entries')
    if not isinstance(weight_contract_id, str) or not weight_contract_id:
        raise ValueError('missing global weight contract identity')
    with np.errstate(over='raise', invalid='raise'):
        roots = np.sqrt(weights)[:, None]
        centered = target - target.mean(axis=1, keepdims=True)
        summary = qr.leaf(roots * h, roots * centered, row_ids, coordinate_id)
        mass = float(weights.sum())
    if not math.isfinite(mass):
        raise ValueError('nonfinite weight mass')
    return WeightedSummary(summary, weight_contract_id, mass)


def _validate(summary):
    if not isinstance(summary, WeightedSummary):
        raise ValueError('expected WeightedSummary')
    if not isinstance(summary.weight_contract_id, str) or not summary.weight_contract_id:
        raise ValueError('missing global weight contract identity')
    if isinstance(summary.weight_mass, (bool, np.bool_)) or not isinstance(summary.weight_mass, (int, float)):
        raise ValueError('weight mass must be a positive finite number')
    if not math.isfinite(summary.weight_mass) or summary.weight_mass <= 0:
        raise ValueError('weight mass must be a positive finite number')
    return qr._validate(summary.quadratic)


def merge_stable(left, right):
    """Merge disjoint observations in the same coordinates and weighting contract."""
    _validate(left)
    _validate(right)
    if left.weight_contract_id != right.weight_contract_id:
        raise ValueError('global weight contract identity mismatch')
    combined = qr.merge(left.quadratic, right.quadratic)
    mass = math.fsum((left.weight_mass, right.weight_mass))
    if not math.isfinite(mass):
        raise ValueError('nonfinite combined weight mass')
    return WeightedSummary(combined, left.weight_contract_id, mass)


def solve_stable_summary(summary, prior, *, expected_coordinate_id,
                         expected_weight_contract_id, **solver_options):
    """Solve a weighted QR objective, restoring its irreducible residual.

    Absolute targets allow a new prior while coordinates and targets stay fixed.
    Original pointwise errors cannot be reconstructed from the summary.
    """
    r, rhs, ids, residual_squared = _validate(summary)
    if summary.quadratic.coordinate_id != expected_coordinate_id:
        raise ValueError('solver coordinate identity mismatch')
    if summary.weight_contract_id != expected_weight_contract_id:
        raise ValueError('solver global weight contract identity mismatch')
    if 'row_weights' in solver_options:
        raise ValueError('weights are already embedded in the summary')
    solved = solve_stable_readout(r, rhs, prior, row_weights=np.ones(len(r)), **solver_options)
    diagnostics = dict(solved.diagnostics)
    original_cutoff = diagnostics['largest_singular_value'] * max(len(ids), r.shape[1]) * np.finfo(np.float64).eps
    smallest = diagnostics['smallest_positive_singular_value']
    original_unresolved = smallest is not None and smallest <= original_cutoff
    if diagnostics['ridge'] == 0 and diagnostics['radius'] is None and original_unresolved:
        raise IllConditionedReadoutError('undamped summary inverse is unresolved at the original observation scale')
    constant = 0.5 * residual_squared
    for key in ['prior_weighted_half_squared_error', 'stored_weighted_half_squared_error',
                'stored_regularized_objective', 'dual_objective_float64']:
        if diagnostics[key] is not None:
            diagnostics[key] += constant
            if not math.isfinite(diagnostics[key]):
                raise ValueError('unrepresentable reconstructed objective')
    diagnostics['compressed_centered_logit_max_error'] = diagnostics.pop('stored_centered_logit_max_error')
    diagnostics.update({
        'original_rows': len(ids), 'compressed_rows': len(r),
        'original_observation_undamped_rank_threshold': float(original_cutoff),
        'original_observation_rank_unresolved': bool(original_unresolved),
        'compressed_solver_row_weight_sum': diagnostics['row_weight_sum'],
        'row_weight_sum': summary.weight_mass,
        'irreducible_half_squared_error': constant,
        'coordinate_id': expected_coordinate_id, 'weight_contract_id': expected_weight_contract_id,
        'numeric_summary_bytes': int(r.nbytes + rhs.nbytes + 8),
        'int64_row_identity_bytes': 8 * len(ids),
        'original_pointwise_error_available': False,
        'worker_authenticity_verified': False,
        'underlying_raw_observations_verified': False,
        'network_execution_performed': False,
    })
    return StableReadout(solved.field, diagnostics)
