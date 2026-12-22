"""No-label constructor parity and corrupt-geometry rejection checks.

This script opens only source files, TABLES.json and frozen_tables.npz.  It
generates its own deterministic inputs and parameters; no train, validation,
holdout, fitted head, target, or evaluation result is opened.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ArrayArchive:
    def __init__(self, arrays):
        self.arrays = arrays
        self.files = list(arrays)

    def __getitem__(self, key):
        return self.arrays[key]


def verify(repo, output):
    began = time.perf_counter()
    path = repo / 'qualification/hcsn_continuation_20261207/evaluate_raw_norm.py'
    spec = importlib.util.spec_from_file_location('raw_norm_frozen_evaluator', path)
    evaluator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = evaluator
    spec.loader.exec_module(evaluator)
    table_path = path.parent / 'frozen_tables.npz'
    manifest_path = path.parent / 'TABLES.json'
    manifest = json.loads(manifest_path.read_text())
    if sha(table_path) != manifest['sha256']:
        raise AssertionError('frozen table archive seal mismatch')

    # All arithmetic inputs are deterministic and independent of task labels.
    params = {
        'input': (4 * np.sin(np.arange(40).reshape(8, 5) * .37)).astype(np.float32),
        'bias': np.linspace(-12, 12, 8, dtype=np.float32),
        'recurrent': (.15 * np.cos(np.arange(192).reshape(8, 24) * .19)).astype(np.float32),
    }
    x = np.sin(np.arange(3 * 24 * 5).reshape(3, 24, 5) * .17).astype(np.float32)
    rows, rejection_rows = [], []
    arrays = np.load(table_path, allow_pickle=False)
    setup_original, setup_frozen, forward_both = 0., 0., 0.
    for arm in evaluator.ARMS:
        for dt in evaluator.DT:
            t = time.perf_counter()
            original = evaluator.PhysicalNetwork(arm, dt)
            setup_original += time.perf_counter() - t
            # Calling the original initializer would fail under this patch.
            with patch.object(evaluator.PhysicalNetwork, '__init__',
                              side_effect=AssertionError('geometry reconstruction is forbidden')):
                t = time.perf_counter()
                frozen = evaluator.model_for(arm, dt, arrays, manifest)
                setup_frozen += time.perf_counter() - t
            assert original.table_digest() == frozen.table_digest() == manifest['tables'][f'{arm}:{dt}']
            for name in ('arm', 'dt', 'dtype', 't', 'delay', 'state_size'):
                assert getattr(original, name) == getattr(frozen, name), name
            assert np.array_equal(original.initial(3), frozen.initial(3))
            drive = np.linspace(-29., 29., 24, dtype=np.float32).reshape(3, 8)
            old_state, old_event = original.step(original.initial(3), drive)
            new_state, new_event = frozen.step(frozen.initial(3), drive)
            assert np.array_equal(old_state, new_state)
            assert np.array_equal(old_event, new_event)
            t = time.perf_counter()
            reference = original.forward(params, x)
            actual = frozen.forward(params, x)
            forward_both += time.perf_counter() - t
            for name in reference:
                if isinstance(reference[name], np.ndarray):
                    assert reference[name].dtype == actual[name].dtype
                    assert np.array_equal(reference[name], actual[name]), (arm, dt, name)
                else:
                    assert reference[name] == actual[name], (arm, dt, name)
            rows.append({'arm': arm, 'dt': dt, 'table_digest': frozen.table_digest(),
                         'features_bitwise_equal': True, 'final_state_bitwise_equal': True,
                         'all_diagnostics_equal': True, 'initializer_bypassed': True,
                         'state_shape': list(actual['final_state'].shape),
                         'features_sha256': hashlib.sha256(actual['features'].tobytes()).hexdigest()})

    def must_reject(name, archive, arm='hcsn', dt=.025):
        try:
            evaluator.model_for(arm, dt, archive, manifest)
        except (ValueError, AssertionError) as error:
            rejection_rows.append({'case': name, 'rejected': True,
                                   'exception': type(error).__name__, 'message': str(error)})
        else:
            raise AssertionError('accepted invalid geometry: ' + name)

    # Geometry schema and integrity checks are exercised with isolated copies.
    local = {key: arrays[key] for key in arrays.files if key.startswith('hcsn:0.025__')}
    feature_key = 'hcsn:0.025__attr__features'
    modified = dict(local)
    modified.pop(feature_key)
    must_reject('missing_features', ArrayArchive(modified))
    modified = dict(local)
    modified[feature_key] = modified[feature_key].astype(np.float64)
    must_reject('wrong_precision', ArrayArchive(modified))
    modified = dict(local)
    modified[feature_key] = modified[feature_key][:-1]
    must_reject('wrong_state_geometry', ArrayArchive(modified))
    modified = dict(local)
    modified[feature_key] = modified[feature_key].copy()
    modified[feature_key][0, 0] = np.nextafter(modified[feature_key][0, 0], np.float32(np.inf))
    must_reject('changed_value_digest', ArrayArchive(modified))
    modified = dict(local)
    modified['hcsn:0.025__attr__unregistered'] = np.zeros((), dtype=np.float32)
    must_reject('unknown_attribute', ArrayArchive(modified))
    must_reject('unknown_arm', arrays, arm='not_an_arm')
    must_reject('nonintegral_refractory_queue', arrays, dt=.02)
    must_reject('invalid_time_step', arrays, dt=0.)

    result = {
        'pass': True, 'read_scope': 'source, frozen geometry and geometry manifest only',
        'labels_or_evaluation_opened': False,
        'constructors_checked': len(rows), 'rejection_checks': len(rejection_rows),
        'rows': rows, 'invalid_geometry_checks': rejection_rows,
        'source_sha256': {'evaluate_raw_norm.py': sha(path),
                          'operators.py': sha(evaluator.PRIOR / 'operators.py'),
                          'verify_frozen_geometry.py': sha(Path(__file__))},
        'table_archive_sha256': sha(table_path), 'table_manifest_sha256': sha(manifest_path),
        'input_sha256': hashlib.sha256(x.tobytes()).hexdigest(),
        'parameter_sha256': {name: hashlib.sha256(value.tobytes()).hexdigest()
                             for name, value in params.items()},
        'timing_seconds': {'original_constructor_total': setup_original,
                           'frozen_constructor_total': setup_frozen,
                           'both_forward_calls_total': forward_both,
                           'total': time.perf_counter() - began},
        'timing_scope': 'single local no-label check, not a benchmark or accuracy evaluation',
    }
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({key: result[key] for key in ('pass', 'constructors_checked',
                     'rejection_checks', 'labels_or_evaluation_opened', 'timing_seconds')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path,
                        default=Path('/workspace/scratch/37ba4b5281ae/hcsn-research'))
    parser.add_argument('--output', type=Path,
                        default=Path(__file__).with_name('FROZEN_GEOMETRY_VERIFICATION.json'))
    args = parser.parse_args()
    verify(args.repo, args.output)
