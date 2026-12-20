"""Local coordinator kernels; an external controller transfers bound receipts.

Only received owner statistics produce B and C. Central H/P are used afterwards
for an independent assembled-proposal check, never to replace missing receipts.
"""
from pathlib import Path
import re
import sys
import numpy as np
from owner_worker import SCHEMA, decode, digest, dump_new, encode, load_json

DEPENDENCY = Path(__file__).resolve().parent.parent/'output_margin'/'margin_qp.py'
DEPENDENCY_SHA256 = '2658baa304f870f97ba1f10ddb9ab4367a3d6ab7a87d5ffca9fb78e154647dda'
if digest(DEPENDENCY) != DEPENDENCY_SHA256:
    raise RuntimeError('registered frozen margin solver differs')
sys.path.insert(0, str(DEPENDENCY.parent))
from margin_qp import make_problem, solve_margin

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


def prepare_owner_files(directory, hidden, protection, run_id, source_commit, parent_candidate_sha256):
    """Prepare immutable packets; root publishes their manifest before dispatch."""
    h, p = matrix(hidden, (33, 128)), matrix(protection, (16, 128))
    if (re.fullmatch(r'[A-Za-z0-9_-]{1,80}', run_id) is None
            or re.fullmatch(r'[0-9a-f]{40}', source_commit) is None
            or re.fullmatch(r'[0-9a-f]{64}', parent_candidate_sha256) is None):
        raise ValueError('registered run, source commit and parent candidate digest required')
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    files = []
    for owner, start in [('owner_0', 0), ('owner_1', 64)]:
        owner_dir = directory/owner
        owner_dir.mkdir()
        packet = {'schema': SCHEMA, 'case': 'case_03', 'run_id': run_id, 'owner_id': owner,
                  'source_commit': source_commit, 'parent_candidate_sha256': parent_candidate_sha256,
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
            or result['parent_candidate_sha256'] != inputs['parent_candidate_sha256']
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
            or len({result['parent_candidate_sha256'] for result in results}) != 1
            or any(result['phase'] != phase or not result['complete'] or result['integrity_errors']
                   for result in results)):
        raise ValueError('two distinct bound owner results from the same phase/run required')


def aggregate(results, key, shape):
    return sum((np.asarray(decode(result['outputs'][key], shape)) for result in results),
               np.zeros(shape, dtype=np.float64))


def projection_from_phase1(results):
    check_owner_pair(results, 1)
    pp, hp = aggregate(results, 'PP', (16, 16)), aggregate(results, 'HP', (33, 16))
    spectrum, vectors, diagnostic = require_full_rank_psd(pp, 'P Gram')
    projection = ((hp@vectors)/spectrum)@vectors.T
    residual = float(np.linalg.norm(hp-projection@pp))
    if residual > 1e-10*max(1., float(np.linalg.norm(hp))):
        raise ValueError('HP range compatibility failed')
    hnorm = sum(result['outputs']['H_squared_norm'] for result in results)
    if not np.isfinite(hnorm) or hnorm <= 0:
        raise ValueError('owner H norm statistic is invalid')
    return projection, {'PP': pp, 'HP': hp, 'P_spectrum': diagnostic,
                        'range_compatibility_residual': residual, 'H_squared_norm': hnorm}


def pullback_from_phase2(results, phase1, logits, targets, writable):
    check_owner_pair(results, 2)
    z = np.asarray(logits, dtype=np.float64)
    targets, writable = np.asarray(targets), np.asarray(writable)
    if (z.ndim != 2 or z.shape[0] != 33 or z.shape[1] < 29 or not np.isfinite(z).all()
            or targets.shape != (33,) or writable.shape != (28,)):
        raise ValueError('registered target/writable dimensions differ')
    kernel = aggregate(results, 'K', (33, 33))
    cross = aggregate(results, 'P_cross', (16, 33))
    cross_norm = float(np.linalg.norm(cross))
    if cross_norm > 1e-10*max(1., float(np.linalg.norm(phase1['HP']))):
        raise ValueError('projected features are not orthogonal to protection')
    spectrum, vectors, diagnostic = require_full_rank_psd(kernel, 'target Gram')
    reduced_hidden = vectors*np.sqrt(spectrum)
    problem = make_problem(reduced_hidden, z, targets, writable, np.empty((0, 33)), margin=1.)
    coordinates, numerical = solve_margin(problem, max_iter=100000, tolerance=1e-9)
    if coordinates is None or not numerical['accepted']:
        raise ValueError('one registered reduced joint QP was not accepted: '+str(numerical))
    core = (vectors/np.sqrt(spectrum))@coordinates
    return core, {'solver': numerical, 'target_spectrum': diagnostic,
                  'P_cross_norm': cross_norm, 'reduced_energy': float(np.sum(coordinates**2)/2),
                  'reduced_delta': reduced_hidden@coordinates, 'reduced_variables': 924,
                  'coordinator_solver_calls': 1, 'jitter_added': False}


def verify_phase3(results, solution, hidden, protection, logits, targets, writable, parent_rows,
                  offline_update):
    check_owner_pair(results, 3)
    ordered = sorted(results, key=lambda result: result['owner_id'])
    h, p = matrix(hidden, (33, 128)), matrix(protection, (16, 128))
    update = np.vstack([decode(result['outputs']['U'], (64, 28)) for result in ordered])
    hu, pu = h@update, p@update
    owner_hu, owner_pu = aggregate(ordered, 'HU', (33, 28)), aggregate(ordered, 'PU', (16, 28))
    energy = float(np.sum(update**2)/2)
    owner_energy = float(sum(result['outputs']['energy'] for result in ordered))
    z = np.asarray(logits, dtype=np.float64).copy()
    z[:, writable] += hu
    margins = [float(row[target]-np.max(np.delete(row, target))) for row, target in zip(z, targets)]
    hu_error, pu_error = float(np.linalg.norm(hu-owner_hu)), float(np.linalg.norm(pu-owner_pu))
    energy_stats_error = abs(energy-owner_energy)
    range_error = float(np.linalg.norm(hu-solution['reduced_delta']))
    energy_error = abs(energy-solution['reduced_energy'])
    protection_max = float(np.max(np.abs(pu)))
    accepted = (all(np.isfinite([energy, owner_energy, hu_error, pu_error, energy_stats_error,
                                 range_error, energy_error, protection_max, *margins]))
                and min(margins) >= 1.-1e-7 and protection_max <= 1e-8
                and hu_error <= 1e-10*max(1., float(np.linalg.norm(hu)))
                and pu_error <= 1e-10*max(1., float(np.linalg.norm(pu)))
                and energy_stats_error <= 1e-10*max(1., energy)
                and energy_error <= 1e-7*max(1., energy, solution['reduced_energy'])
                and range_error <= 1e-8*max(1., float(np.linalg.norm(solution['reduced_delta']))))
    parent = matrix(parent_rows, (28, 128))
    installed = (parent+update.T).astype(np.float32)
    report = {'accepted': bool(accepted), 'original_full_vocabulary_margins': margins,
              'original_coordinate_checks_passed': bool(accepted),
              'F32_proposal_finite': bool(np.isfinite(installed).all()),
              'original_protection_max': protection_max, 'energy': energy,
              'owner_HU_vs_central_error': hu_error, 'owner_PU_vs_central_error': pu_error,
              'owner_energy_vs_central_error': energy_stats_error, 'energy_identity_error': energy_error,
              'range_identity_error': range_error, 'new_model_forwards': 0,
              'new_actual_greedy_or_quality_evaluation': False,
              'physical_execution_requires_external_transport_receipts': True}
    offline = matrix(offline_update, (128, 28))
    difference = float(np.linalg.norm(update-offline))
    offline_energy = float(np.sum(offline**2)/2)
    offline_installed = (parent+offline.T).astype(np.float32)
    report.update(offline_proposal_difference=difference, offline_energy_difference=energy-offline_energy,
                  offline_agreement_passed=bool(difference <= 1e-6*max(1., float(np.linalg.norm(offline)))
                                               and abs(energy-offline_energy) <= 1e-6*max(1., energy, offline_energy)),
                  F32_word_differences_from_offline=int(np.count_nonzero(installed.view(np.uint32)
                                                                       != offline_installed.view(np.uint32))),
                  F32_word_count=int(installed.size))
    report['accepted'] = bool(accepted and report['F32_proposal_finite'] and report['offline_agreement_passed'])
    return update, installed, report
