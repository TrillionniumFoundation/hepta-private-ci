#!/usr/bin/env python3
"""Readback/parity only: no native/model/law/solver/CE calls."""
import csv
import hashlib
import json
import pathlib
import sys
import time
import numpy as np

BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / 'execution-v1' / 'native'
ORIGINAL = BASE / 'inputs/original/direct_search/round_00'
OLD_NPZ = BASE.parent / 'upper32-residual-propagation-v1/execution-v1/trajectories/round_00.npz'
FEATURE_ATOL, LOGIT_ATOL, DESIGN_ATOL, DRIVE_ATOL, MASS_ATOL = 1e-12, 1e-10, 1e-12, 1e-10, 1e-12


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jread(path):
    return json.loads(path.read_text())


def csvread(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def jwrite(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def main():
    start = time.monotonic()
    checks, failures, arrays = [], [], []

    def check(name, okay, detail=None):
        row = dict(name=name, okay=bool(okay))
        if detail is not None:
            row['detail'] = detail
        checks.append(row)
        if not okay:
            failures.append(row)

    def close(name, actual, expected, atol):
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        if a.shape != b.shape:
            check(name, False, dict(actual_shape=list(a.shape), expected_shape=list(b.shape)))
            return
        finite = bool(np.all(np.isfinite(a)) and np.all(np.isfinite(b)))
        maximum = float(np.max(np.abs(a-b))) if finite and a.size else None
        bit_equal = int(np.sum(a.view(np.uint64) == b.view(np.uint64))) if finite else 0
        check(name, finite and (maximum is None or maximum <= atol),
              dict(atol=atol, rtol=0, max_abs=maximum, elements=int(a.size), bit_equal_elements=bit_equal))

    native = jread(OUT / 'NATIVE_RESULT.json')
    check('native_status', native['status'] == 'observed_unqualified_pending_independent_parity', native)
    expected_counts = dict(baseline_forward_attempts=32, baseline_forward_completed=32,
        candidate_forward_attempts=256, candidate_forward_completed=256, completed_body_trace_steps=23040,
        explicit_initial_state_attempts=9, explicit_initial_state_completed=9,
        forced_example_attempts=32, forced_example_completed=32, forced_phase_attempts=10240,
        forced_phase_completed=10240, forced_law_attempts=2560, forced_law_completed=2560,
        collocation_rows=10240, lower_bit_comparisons=5870592, lower_bit_mismatches=0, lower_override_files=0, completed_examples=32,
        body_vjp=0, body_jvp=0, target_solves=0, regression_solves=0, training_updates=0,
        ce_evaluations=0, development_examples=0)
    for key, expected in expected_counts.items():
        check('counter:' + key, native.get(key) == expected, dict(actual=native.get(key), expected=expected))

    def array(name, shape):
        p = OUT / name
        x = np.fromfile(p, dtype='<f8')
        check('length:' + name, x.size == int(np.prod(shape)), dict(elements=int(x.size), shape=list(shape)))
        if x.size != int(np.prod(shape)):
            raise ValueError('incomplete native array ' + name)
        x = x.reshape(shape)
        check('finite:' + name, np.all(np.isfinite(x)))
        arrays.append(dict(path=name, bytes=p.stat().st_size, sha256=sha(p), dtype='<f8', shape=list(shape)))
        return x

    names = ['common-lower', 'baseline-upper', 'reference-upper'] + [f'candidate-{i:02}-upper' for i in range(8)]
    states, steps, masses = {}, {}, {}
    for name in names:
        s = array(name + '-state.f64le', (32, 81, 4, 56))
        t = array(name + '-step.f64le', (32, 80, 4, 6))
        states[name], steps[name] = s, t
        active_mass = np.sum(s[..., 1:41], axis=-1)
        age_mass = np.sum(s[..., 41:49], axis=-1)
        close('active_mass:' + name, s[..., 50], active_mass, MASS_ATOL)
        close('age_mass:' + name, s[..., 51], age_mass, MASS_ATOL)
        close('age0:' + name, s[..., 52], s[..., 41], 0)
        close('total_mass:' + name, s[..., 53], active_mass + age_mass + s[..., 49], MASS_ATOL)
        close('mass_error:' + name, s[..., 54], s[..., 53] - 1, 0)
        close('minimum:' + name, s[..., 55], np.min(s[..., 1:50], axis=-1), 0)
        close('boundary_velocity:' + name, s[:, 1:, :, 0], s[:, :-1, :, 0] + .0125 * t[..., 1], 1e-14)
        check('nonnegative:' + name, np.min(s[..., 1:49]) >= 0, dict(minimum=float(np.min(s[..., 1:49]))))
        check('escape_zero:' + name, np.max(np.abs(s[..., 49])) == 0)
        check('mass_window:' + name, np.max(np.abs(s[..., 54])) <= 1e-9)
        check('boundary_domain:' + name, np.all((s[..., 0] >= -.45 - 2e-14) & (s[..., 0] <= -.05 + 2e-14)))
        masses[name] = dict(minimum_probability=float(np.min(s[..., 1:49])),
            max_abs_mass_error=float(np.max(np.abs(s[..., 54]))),
            active_mass_min=float(np.min(s[..., 50])), active_mass_max=float(np.max(s[..., 50])),
            age0_min=float(np.min(s[..., 52])), age0_max=float(np.max(s[..., 52])))
    for name in names[2:]:
        close('common_initial:' + name, states[name][:, 0, :, :50], states['baseline-upper'][:, 0, :, :50], 0)

    free = csvread(OUT / 'free_features.csv')
    forced = csvread(OUT / 'reference_features.csv')
    lower = csvread(OUT / 'lower_parity.csv')
    check('free_rows', len(free) == 288)
    check('reference_rows', len(forced) == 32)
    check('lower_rows', len(lower) == 288)
    check('lower_full_shape_each', all(int(x['checked']) == 20384 for x in lower))
    check('lower_check_total', sum(int(x['checked']) for x in lower) == native['lower_bit_comparisons'])
    check('lower_bitwise_all', all(int(x['mismatches']) == 0 and not x['override_prefix'] for x in lower))
    samples = jread(ORIGINAL / 'SAMPLES.json')
    feature_errors = []
    for candidate in [-1] + list(range(8)):
        actual = [x for x in free if int(x['candidate']) == candidate]
        path = ORIGINAL / ('BASELINE.csv' if candidate == -1 else f'candidate_{candidate}/PREDICTIONS.csv')
        expected = csvread(path)
        check(f'labels:{candidate}', [(int(x['sample']), int(x['label'])) for x in actual] ==
              [(x['sample'], x['label']) for x in samples] == [(int(x['sample']), int(x['label'])) for x in expected])
        features = np.array([[float(x[f'f{j}']) for j in range(8)] for x in actual])
        logits = np.array([[float(x[f'l{j}']) for j in range(10)] for x in actual])
        close(f'original_features:{candidate}', features,
              [[float(x[f'f{j}']) for j in range(8)] for x in expected], FEATURE_ATOL)
        close(f'original_logits:{candidate}', logits,
              [[float(x[f'l{j}']) for j in range(10)] for x in expected], LOGIT_ATOL)
        key = 'baseline-upper' if candidate == -1 else f'candidate-{candidate:02}-upper'
        # Binary64 readback only; native SPAN is HIGH-LOW, not an independent rounded constant.
        span = -.05 - (-.45)
        normalized = 2 * (states[key][:, 1:, :, 0] - (-.45)) / span - 1
        recovered = np.concatenate((np.mean(normalized, axis=1), normalized[:, -1, :]), axis=-1)
        close(f'population_trace_features:{candidate}', recovered, features, FEATURE_ATOL)
        if candidate >= 0:
            feature_errors.append(features)
    forced_features = np.array([[float(x[f'f{j}']) for j in range(8)] for x in forced])
    saved_forced = np.array([x['actual_features'] for x in jread(ORIGINAL / 'direct/COLLOCATION.json')['examples']])
    close('original_reference_features', forced_features, saved_forced, FEATURE_ATOL)
    normalized = 2 * (states['reference-upper'][:, 1:, :, 0] - (-.45)) / span - 1
    close('reference_trace_features', np.concatenate((np.mean(normalized, axis=1), normalized[:, -1, :]), axis=-1), forced_features, FEATURE_ATOL)
    replayed = array('replayed_collocation_rows.f64le', (32, 80, 4, 9))
    saved = np.fromfile(ORIGINAL / 'direct/COLLOCATION_ROWS.f64le', dtype='<f8').reshape(32, 80, 4, 9)
    close('original_forced_design', replayed[..., :8], saved[..., :8], DESIGN_ATOL)
    close('original_saved_forced_drive', replayed[..., 8], saved[..., 8], DRIVE_ATOL)
    close('reference_self', replayed[..., 1], 2 * (states['reference-upper'][:, :-1, :, 0] - (-.45)) / span - 1, DESIGN_ATOL)
    for i in range(4):
        expected = 2 * (states['common-lower'][:, :-1, i, 0] - (-.45)) / span - 1
        close(f'reference_lower:{i}', replayed[..., i + 2], np.repeat(expected[..., None], 4, axis=-1), DESIGN_ATOL)
    close('reference_call', replayed[..., 6], -steps['reference-upper'][..., 2], 0)
    close('reference_risk', replayed[..., 7], steps['reference-upper'][..., 3], 0)
    close('reference_drive', replayed[..., 8], steps['reference-upper'][..., 0], 0)
    with np.load(OLD_NPZ, allow_pickle=False) as old:
        check('old_candidate_order', np.array_equal(old['candidate_ids'], np.arange(8)))
        close('old_actual_feature_error', np.stack(feature_errors) - forced_features[None], old['actual_feature_error'], 2 * FEATURE_ATOL)
    progress = [json.loads(line) for line in (OUT / 'progress.jsonl').read_text().splitlines()]
    check('progress_pairs', len(progress) == 640 and all(progress[i]['phase'] == 'started' and
          progress[i + 1]['phase'] == 'complete' for i in range(0, len(progress), 2)))
    for row in jread(BASE / 'INPUT_MANIFEST.json')['files']:
        p = BASE / row['path']
        check('unchanged:' + row['path'], p.stat().st_size == row['bytes'] and sha(p) == row['sha256'])
    report = dict(schema='hepta.upper32.population-observation.round0.parity.v1',
        experiment_id=native['experiment_id'], status='parity_passed' if not failures else 'parity_failed',
        scope='New native observations of saved candidates. Binary64 parity, not recovery of absent original Colab population bytes, an interval proof, new confirmation data, or a training comparison.',
        checks=checks, failures=failures, check_count=len(checks), masses=masses, arrays=arrays,
        old_npz=dict(path=str(OLD_NPZ), bytes=OLD_NPZ.stat().st_size, sha256=sha(OLD_NPZ)),
        audit_model_calls=0, audit_law_calls=0, audit_ce_evaluations=0, wall_seconds=time.monotonic()-start)
    jwrite(BASE / 'execution-v1/OBSERVATION_PARITY.json', report)
    print(json.dumps(dict(status=report['status'], checks=len(checks), failures=len(failures), wall_seconds=report['wall_seconds'])))
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())
