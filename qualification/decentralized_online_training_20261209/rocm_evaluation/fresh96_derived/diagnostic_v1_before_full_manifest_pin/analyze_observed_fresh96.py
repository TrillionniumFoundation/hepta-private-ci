#!/usr/bin/env python3
"""Read-only diagnostics of the already observed single-attempt semantic panel.

No parent/model/native calls, no fitting, no changes to candidates or thresholds.
The derived 96 hidden/shift rows are bound to the original scientific run. Full
archive custody is a separate requirement; this analysis does not assert it.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np

ARMS = ['pure_KL', 'minnorm_numeric', 'minnorm_95_pureKL_05', 'margin_preservation']
LOCK_SHA = '875ef8232f19ace9e5bd7e02289f2c0592b504cf565b73cd1dfbc42980cea580'
DERIVED_SHA = '96ab5cf70b93bd6967ffa08e9cdfdabc93e011e896934244dfc3431de08ffdb2'
OLD_ARRAY_SHA = '024a378b385ff5a213e7e6600fb8914acbc7f0ebffb15c97265fdf345f2d104e'
REPORT_SHA = 'f811ba554403b03b89c0f4ff23cb2fac4f5d6aea227fc8cb4d1fb53f20e3c87a'
MANIFEST_SHA = 'e9bd85e7'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stats(x):
    x = np.asarray(x, dtype=np.float64)
    need(x.size > 0 and np.isfinite(x).all(), 'Finite nonempty descriptive statistic')
    return {'count': int(x.size), 'min': float(x.min()), 'q25': float(np.quantile(x, .25)),
            'median': float(np.median(x)), 'mean': float(x.mean()),
            'q75': float(np.quantile(x, .75)), 'max': float(x.max())}


def unit(h):
    h = np.asarray(h, dtype=np.float64)
    scale = np.max(np.abs(h), axis=1, keepdims=True)
    need(np.all(scale > 0), 'Nonzero saved hidden vectors')
    h = h / scale
    return h / np.linalg.norm(h, axis=1, keepdims=True)


def encode_from_unit(h, projection):
    projected = np.einsum('nd,bdk->nbk', h, projection)
    return np.rint(100 / (1 + np.exp(-np.clip(projected, -40, 40)))).clip(0, 100).astype(np.uint8)


def analyze(root):
    began = time.perf_counter()
    package = root / 'semantic_frozen_v2_from_attempt003/package'
    fresh_root = root / 'fresh96_derived/collected'
    paths = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        digest = sha(raw)
        if expected is not None:
            need(digest == expected, 'Exact input: ' + str(path))
        paths[str(path.relative_to(root))] = {'bytes': len(raw), 'sha256': digest}
        return raw

    lock = json.loads(read(package / 'EXECUTION_LOCK.json', LOCK_SHA))
    manifest = json.loads(read(fresh_root / 'DERIVED_MANIFEST.json'))
    need(paths['fresh96_derived/collected/DERIVED_MANIFEST.json']['sha256'].startswith(MANIFEST_SHA),
         'Previously observed manifest prefix; each full array and every row is also checked')
    need(manifest['original_science_job_id'] == '1a25aa35996-e37d-22b90'
         and manifest['original_evaluation_sha256'] == REPORT_SHA
         and manifest['arms'] == ARMS and manifest['holdout_already_observed'] is True,
         'Original observed 80-case attempt, not a new holdout')
    read(fresh_root / 'FRESH96_DERIVED.npz', DERIVED_SHA)
    report = json.loads(read(root / 'semantic_once001_collected/EVALUATION_RESULT.json', REPORT_SHA))
    read(root / 'attempt003_collected/science/TRAINING_PORTABILITY_ARRAYS.npz', OLD_ARRAY_SHA)
    config_name = lock['roles']['config']
    read(package / config_name, lock['files'][config_name]['sha256'])
    train_name = lock['roles']['training']
    read(package / train_name, lock['files'][train_name]['sha256'])
    with np.load(fresh_root / 'FRESH96_DERIVED.npz', allow_pickle=False) as z:
        fresh = {k: z[k].copy() for k in z.files}
    need(set(fresh) == set(manifest['arrays']), 'Exact array inventory')
    for key, value in fresh.items():
        pin = manifest['arrays'][key]
        need(list(value.shape) == pin['shape'] and value.dtype.str == pin['dtype']
             and sha(np.ascontiguousarray(value).tobytes()) == pin['c_bytes_sha256'],
             'Exact derived array C bytes: ' + key)
    with np.load(root / 'attempt003_collected/science/TRAINING_PORTABILITY_ARRAYS.npz', allow_pickle=False) as z:
        old_h, old_points, old_s = z['new_hidden'].copy(), z['new_points'].copy(), z['new_shifts'].copy()
        old_features = z['new_features'].copy()
    with np.load(package / config_name, allow_pickle=False) as z:
        projection = z['projection'].copy()
    with np.load(package / train_name, allow_pickle=False) as z:
        singleton_ids = z['singleton_ids'].copy()
        scales = z['feature_scales'].copy()
    need(old_h.shape == (176, 512) and old_s.shape == (176, 4, 10)
         and old_features.shape == (176, 144), 'Original 176 replay shapes')
    need(fresh['hidden'].shape == (96, 512) and fresh['group_shifts'].shape == (96, 4, 10), '96 saved rows')
    old_unit, fresh_unit = unit(old_h), unit(fresh['hidden'])
    need(np.array_equal(encode_from_unit(old_unit, projection), old_points), 'Independent encoding matches all original 176 point arrays')
    new_points = encode_from_unit(fresh_unit, projection)
    # Direct differences avoid cancellation of almost equal normalized rows.
    distance = np.sqrt(np.sum((fresh_unit[:, None] - old_unit[None, :]) ** 2, axis=2))
    nearest = distance.argmin(axis=1)
    point_l1 = np.abs(new_points[:, None].astype(np.int64) - old_points[None].astype(np.int64)).sum(axis=(2, 3))
    point_nearest = point_l1.argmin(axis=1)
    need(len(manifest['rows']) == 96, 'Complete row mapping')
    keys = [value.decode('ascii') for value in fresh['context_keys']]
    need(len(set(keys)) == 96, '96 distinct cached contexts, not claimed independent examples')
    rows = []
    panel_summaries = {}
    ranges = np.ptp(fresh['group_shifts'], axis=2)
    for index, row in enumerate(manifest['rows']):
        need(row['derived_row'] == index and row['context_key'] == keys[index]
             and row['parent_argmax'] == int(fresh['parent_argmax'][index])
             and sha(fresh['hidden'][index].tobytes()) == row['hidden_f32_c_bytes_sha256']
             and sha(fresh['group_shifts'][index].tobytes()) == row['four_arm_shifts_f64_c_bytes_sha256'],
             'Row identity and source C bytes')
        need(report['panels'][row['panel']]['parent_context_keys'][row['panel_row']] == keys[index],
             'Original report panel order')
        out = {'derived_row': index, 'panel': row['panel'], 'panel_row': row['panel_row'],
               'context_key': keys[index], 'nearest_old_hidden_row': int(nearest[index]),
               'nearest_old_unit_hidden_l2': float(distance[index, nearest[index]]),
               'nearest_old_point_row': int(point_nearest[index]),
               'nearest_old_48_coordinate_uint8_l1': int(point_l1[index, point_nearest[index]]),
               'parent_argmax': int(fresh['parent_argmax'][index]), 'arms': {}}
        for a, arm in enumerate(ARMS):
            delta = fresh['group_shifts'][index, a]
            # Singleton-vs-other contrasts remove the irrelevant additive gauge.
            contrast = delta[:9] - delta[9]
            diff = contrast - (old_s[:, a, :9] - old_s[:, a, 9:10])
            positive = distance[index] > 0
            ratios = np.max(np.abs(diff[positive]), axis=1) / distance[index, positive]
            j = int(np.flatnonzero(positive)[ratios.argmax()])
            out['arms'][arm] = {
                'shift_range_nats': float(ranges[index, a]),
                'singleton_vs_other_shift_nats': contrast.tolist(),
                'hoeffding_KL_upper_bound_nats': float(ranges[index, a] ** 2 / 8),
                'eta_for_distribution_free_KL_0_001_sufficient_bound':
                    float(min(1.0, np.sqrt(.008) / ranges[index, a])) if ranges[index, a] else 1.0,
                'empirical_lower_bound_on_global_unit_hidden_lipschitz': float(ratios.max()),
                'lower_bound_witness_old_row': j,
                'lower_bound_is_numerical_diagnostic_not_certified_upper_bound': True}
        rows.append(out)
    old_segments = {'target_prefixes_64': slice(0, 64), 'original_and_neighbor_guards_48': slice(64, 112),
                    'neutral_calibration_64': slice(112, 176)}
    old_summary = {name: {arm: stats(np.ptp(old_s[index, a], axis=1)) for a, arm in enumerate(ARMS)}
                   for name, index in old_segments.items()}
    for panel in manifest['panels']:
        indices = [i for i, row in enumerate(rows) if row['panel'] == panel]
        panel_summaries[panel] = {
            'contexts': len(indices),
            'unit_hidden_nearest_old_l2': stats(distance[indices, nearest[indices]]),
            'quantized_point_nearest_old_l1': stats(point_l1[indices, point_nearest[indices]]),
            'exact_old_48_coordinate_point_collisions': int(np.count_nonzero(np.min(point_l1[indices], axis=1) == 0)),
            'arms': {arm: {
                'shift_range_nats': stats(ranges[indices, a]),
                'eta_for_distribution_free_KL_0_001_sufficient_bound': stats([rows[i]['arms'][arm]['eta_for_distribution_free_KL_0_001_sufficient_bound'] for i in indices]),
                'reported_original_mean_KL_not_recomputed_from_full_logits_here': report['panels'][panel]['arms'][arm]['mean_kl'],
                'reported_original_argmax_agreement_count': report['panels'][panel]['arms'][arm]['argmax_agreement_count']}
                for a, arm in enumerate(ARMS)}}
    coefficients = {}
    for a, arm in enumerate(ARMS):
        candidate_path = package / lock['candidates'][arm]['path']
        candidate = json.loads(read(candidate_path, lock['candidates'][arm]['sha256']))
        weights = []
        for index, stage in enumerate(candidate['stages']):
            need(stage['directory'] == 'stage_' + str(index), 'Fixed six-stage order')
            path = candidate_path.parent / stage['directory'] / 'FP64_SOLUTION.npz'
            rel = str(path.relative_to(package))
            read(path, lock['files'][rel]['sha256'])
            with np.load(path, allow_pickle=False) as z:
                w, s, raw = z['standardized_coefficients'], z['feature_scales'], z['raw_readout_coefficients']
                need(np.array_equal(s, scales) and np.array_equal(w / s[:, None], raw), 'Original coefficients and scales')
                weights.append(raw.copy())
        need(len(weights) == 6, 'Six fixed stages')
        total = np.sum(weights, axis=0)
        contrast = total[:, :9] - total[:, 9:10]
        approximate = old_features @ total
        coefficients[arm] = {
            'raw_aggregate_coefficient_frobenius_norm': float(np.linalg.norm(total)),
            'raw_aggregate_singleton_vs_other_coefficient_frobenius_norm': float(np.linalg.norm(contrast)),
            'sum_stage_raw_coefficient_frobenius_norms': float(sum(np.linalg.norm(w) for w in weights)),
            'FP64_feature_matmul_vs_observed_FP32_native_max_abs_difference': float(np.max(np.abs(approximate - old_s[:, a]))),
            'FP64_matmul_is_not_a_native_reexecution': True}
    # Source/cache immutability is checked after every analysis calculation.
    for name, pin in paths.items():
        raw = (root / name).read_bytes()
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'Original input unchanged: ' + name)
    return {'schema': 'hepta-observed-fresh96-diagnostics-v1',
            'source_sha256': sha(Path(__file__).read_bytes()), 'source_files': paths,
            'original_science_job_id': manifest['original_science_job_id'],
            'exact_derived_array_and_row_checks_passed': True,
            'all_original_176_point_encodings_reproduced': True,
            'panels': panel_summaries, 'original_176_shift_ranges': old_summary,
            'coefficient_diagnostics': coefficients, 'rows': rows,
            'new_parent_forwards': 0, 'new_native_calls': 0, 'new_optimization_calls': 0,
            'candidates_or_gates_changed': False, 'new_independent_samples': 0,
            'already_observed_panel_used_for_development_diagnosis': True,
            'global_lipschitz_upper_bound_or_unique_failure_cause_proved': False,
            'full_original_archive_custody_claimed': False,
            'clipped_candidate_constructed_or_evaluated': False,
            'KL_radius_0_001_is_existing_original_retention_threshold': True,
            'hoeffding_bound_scope': 'For arbitrary p and p_delta proportional to p*exp(delta), KL(p||p_delta)<=range(delta)^2/8 in exact real arithmetic; sufficient and potentially conservative, not a numerically rounded production guarantee.',
            'elapsed_seconds': time.perf_counter() - began}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    result = analyze(a.root.resolve())
    with a.out.open('x') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({'panels': result['panels'], 'coefficient_diagnostics': result['coefficient_diagnostics'],
                      'original_176_shift_ranges': result['original_176_shift_ranges'],
                      'elapsed_seconds': result['elapsed_seconds']}, indent=2))


if __name__ == '__main__':
    main()
