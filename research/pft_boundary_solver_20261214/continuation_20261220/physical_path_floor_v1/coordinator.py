"""Probability-floor coordinator; an external controller transfers bound receipts.

Only received owner statistics produce B and C. Central H/P are used afterwards
for an independent assembled-proposal check, never to replace missing receipts.
"""
from pathlib import Path
import re
import sys
import numpy as np
from owner_worker import SCHEMA, decode, digest, dump_new, encode, load_json

import hashlib
import importlib.util
import math

V2_DIRECTORY = Path(__file__).resolve().parent.parent/'path_probability_floor'/'v2'
V2_FILES = {
    'path_probability_floor.py': '72c4bb488b8c97ad37066ebcac65f7a9de2331fcd8f9712cca54f7663fc02ab5',
    'newton_cg_refinement.py': '4c87485836b7639d0b24a218e398afd980c055f6228021e2955931e4ae6fde5e',
    'PROTOCOL_V2.json': '1907af8764abd41ff9f3e7007ef7896a5d483bb867f7d98bc638ca9879f56484',
}
RHO = .95
SOLVER_OPTIONS = {
    'rank_rtol': 1e-12, 'initial_lambda': 1., 'max_lambda': 2.**40,
    'max_bracket_steps': 41, 'max_bisections': 60, 'inner_maxiter': 2000,
    'inner_maxfun': 4000, 'inner_maxls': 50, 'inner_gtol': 1e-10,
    'inner_ftol': 1e-15, 'relative_gap_tolerance': 1e-6,
    'stationarity_tolerance': 1e-7, 'refinement_max_steps': 8,
    'refinement_max_cg_iterations': 128, 'refinement_max_backtracks': 24,
    'refinement_armijo': 1e-4, 'retain_candidate': False,
}
_FLOOR = None


def load_floor():
    """Load the reviewed V2 bytes without changing its solver or options."""
    global _FLOOR
    for name, expected in V2_FILES.items():
        if digest(V2_DIRECTORY/name) != expected:
            raise RuntimeError('registered floor dependency differs: '+name)
    if _FLOOR is None:
        for module_name, filename in [
            ('newton_cg_refinement', 'newton_cg_refinement.py'),
            ('_physical_path_floor_bound_v2', 'path_probability_floor.py'),
        ]:
            path = V2_DIRECTORY/filename
            existing = sys.modules.get(module_name)
            if existing is not None:
                if not getattr(existing, '__file__', None) or digest(existing.__file__) != V2_FILES[filename]:
                    raise RuntimeError('incompatible preloaded dependency: '+module_name)
                module = existing
            else:
                spec = importlib.util.spec_from_file_location(module_name, path)
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                try:
                    spec.loader.exec_module(module)
                except BaseException:
                    sys.modules.pop(module_name, None)
                    raise
            if filename == 'path_probability_floor.py':
                _FLOOR = module
    return _FLOOR


WORKER = Path(__file__).resolve().parent/'owner_worker.py'


def matrix(value, shape):
    value = np.asarray(value, dtype=np.float64)
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError('finite matrix with fixed registered shape required')
    return value


def require_full_rank_psd(value, name):
    size = len(value)
    magnitude = max(1., float(np.max(np.abs(value))))
    if np.max(np.abs(value-value.T)) > 64*np.finfo(float).eps*size*magnitude:
        raise ValueError(name+': asymmetric Gram')
    eigenvalues, vectors = np.linalg.eigh((value+value.T)/2)
    scale = max(1., float(np.max(np.abs(eigenvalues))))
    cutoff = max(1e-12*scale, 256*np.finfo(float).eps*size*scale)
    # This distinct protocol admits full retained ranks only: no dropped modes.
    if eigenvalues[0] <= cutoff:
        raise ValueError(name+': full retained rank admission failed; no jitter or truncation')
    return eigenvalues, vectors, {'rank': size, 'minimum_eigenvalue': float(eigenvalues[0]),
                                 'maximum_eigenvalue': float(eigenvalues[-1]),
                                 'rank_cutoff': cutoff, 'jitter_added': False,
                                 'evidence': 'floating-point rank diagnostics'}


def prepare_owner_files(directory, hidden, protection, run_id, source_commit, problem_identity_sha256):
    """Prepare immutable packets; root publishes their manifest before dispatch."""
    h, p = matrix(hidden, (33, 128)), matrix(protection, (16, 128))
    if (re.fullmatch(r'[A-Za-z0-9_-]{1,80}', run_id) is None
            or re.fullmatch(r'[0-9a-f]{40}', source_commit) is None
            or re.fullmatch(r'[0-9a-f]{64}', problem_identity_sha256) is None):
        raise ValueError('registered run, source commit and parent candidate digest required')
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    files = []
    for owner, start in [('owner_0', 0), ('owner_1', 64)]:
        owner_dir = directory/owner
        owner_dir.mkdir()
        packet = {'schema': SCHEMA, 'case': 'case_03', 'run_id': run_id, 'owner_id': owner,
                  'source_commit': source_commit, 'problem_identity_sha256': problem_identity_sha256,
                  'worker_sha256': digest(WORKER), 'feature_columns': [start, start+64],
                  'H': encode(h[:, start:start+64].tolist()),
                  'P': encode(p[:, start:start+64].tolist())}
        path = owner_dir/'INPUT.json'
        dump_new(path, packet)
        request = write_request(owner_dir, 1)
        files.append({'owner_id': owner, 'input_path': str(path), 'input_sha256': digest(path),
                      'request_path': str(request), 'request_sha256': digest(request)})
    return files


def write_request(owner_directory, phase, payload=None):
    directory = Path(owner_directory)
    packet, input_sha = load_json(directory/'INPUT.json')
    if phase > 1:
        read_bound_result(directory, phase-1)
    previous_sha = None if phase == 1 else digest(directory/f'phase_{phase-1}_result.json')
    request = {'schema': SCHEMA, 'phase': phase, 'run_id': packet['run_id'],
               'owner_id': packet['owner_id'], 'worker_sha256': packet['worker_sha256'],
               'input_sha256': input_sha, 'previous_receipt_sha256': previous_sha}
    if phase in (2, 3):
        name, shape = ('B', (33, 16)) if phase == 2 else ('C', (33, 28))
        request[name] = encode(matrix(payload, shape).tolist())
    elif phase != 1:
        raise ValueError('unknown phase')
    path = directory/f'phase_{phase}_request.json'
    dump_new(path, request)
    return path


def read_bound_result(owner_directory, phase):
    directory = Path(owner_directory)
    inputs, input_sha = load_json(directory/'INPUT.json')
    request_path = directory/f'phase_{phase}_request.json'
    request, request_sha = load_json(request_path)
    result, _ = load_json(directory/f'phase_{phase}_result.json')
    if phase > 1:
        read_bound_result(directory, phase-1)
        if digest(directory/f'phase_{phase-1}_result.json') != request['previous_receipt_sha256']:
            raise ValueError('local predecessor receipt bytes changed')
    if (not result['complete'] or result['integrity_errors'] or result['schema'] != SCHEMA
            or result['phase'] != phase or result['run_id'] != inputs['run_id']
            or result['owner_id'] != inputs['owner_id'] or result['input_sha256'] != input_sha
            or result['request_sha256'] != request_sha or result['worker_sha256'] != digest(WORKER)
            or result['source_commit'] != inputs['source_commit']
            or result['problem_identity_sha256'] != inputs['problem_identity_sha256']
            or result['previous_receipt_sha256'] != request['previous_receipt_sha256']
            or result['model_loads'] != 0 or result['model_forwards'] != 0
            or result['network_calls_by_worker'] != 0):
        raise ValueError('owner receipt identity or execution result differs')
    limits = result['limits']
    if (limits.get('synthetic_test_only') or limits['address_space_bytes'] > 256*1024*1024
            or len(limits['cpu_affinity']) != 1 or limits['wall_alarm_seconds'] > 55
            or limits['cpu_hard_seconds'] > 55):
        raise ValueError('owner process resource admission differs')
    return result


def check_owner_pair(results, phase):
    if (len(results) != 2 or {result['owner_id'] for result in results} != {'owner_0', 'owner_1'}
            or len({result['run_id'] for result in results}) != 1
            or len({result['source_commit'] for result in results}) != 1
            or len({result['problem_identity_sha256'] for result in results}) != 1
            or any(result['phase'] != phase or not result['complete'] or result['integrity_errors']
                   for result in results)):
        raise ValueError('two distinct bound owner results from the same phase/run required')
    return {key: results[0][key] for key in ('run_id', 'source_commit', 'problem_identity_sha256')}


def aggregate(results, key, shape):
    return sum((np.asarray(decode(result['outputs'][key], shape)) for result in results),
               np.zeros(shape, dtype=np.float64))


def projection_from_phase1(results):
    binding = check_owner_pair(results, 1)
    pp, hp = aggregate(results, 'PP', (16, 16)), aggregate(results, 'HP', (33, 16))
    spectrum, vectors, diagnostic = require_full_rank_psd(pp, 'P Gram')
    projection = ((hp@vectors)/spectrum)@vectors.T
    residual = float(np.linalg.norm(hp-projection@pp))
    if residual > 1e-10*max(1., float(np.linalg.norm(hp))):
        raise ValueError('HP range compatibility failed')
    hnorm = sum(result['outputs']['H_squared_norm'] for result in results)
    if not np.isfinite(hnorm) or hnorm <= 0:
        raise ValueError('owner H norm statistic is invalid')
    return projection, {'PP': pp, 'HP': hp, 'P_inverse': (vectors/spectrum)@vectors.T,
                        'P_spectrum': diagnostic, 'binding': binding,
                        'range_compatibility_residual': residual, 'H_squared_norm': hnorm}


def pullback_from_phase2(results, phase1, logits, targets, writable):
    binding = check_owner_pair(results, 2)
    if binding != phase1['binding']:
        raise ValueError('phase 2 differs from the received phase 1 problem identity')
    z = matrix(logits, (33, 50304))
    targets, writable = np.asarray(targets), np.asarray(writable)
    if (targets.shape != (33,) or writable.shape != (28,)
            or targets.dtype.kind not in 'iu' or writable.dtype.kind not in 'iu'):
        raise ValueError('registered target/writable dimensions or integer types differ')
    kernel = aggregate(results, 'K', (33, 33))
    cross = aggregate(results, 'P_cross', (16, 33))
    cross_norm = float(np.linalg.norm(cross))
    if cross_norm > 1e-10*max(1., float(np.linalg.norm(phase1['HP']))):
        raise ValueError('projected features are not orthogonal to protection')
    spectrum, vectors, diagnostic = require_full_rank_psd(kernel, 'target Gram')
    reduced_hidden = vectors*np.sqrt(spectrum)
    floor = load_floor()
    # Returned update is in reduced_hidden's INPUT coordinates. Its internally
    # rotated reduced_coordinates must never be used in this pullback.
    coordinates, numerical = floor.solve_probability_floor(
        reduced_hidden, z, targets, writable, protection=np.empty((0, 33)),
        metric=None, rho=RHO, **SOLVER_OPTIONS)
    info = {'accepted': False, 'binding': binding, 'solver': numerical,
            'target_spectrum': diagnostic, 'P_cross_norm': cross_norm,
            'reduced_variables': 924, 'coordinator_solver_calls': 1,
            'jitter_added': False, 'uses_received_owner_statistics_only': True}
    if coordinates is None or not numerical['accepted']:
        info['status'] = 'registered_reduced_floor_rejected_no_phase3'
        return None, info
    coordinates = matrix(coordinates, (33, 28))
    reduction = numerical['reduction']
    if (reduction['target_rank'] != 33 or reduction['variables'] != 924
            or reduction['protection_spectrum']['rank'] != 0):
        raise ValueError('floor V2 changed the full admitted target space')
    core = (vectors/np.sqrt(spectrum))@coordinates
    if not np.isfinite(core).all():
        raise ValueError('nonfinite pullback')
    info.update(accepted=True, status='reduced_floor_accepted_pending_original_checks',
                reduced_energy=float(np.sum(coordinates**2)/2),
                reduced_delta=reduced_hidden@coordinates,
                returned_input_coordinates=coordinates)
    return core, info


def original_floor_diagnostic(hidden, protection, logits, targets, writable, update,
                              multiplier, p_inverse, hp, owner_pu):
    """Independent full-vocabulary original-space diagnostic.

    The equality-multiplier and residual use received PP/HP/PU statistics.
    The actual H/P/U product is independently evaluated for the certificate;
    this function cannot construct or alter the proposal.
    """
    floor = load_floor()
    h, p, z, u = (np.asarray(value, dtype=np.float64)
                  for value in (hidden, protection, logits, update))
    y, tokens = np.asarray(targets), np.asarray(writable)
    if not np.isfinite(multiplier) or multiplier < 0:
        raise ValueError('finite nonnegative floor multiplier required')
    index = {int(token): i for i, token in enumerate(tokens)}
    columns = np.array([index[int(target)] for target in y])
    with np.errstate(over='raise', invalid='raise'):
        current = z.copy()
        current[:, tokens] += h@u
        relative = current-current[np.arange(len(h)), y, None]
        row_loss = floor.logsumexp(relative, axis=1)
        shift_gradient = np.exp(relative[:, tokens]-row_loss[:, None])
        shift_gradient[np.arange(len(h)), columns] -= 1.
        loss = float(np.sum(row_loss))
        energy = float(np.sum(u*u)/2)
        pu = p@u
        zeta = -np.asarray(p_inverse)@(np.asarray(owner_pu)+multiplier*np.asarray(hp).T@shift_gradient)
        residual = u+multiplier*h.T@shift_gradient+p.T@zeta
        residual_norm = float(np.linalg.norm(residual))
        equality_term = float(np.sum(zeta*pu))
        lower = energy+multiplier*(loss+math.log(RHO))+equality_term-residual_norm**2/2
        tolerant_lower = lower-1e-8*float(np.sum(np.abs(zeta)))
        best_lower = max(0., lower)
        gap = energy-best_lower
        scale = max(1., energy)
        roundoff = 64*np.finfo(float).eps*sum(h.shape)*scale
        probability = float(math.exp(-loss))
    values = [loss, energy, residual_norm, equality_term, lower, tolerant_lower,
              best_lower, gap, probability, float(np.linalg.norm(zeta))]
    finite = bool(all(np.isfinite(values)) and np.isfinite(zeta).all()
                  and np.isfinite(residual).all() and np.isfinite(row_loss).all())
    gates = {
        'finite_original_diagnostic': finite,
        'strict_loss_floor': bool(finite and loss <= -math.log(RHO)),
        'strict_probability_floor': bool(finite and probability >= RHO),
        'original_stationarity': bool(finite and residual_norm <= SOLVER_OPTIONS['stationarity_tolerance']
                                      *max(1., math.sqrt(max(0., 2*energy)))),
        'original_duality_gap': bool(finite and -roundoff <= gap <=
                                     SOLVER_OPTIONS['relative_gap_tolerance']*scale),
    }
    return {'gates': gates, 'accepted': bool(all(gates.values())),
            'original_full_vocabulary_loss': loss, 'alpha': -math.log(RHO),
            'path_probability_F64': probability,
            'conditional_target_probabilities_F64': np.exp(-row_loss).tolist(),
            'energy': energy, 'multiplier': float(multiplier),
            'equality_multiplier_norm': float(np.linalg.norm(zeta)),
            'equality_linear_term_retained': equality_term,
            'original_stationarity_norm': residual_norm,
            'original_dual_lower_diagnostic': lower,
            'protection_tolerance_adjusted_lower_diagnostic': tolerant_lower,
            'original_best_lower_diagnostic': best_lower,
            'ordinary_F64_original_duality_gap': gap,
            'relative_original_duality_gap': gap/scale,
            'negative_gap_roundoff_allowance': roundoff,
            'ordinary_F64_diagnostics_only': True,
            'uses_selected_multiplier_only_not_reduced_best_bound': True}


def verify_phase3(results, solution, hidden, protection, logits, targets, writable, parent_rows,
                  offline_update, phase1):
    binding = check_owner_pair(results, 3)
    if binding != solution['binding'] or binding != phase1['binding'] or not solution['accepted']:
        raise ValueError('phase 3 differs from the accepted received-statistics problem')
    ordered = sorted(results, key=lambda result: result['owner_id'])
    h, p = matrix(hidden, (33, 128)), matrix(protection, (16, 128))
    z = matrix(logits, (33, 50304))
    # These returned U blocks are the only proposal. No centralized replacement.
    update = np.vstack([decode(result['outputs']['U'], (64, 28)) for result in ordered])
    hu, pu = h@update, p@update
    owner_hu, owner_pu = aggregate(ordered, 'HU', (33, 28)), aggregate(ordered, 'PU', (16, 28))
    energy = float(np.sum(update**2)/2)
    owner_energy = float(sum(result['outputs']['energy'] for result in ordered))
    hu_error, pu_error = float(np.linalg.norm(hu-owner_hu)), float(np.linalg.norm(pu-owner_pu))
    energy_stats_error = abs(energy-owner_energy)
    range_error = float(np.linalg.norm(hu-solution['reduced_delta']))
    energy_error = abs(energy-solution['reduced_energy'])
    protection_max = float(np.max(np.abs(pu)))
    finite = bool(all(np.isfinite([energy, owner_energy, hu_error, pu_error, energy_stats_error,
                                  range_error, energy_error, protection_max])))
    gates = {
        'finite_original_statistics': finite,
        'original_protection': bool(finite and protection_max <= 1e-8),
        'owner_HU_statistics': bool(finite and hu_error <= 1e-10*max(1., float(np.linalg.norm(hu)))),
        'owner_PU_statistics': bool(finite and pu_error <= 1e-10*max(1., float(np.linalg.norm(pu)))),
        'owner_energy_statistics': bool(finite and energy_stats_error <= 1e-10*max(1., energy)),
        'original_energy_identity': bool(finite and energy_error <= 1e-7*
                                         max(1., energy, solution['reduced_energy'])),
        'original_range_identity': bool(finite and range_error <= 1e-8*
                                        max(1., float(np.linalg.norm(solution['reduced_delta'])))),
    }
    diagnostic = original_floor_diagnostic(h, p, z, targets, writable, update,
        solution['solver']['multiplier'], phase1['P_inverse'], phase1['HP'], owner_pu)
    gates.update(diagnostic['gates'])
    parent = np.asarray(parent_rows)
    if parent.shape != (28, 128) or parent.dtype != np.float32 or not np.isfinite(parent).all():
        raise ValueError('bound finite parent F32 rows required')
    installed = (parent.astype(np.float64)+update.T).astype(np.float32)
    reference = matrix(offline_update, (128, 28))
    difference = float(np.linalg.norm(update-reference))
    reference_energy = float(np.sum(reference**2)/2)
    reference_installed = (parent.astype(np.float64)+reference.T).astype(np.float32)
    reference_passed = bool(difference <= 1e-6*max(1., float(np.linalg.norm(reference)))
                            and abs(energy-reference_energy) <= 1e-6*max(1., energy, reference_energy))
    report = {'accepted': bool(all(gates.values()) and np.isfinite(installed).all() and reference_passed),
              'gates': gates, 'original_coordinate_checks_passed': bool(all(gates.values())),
              'F32_proposal_finite': bool(np.isfinite(installed).all()),
              'original_protection_max': protection_max, 'energy': energy,
              'owner_HU_vs_central_error': hu_error, 'owner_PU_vs_central_error': pu_error,
              'owner_energy_vs_central_error': energy_stats_error, 'energy_identity_error': energy_error,
              'range_identity_error': range_error, 'original_floor': diagnostic,
              'offline_proposal_difference': difference, 'offline_energy_difference': energy-reference_energy,
              'offline_agreement_passed': reference_passed,
              'offline_reference_role': 'fresh V3 same H/P/Z/S/rho floor; verification only after owner pullback',
              'F32_word_differences_from_offline': int(np.count_nonzero(installed.view(np.uint32)
                                                                     != reference_installed.view(np.uint32))),
              'F32_word_count': int(installed.size), 'new_model_forwards': 0,
              'new_actual_greedy_or_quality_evaluation': False,
              'physical_execution_requires_external_transport_receipts': True,
              'full_training_speedup': None, 'full_parameter_recovery': False}
    return update, installed, report
