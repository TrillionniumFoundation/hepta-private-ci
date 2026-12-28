#!/usr/bin/env python3
"""Read-only installation bounds using sealed training data; no model or CE oracle."""
import argparse
import datetime
import hashlib
import json
import math
import os
import pathlib
import resource
import sys
import time
import traceback

SELECTION_SHA = 'b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8'
TRAINING_SHA = '72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774'
AUDIT_SHA = 'd76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3'
CACHE_SHA = 'ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4'

def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def array_sha(value):
    # Frozen runtime byte rule, Git blob 23c6136369b1b21f344baf87ea05fa8e56b48a62.
    import numpy as np
    value = np.ascontiguousarray(value)
    h = hashlib.sha256(str(value.dtype).encode() + b':' + repr(value.shape).encode() + b'\n')
    h.update(value.tobytes())
    return h.hexdigest()

def json_new(path, value):
    with open(path, 'x', encoding='utf-8') as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(pathlib.Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def safe_child(root, name):
    require(isinstance(name, str) and pathlib.PurePath(name).name == name,
            'candidate artifact must be a single filename')
    path = pathlib.Path(root) / name
    require(not path.is_symlink() and path.is_file(), 'artifact unavailable or symlink: ' + str(path))
    return path

def perturbation_bound(h, p, error, gradient_norm, regularizer, beta):
    import numpy as np
    require(regularizer > 0 and beta >= 0 and gradient_norm >= 0, 'invalid bound constants')
    require(h.ndim == p.ndim == error.ndim == 2 and h.shape[1] == p.shape[1] == error.shape[0],
            'incompatible bound arrays')
    require(len(h) > 0 and len(p) > 0, 'empty cached row group')
    require(all(np.isfinite(v).all() for v in (h, p, error)), 'nonfinite bound arrays')
    he, pe = h @ error, p @ error
    enorm2 = float(np.sum(error * error))
    linear = float(gradient_norm) * math.sqrt(enorm2)
    protection = float(beta) * float(np.sum(pe * pe)) / (2 * len(p))
    ridge = float(regularizer) * enorm2 / 2
    ce_curvature = float(np.sum(he * he)) / (4 * len(h))
    ideal_gap = float(gradient_norm) ** 2 / (2 * float(regularizer))
    displacement_bound = linear + protection + ridge + ce_curvature
    result = {'installation_error_frobenius': math.sqrt(enorm2),
              'ideal_strong_convexity_gap_bound': ideal_gap,
              'gradient_displacement_term': linear, 'protection_curvature_term': protection,
              'ridge_curvature_term': ridge, 'full_vocabulary_ce_curvature_term': ce_curvature,
              'objective_increase_upper_bound': displacement_bound,
              'installed_global_gap_upper_bound': ideal_gap + displacement_bound}
    for role, logits_delta in [('training', he), ('protection', pe)]:
        squared = np.sum(logits_delta * logits_delta, axis=1)
        result[role + '_maximum_fixed_hidden_nll_change_bound'] = float(np.sqrt(2 * squared).max())
        result[role + '_mean_fixed_hidden_nll_change_bound'] = float(np.sqrt(2 * squared).mean())
        result[role + '_maximum_either_direction_kl_bound'] = float(squared.max() / 4)
    require(all(math.isfinite(x) for x in result.values()), 'nonfinite bound result')
    return result

def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('original-selection', 'training-seal', 'training-audit', 'training-cache',
                 'calibration-selection', 'calibration-selection-sha256', 'out'):
        parser.add_argument('--' + flag, required=True)
    return parser.parse_args()

def run(args, started):
    import numpy as np
    pins = {}
    def pin(path, expected):
        path = pathlib.Path(path)
        require(sha(path) == expected, 'input SHA mismatch: ' + str(path))
        pins[str(path)] = expected
        return path
    old_path = pin(args.original_selection, SELECTION_SHA)
    training_path = pin(args.training_seal, TRAINING_SHA)
    audit_path = pin(args.training_audit, AUDIT_SHA)
    cache_path = pin(args.training_cache, CACHE_SHA)
    calibration_path = pin(args.calibration_selection, args.calibration_selection_sha256)
    old, training, audit, calibration = [json.loads(p.read_text()) for p in
                                         (old_path, training_path, audit_path, calibration_path)]
    require(old['training_observations_sha256'] == training['training_observations_sha256'] == CACHE_SHA,
            'training cache lineage differs')
    require(training['original_selection_sha256'] == SELECTION_SHA, 'original selection lineage differs')
    require(audit['passed'] is True and audit['training_seal_sha256'] == TRAINING_SHA
            and audit['candidate_count'] == 9, 'independent training audit not passed')
    require(calibration['original_selection_sha256'] == SELECTION_SHA
            and calibration['newton_training_sha256'] == TRAINING_SHA
            and calibration['newton_training_independent_audit_sha256'] == AUDIT_SHA,
            'new calibration lineage differs')
    require(calibration['final_test_loaded_in_this_calibration_process'] is False, 'unexpected calibration phase')
    with np.load(cache_path, allow_pickle=False) as data:
        h, p, classes = (data[k].copy() for k in ('hidden', 'protected_hidden', 'classes'))
    h, p = h.astype(np.float64), p.astype(np.float64)
    require(h.shape == (2048, 128) and p.shape == (256, 128) and classes.shape == (846,),
            'original training dimensions differ')
    require(np.array_equal(classes, old['classes']), 'original writable classes differ')
    def index(rows):
        result = {r['id']: r for r in rows}
        require(len(result) == len(rows) == 9, 'candidate set must contain nine unique records')
        return result
    trained, audited, installed = (index(obj[key]) for obj, key in
                                   ((training, 'records'), (audit, 'candidate_checks'), (calibration, 'records')))
    require(set(trained) == set(audited) == set(installed), 'candidate IDs differ')
    rows, unavailable = [], []
    for key in sorted(trained):
        t, a, c = trained[key], audited[key], installed[key]
        require(c['training_record_preserved'] == t, 'calibration training record changed: ' + key)
        require(a['npz_sha256'] == t['artifact']['sha256'], 'audit artifact binding differs: ' + key)
        source = pin(safe_child(training_path.parent, t['artifact']['file']), t['artifact']['sha256'])
        with np.load(source, allow_pickle=False) as data:
            require(set(data.files) == {'delta', 'classes'}, 'training artifact schema differs')
            ideal, original_classes = data['delta'].copy(), data['classes'].copy()
        require(ideal.shape == (128, 846) and ideal.dtype == np.float64 and np.isfinite(ideal).all(),
                'training ideal update invalid')
        require(np.array_equal(original_classes, classes), 'training artifact class union differs')
        if not all(k in c for k in ('artifact', 'installation', 'installed_diagnostics')):
            unavailable.append({'id': key, 'reason': 'no complete installed artifact and diagnostic',
                                'recorded_failure': c.get('failure')})
            continue
        destination = pin(safe_child(calibration_path.parent, c['artifact']['file']), c['artifact']['sha256'])
        with np.load(destination, allow_pickle=False) as data:
            require(set(data.files) == {'delta', 'installed_delta', 'classes'}, 'calibration artifact schema differs')
            delta, physical, new_classes = (data[k].copy() for k in ('delta', 'installed_delta', 'classes'))
        require(delta.dtype == ideal.dtype and delta.shape == ideal.shape and np.array_equal(delta, ideal),
                'calibration ideal delta differs from audited training NPZ')
        require(np.array_equal(new_classes, original_classes), 'calibration class union differs from training NPZ')
        require(physical.shape == ideal.shape and physical.dtype == np.float64 and np.isfinite(physical).all(),
                'physical delta schema differs')
        require(array_sha(physical) == c['installation']['installed_delta_sha256'],
                'physical delta array SHA differs from actual installation readback')
        diagnostic = a['independent_original_objectives']
        gradient = float(diagnostic['gradient_B_frobenius'])
        lam, beta = float(diagnostic['lambda']), float(t['beta'])
        require(beta == float(c['beta']) and t['rho'] == c['rho'], 'candidate regularization differs')
        bound = perturbation_bound(h, p, physical - ideal, gradient, lam, beta)
        j0, j1 = float(diagnostic['JB']), float(c['installed_diagnostics']['JB'])
        require(math.isfinite(j0) and math.isfinite(j1), 'nonfinite recorded objectives')
        tolerance = 1e-10 * max(1., abs(j0), abs(j1))
        increase = j1 - j0
        rows.append({'id': key, 'training_npz_sha256': t['artifact']['sha256'],
                     'calibration_npz_sha256': c['artifact']['sha256'],
                     'ideal_delta_exactly_equal_to_audited_training_array': True,
                     'installed_delta_array_sha256': array_sha(physical),
                     'independently_recorded_ideal_gradient_norm': gradient,
                     'lambda': lam, 'beta': beta, 'ideal_JB': j0, 'installed_JB': j1,
                     'recorded_objective_increase': increase, **bound,
                     'numerical_consistency_tolerance': tolerance,
                     'recorded_increase_within_taylor_bound': increase <= bound['objective_increase_upper_bound'] + tolerance,
                     'recorded_increase_nonnegative_up_to_ideal_gap': increase >= -bound['ideal_strong_convexity_gap_bound'] - tolerance,
                     'eligible_preserved': c['eligible']})
    for path, expected in pins.items():
        require(sha(path) == expected, 'input changed during diagnostics: ' + path)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {'schema': 'pft.newton-v2.fp32-installation-bound.v1',
            'complete': True, 'input_pins_sha256': pins, 'records': rows, 'unavailable': unavailable,
            'all_nine_installations_available': len(rows) == 9 and not unavailable,
            'all_available_numeric_taylor_checks_pass': bool(rows) and all(
                r['recorded_increase_within_taylor_bound'] and r['recorded_increase_nonnegative_up_to_ideal_gap'] for r in rows),
            'selection_preserved': calibration['chosen'], 'selection_or_thresholds_changed': False,
            'new_model_loads': 0, 'new_model_forwards': 0, 'new_ce_objective_or_gradient_calls': 0,
            'final_test_data_read': False, 'cached_matrix_multiplications': 2 * len(rows),
            'scope': 'FP64 diagnostic of a real-arithmetic bound with fixed cached hidden states; excludes future FP32 forward-rounding error.',
            'wall_seconds_before_output_serialization': time.perf_counter() - started,
            'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
            'maximum_rss_kib': usage.ru_maxrss, 'numpy_version': np.__version__, 'python_version': sys.version,
            'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}

if __name__ == '__main__':
    start = time.perf_counter()
    args = arguments()
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    json_new(out / 'FP32_BOUND_STARTED.json', {'source_sha256': sha(__file__),
             'calibration_selection_sha256': args.calibration_selection_sha256,
             'no_new_model_or_ce_calls': True, 'created_before_input_reads': True})
    try:
        result = run(args, start)
        json_new(out / 'FP32_INSTALLATION_BOUND_RESULTS.json', result)
        print(json.dumps({'complete': True, 'sha256': sha(out / 'FP32_INSTALLATION_BOUND_RESULTS.json'),
                          'available': len(result['records']), 'unavailable': len(result['unavailable'])}), flush=True)
    except BaseException as error:
        json_new(out / 'FP32_BOUND_FAILED.json', {'complete': False, 'error': repr(error),
                 'traceback': traceback.format_exc(), 'wall_seconds_until_failure': time.perf_counter() - start})
        raise
