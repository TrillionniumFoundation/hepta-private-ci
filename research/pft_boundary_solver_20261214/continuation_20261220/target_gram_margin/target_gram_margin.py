"""Target-Gram margin reduction; sequential local owners, no physical network."""
import hashlib
from pathlib import Path
import sys
import time
import numpy as np

DEPENDENCY = Path(__file__).resolve().parent.parent / 'output_margin/margin_qp.py'
DEPENDENCY_SHA256 = '2658baa304f870f97ba1f10ddb9ab4367a3d6ab7a87d5ffca9fb78e154647dda'
if hashlib.sha256(DEPENDENCY.read_bytes()).hexdigest() != DEPENDENCY_SHA256:
    raise RuntimeError('frozen margin solver differs')
sys.path.insert(0, str(DEPENDENCY.parent))
from margin_qp import make_problem, solve_margin


class ReductionRejected(ValueError):
    """A registered numerical reduction gate was not satisfied."""


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in 'fiu':
        raise ValueError(f'{name}: real matrix required')
    value = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(value).all():
        raise ValueError(f'{name}: finite matrix required')
    return value


def _factor_psd(matrix, name, rank_rtol):
    size = len(matrix)
    if not size:
        return np.empty(0), np.empty((0, 0)), np.empty((0, 0)), {'dimension': 0, 'rank': 0, 'maximum_eigenvalue': 0.0}
    if not np.isfinite(matrix).all():
        raise ReductionRejected(f'{name}: nonfinite_gram')
    magnitude = max(1.0, float(np.max(np.abs(matrix))))
    symmetry_tolerance = 64 * np.finfo(np.float64).eps * size * magnitude
    if np.max(np.abs(matrix - matrix.T)) > symmetry_tolerance:
        raise ReductionRejected(f'{name}: asymmetric_gram')
    spectrum, vectors = np.linalg.eigh((matrix + matrix.T) / 2)
    scale = max(1.0, float(np.max(np.abs(spectrum))))
    zero_tolerance = 64 * np.finfo(np.float64).eps * size * scale
    rank_cutoff = max(rank_rtol * scale, 4 * zero_tolerance)
    if spectrum[0] < -zero_tolerance:
        raise ReductionRejected(f'{name}: non_psd')
    if np.any((spectrum > zero_tolerance) & (spectrum <= rank_cutoff)):
        raise ReductionRejected(f'{name}: ambiguous_numeric_rank')
    keep = spectrum > rank_cutoff
    diagnostic = {'dimension': size, 'rank': int(np.count_nonzero(keep)),
                  'minimum_eigenvalue': float(spectrum[0]), 'maximum_eigenvalue': float(spectrum[-1]),
                  'zero_tolerance': zero_tolerance, 'rank_cutoff': rank_cutoff,
                  'discarded_numerical_zero_modes': int(np.count_nonzero(~keep)),
                  'jitter_added': False, 'rank_is_numerical_not_interval_certified': True}
    return spectrum[keep], vectors[:, keep], vectors[:, ~keep], diagnostic


def _sum(matrices, shape):
    total = np.zeros(shape, dtype=np.float64)
    for matrix in matrices:
        total += matrix
    return total


def _discarded_mode_witness(blocks, dropped, feature_scale, label):
    if dropped.shape[1] == 0:
        return 0.0
    squared = np.zeros(dropped.shape[1])
    for block in blocks:
        squared += np.sum((block.T @ dropped)**2, axis=0)
    maximum = float(np.sqrt(np.max(squared, initial=0.0)))
    if maximum > 1e-12 * feature_scale:
        raise ReductionRejected(f'{label}: discarded_mode_resolved_in_original_features')
    return maximum


def _margins(logits, targets):
    values = []
    for row, target in zip(logits, targets):
        rivals = row.copy()
        rivals[int(target)] = -np.inf
        values.append(float(row[int(target)] - rivals.max()))
    return values


def numeric_payload(t, p, rank, protection_rank, widths, k, vocabulary):
    n, width = len(widths), sum(widths)
    pzero, tzero = p - protection_rank, t - rank
    stages = {
        'owner_pp_hp_and_H_norm_scalar': 8*n*(p*p+t*p+1),
        'protection_null_witness_broadcast_and_return': 8*n*(p*pzero+pzero),
        'projection_B_broadcast': 8*n*t*p,
        'owner_target_gram_and_protection_cross': 8*n*(t*t+p*t),
        'target_null_witness_broadcast_and_return': 8*n*(t*tzero+tzero),
        'pullback_core_broadcast': 8*n*t*k,
        'original_coordinate_verification_statistics': 8*n*((t+p)*k+1)}
    return {'encoding': 'uncompressed F64 numeric entries only', 'owners': n,
            'owner_widths': widths, 'coordinator_gram_dimensions': [p, t],
            'stages_bytes': stages, 'logical_core_numeric_payload_bytes': sum(stages.values()),
            'optional_proposal_collection_bytes': 8*width*k,
            'feature_distribution_bytes_if_initially_central': 8*(t+p)*width,
            'parent_full_logits_input_bytes': 8*t*vocabulary,
            'reduced_variables': rank*k, 'physical_network_bytes_observed': 0,
            'excluded': ['feature and parent-logit computation', 'serialization metadata',
                         'transport framing', 'physical installation', 'actual model evaluation']}


def solve_target_gram_margin(hidden_blocks, protection_blocks, logits, targets, writable,
                             *, margin=1.0, rank_rtol=1e-12, max_iter=100000, tolerance=1e-9):
    """Return original-coordinate owner updates, or a numerical rejection."""
    started = time.monotonic()
    if not hidden_blocks or len(hidden_blocks) != len(protection_blocks):
        raise ValueError('one paired H/P matrix per owner is required')
    h = [_matrix(value, 'hidden owner') for value in hidden_blocks]
    p = [_matrix(value, 'protection owner') for value in protection_blocks]
    z = _matrix(logits, 'parent logits')
    y, tokens = np.asarray(targets), np.asarray(writable)
    if y.ndim != 1 or tokens.ndim != 1 or y.dtype.kind not in 'iu' or tokens.dtype.kind not in 'iu':
        raise ValueError('integer target and writable vectors required')
    y, tokens = y.astype(np.int64), tokens.astype(np.int64)
    steps, protected = len(h[0]), len(p[0])
    widths = [block.shape[1] for block in h]
    width, classes = sum(widths), len(tokens)
    if (not steps or not all(widths) or z.shape[0] != steps or z.shape[1] < 2
            or y.shape != (steps,) or not classes or len(set(tokens.tolist())) != classes
            or np.any(tokens < 0) or np.any(tokens >= z.shape[1]) or not set(y).issubset(set(tokens))
            or any(hi.shape != (steps, dj) or pi.shape != (protected, dj)
                   for hi, pi, dj in zip(h, p, widths))):
        raise ValueError('inconsistent owner, vocabulary, or target dimensions')
    if not np.isfinite(margin) or margin <= 0 or not 0 < rank_rtol < 1:
        raise ValueError('positive finite margin and rank tolerance required')
    result = {'schema': 'pft.target-gram-margin.v1', 'accepted': False,
              'identity_metric_only': True, 'original_width': width, 'target_rows': steps,
              'protection_rows': protected, 'writable_count': classes, 'owner_widths': widths,
              'coordinator_solver_calls': 0, 'new_model_forwards': 0, 'physical_owner_jobs': 0,
              'physical_network_bytes_observed': 0, 'jitter_added': False,
              'numeric_evidence': 'floating_point_diagnostics'}
    try:
        pp = _sum([block @ block.T for block in p], (protected, protected))
        hp = _sum([hi @ pi.T for hi, pi in zip(h, p)], (steps, protected))
        h_scale = float(np.sqrt(sum(np.sum(hi * hi) for hi in h)))
        ps, pe, pzero, pd = _factor_psd(pp, 'protection_gram', rank_rtol)
        result['protection_spectrum'] = pd
        if len(ps) > width:
            raise ReductionRejected('protection_gram: rank_exceeds_parameter_width')
        p_scale = float(np.sqrt(max(0.0, pd['maximum_eigenvalue'])))
        result['protection_discarded_mode_feature_norm'] = _discarded_mode_witness(p, pzero, p_scale, 'protection_gram')
        projection = ((hp @ pe) / ps) @ pe.T if len(ps) else np.zeros((steps, protected))
        compatibility = float(np.linalg.norm(hp - projection @ pp))
        result['protection_range_compatibility_residual'] = compatibility
        if compatibility > 1e-10 * max(1.0, float(np.linalg.norm(hp))):
            raise ReductionRejected('protection_gram: cross_statistic_outside_retained_range')
        residual = [hi - projection @ pi for hi, pi in zip(h, p)]
        kernel = _sum([block @ block.T for block in residual], (steps, steps))
        cross = _sum([pi @ hi.T for pi, hi in zip(p, residual)], (protected, steps))
        orthogonality = float(np.linalg.norm(cross))
        result['residual_feature_protection_cross_norm'] = orthogonality
        if orthogonality > 1e-10 * max(1.0, float(np.linalg.norm(hp))):
            raise ReductionRejected('residual_features: protection_orthogonality_failed')
        spectrum, eigenvectors, tzero, kd = _factor_psd(kernel, 'target_gram', rank_rtol)
        result['target_spectrum'] = kd
        result['target_discarded_mode_feature_norm'] = _discarded_mode_witness(residual, tzero, h_scale, 'target_gram')
        rank = len(spectrum)
        if rank + len(ps) > width:
            raise ReductionRejected('target_gram: combined_numeric_rank_exceeds_width')
        result['baseline_free_variables'] = (width - len(ps)) * classes
        result['reduced_variables'] = rank * classes
        result['payload'] = numeric_payload(steps, protected, rank, len(ps), widths, classes, z.shape[1])
        if not rank:
            if min(_margins(z, y)) < margin:
                raise ReductionRejected('boundary_not_representable_at_registered_numerical_rank')
            updates = [np.zeros((dj, classes)) for dj in widths]
            reduced_energy, reduced_delta = 0.0, np.zeros((steps, classes))
            result['solver'] = {'accepted': True, 'status': 'zero_rank_already_satisfied',
                                'iterations': 0, 'variables': 0, 'energy': 0.0}
        else:
            reduced_hidden = eigenvectors * np.sqrt(spectrum)
            problem = make_problem(reduced_hidden, z, y, tokens, np.empty((0, rank)), margin=margin)
            result['coordinator_solver_calls'] = 1
            coordinates, solver = solve_margin(problem, max_iter=max_iter, tolerance=tolerance)
            result['solver'] = solver
            if coordinates is None or not solver['accepted']:
                raise ReductionRejected('reduced_qp_not_accepted')
            core = (eigenvectors / np.sqrt(spectrum)) @ coordinates
            updates = [block.T @ core for block in residual]
            reduced_energy = float(0.5 * np.sum(coordinates * coordinates))
            reduced_delta = reduced_hidden @ coordinates
        delta = _sum([hi @ ui for hi, ui in zip(h, updates)], (steps, classes))
        preservation = _sum([pi @ ui for pi, ui in zip(p, updates)], (protected, classes))
        energy = float(sum(0.5 * np.sum(ui * ui) for ui in updates))
        candidate = z.copy()
        candidate[:, tokens] += delta
        margins = _margins(candidate, y)
        protection_max = float(np.max(np.abs(preservation), initial=0.0))
        energy_error = abs(energy - reduced_energy)
        range_error = float(np.linalg.norm(delta - reduced_delta))
        finite = all(np.isfinite(value) for value in [energy, protection_max, energy_error, range_error, *margins])
        result.update(energy=energy, reduced_energy=reduced_energy, energy_identity_error=energy_error,
                      original_margins=margins, original_minimum_margin=min(margins),
                      original_protection_max=protection_max, original_range_reconstruction_error=range_error)
        if not (finite and min(margins) >= margin - 1e-7 and protection_max <= 1e-8
                and energy_error <= 1e-7 * max(1.0, energy, reduced_energy)
                and range_error <= 1e-8 * max(1.0, float(np.linalg.norm(reduced_delta)))):
            raise ReductionRejected('original_coordinate_verification_failed')
        result.update(accepted=True, status='accepted', wall_seconds=time.monotonic() - started)
        return updates, result
    except (ReductionRejected, np.linalg.LinAlgError, FloatingPointError) as error:
        result.update(status=str(error), wall_seconds=time.monotonic() - started)
        return None, result
