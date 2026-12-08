"""Independent scalar optimum and read-only replay of the sealed calibration.

Uses a true-class-shifted CE implementation and SciPy bounded minimization;
does not import the producer's objective, derivatives, or bisection routine.
The existing independent NumPy feature implementation is shared explicitly.
"""

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import minimize_scalar

from replay_phase_numpy import features
from verify_postfit import independent_splits

ARMS = ('phase', 'leaky', 'surrogate_lif', 'transformer', 'mlp')
SEEDS = (812081, 812083, 812089)
FAMILIES = ('bp', 'mse')


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def same(actual, expected, name, atol=3e-10, rtol=3e-10):
    require(np.isfinite(actual).all() and np.isfinite(expected).all(), name+': nonfinite')
    require(np.allclose(actual, expected, atol=atol, rtol=rtol), name)


def statistics(logits, labels, scale):
    """Stable CE, gradient and curvature in true-class-relative coordinates."""
    relative = logits-logits[np.arange(len(labels)), labels][:, None]
    scaled = relative*scale
    maximum = np.max(scaled, axis=1)
    unnormalized = np.exp(scaled-maximum[:, None])
    total = unnormalized.sum(axis=1)
    probability = unnormalized/total[:, None]
    slope_by_row = (probability*relative).sum(axis=1)
    curvature_by_row = (probability*(relative-slope_by_row[:, None])**2).sum(axis=1)
    return (float(np.mean(maximum+np.log(total))), float(slope_by_row.mean()),
            float(curvature_by_row.mean()))


def verify(root, data):
    began = time.perf_counter()
    output = root/'calibration_results'
    original, postfit = root/'results', root/'postfit_results'
    source, seal, result = [read(output/name) for name in ('SOURCE_SEAL.json', 'CALIBRATION_SEAL.json', 'RESULT.json')]
    expected_source_paths = {'calibrate_heads.py', 'CALIBRATION_PROTOCOL.md', 'postfit_heads.py',
        'replay_phase_numpy.py', 'results/RESULT.json', 'results/selected_models.npz', 'results/test_predictions.npz',
        'postfit_results/CANDIDATES_SEAL.json', 'postfit_results/candidates.npz', 'postfit_results/RESULT.json',
        'postfit_results/predictions.npz'}
    require(set(source['files']) == expected_source_paths, 'complete source seal file matrix')
    for name, digest in source['files'].items():
        require(sha(root/name) == digest, 'source hash: '+name)
    require(source['dataset_sha256'] == sha(data) and source['test_seen_before_followup'], 'data/holdout semantics')
    require(seal['source_seal_sha256'] == sha(output/'SOURCE_SEAL.json'), 'source seal binding')
    require(seal['validation_logits_sha256'] == sha(output/'validation_logits.npz'), 'validation logits seal')
    require(result['calibration_seal_sha256'] == sha(output/'CALIBRATION_SEAL.json'), 'scales before test binding')
    require(result['predictions_sha256'] == sha(output/'test_predictions.npz'), 'test prediction hash')
    require(seal['all_30_scales_sealed_before_new_test_scores'], 'declared stage order')
    existing = {str(p.relative_to(root)): sha(p) for p in output.iterdir() if p.is_file()}
    existing.update(source['files'])
    chosen = read(postfit/'CANDIDATES_SEAL.json')
    old_edit = read(postfit/'RESULT.json')
    old_source = read(postfit/'SOURCE_SEAL.json')
    require(chosen['source_seal_sha256'] == sha(postfit/'SOURCE_SEAL.json'), 'prior source binding')
    require(chosen['candidates_sha256'] == sha(postfit/'candidates.npz'), 'prior candidates binding')
    require(old_source['models_sha256'] == sha(original/'selected_models.npz'), 'same old body identity')
    require(old_edit['candidate_seal_sha256'] == sha(postfit/'CANDIDATES_SEAL.json')
            and old_edit['predictions_sha256'] == sha(postfit/'predictions.npz'), 'prior prediction binding')
    metadata = read(original/'RESULT.json')
    _, valid, test = independent_splits(data, metadata)
    expected = {(arm, seed, family) for arm in ARMS for seed in SEEDS for family in FAMILIES}
    sealed = {(r['arm'], r['seed'], r['family']): r for r in seal['records']}
    final = {(r['arm'], r['seed'], r['family']): r for r in result['records']}
    require(len(seal['records']) == len(result['records']) == len(sealed) == len(final) == 30
            and set(sealed) == set(final) == expected, 'complete unique 30-scale matrix')
    choices = {(r['arm'], r['seed']): r for r in chosen['records']}
    prior_models = {(r['arm'], r['seed']): r for r in metadata['architecture_results']}
    prior_edits = {(r['arm'], r['seed']): r for r in old_edit['records']}
    rows = []
    max_validation_error = max_test_error = max_raw_mse_error = max_raw_cuda_error = 0.
    with np.load(original/'selected_models.npz', allow_pickle=False) as models, \
         np.load(postfit/'candidates.npz', allow_pickle=False) as candidates, \
         np.load(output/'validation_logits.npz', allow_pickle=False) as val, \
         np.load(output/'test_predictions.npz', allow_pickle=False) as predicted, \
         np.load(original/'test_predictions.npz', allow_pickle=False) as raw_cuda, \
         np.load(postfit/'predictions.npz', allow_pickle=False) as raw_mse:
        prediction_keys = {f's{seed}_{arm}_{family}' for arm, seed, family in expected}
        require(set(val.files) == prediction_keys|{'validation_target'} and set(predicted.files) == prediction_keys|{'target'},
                'complete logits file matrices')
        same(val['validation_target'], valid[1], 'validation labels', 0, 0)
        same(predicted['target'], test[1], 'test labels', 0, 0)
        same(raw_cuda['target'], test[1], 'old CUDA labels', 0, 0)
        same(raw_mse['target'], test[1], 'old MSE labels', 0, 0)
        for arm in ARMS:
            for seed in SEEDS:
                prefix = f's{seed}_{arm}'
                state = {k[len(prefix)+1:]: models[k].astype(np.float64) for k in models.files if k.startswith(prefix+'_')}
                vf, tf = features(valid[0], state, arm), features(test[0], state, arm)
                layer = '3' if arm == 'mlp' else 'head'
                index = choices[arm, seed]['candidate_index']
                weights = {'bp': (state[layer+'.weight'], state[layer+'.bias']),
                           'mse': (candidates[f'{prefix}_candidate{index}_weight'].astype(np.float64),
                                   candidates[f'{prefix}_candidate{index}_bias'].astype(np.float64))}
                for family in FAMILIES:
                    key, array_key = (arm, seed, family), prefix+'_'+family
                    row, final_row = sealed[key], final[key]
                    require(all(final_row.get(k) == v for k, v in row.items()), 'sealed scalar or metadata changed')
                    require(not any(k.startswith('test_') or k in ('raw_test_ce', 'calibrated_test_ce') for k in row),
                            'test metric present in pre-test scale seal')
                    weight, bias = weights[family]
                    vl, tl = vf@weight.T+bias, tf@weight.T+bias
                    same(vl, val[array_key], 'validation from frozen weights')
                    max_validation_error = max(max_validation_error, float(np.max(abs(vl-val[array_key]))))
                    if family == 'mse':
                        same(vl, candidates[f'{prefix}_candidate{index}_validation_logits'], 'unchanged selected MSE validation')
                        same(tl, raw_mse[prefix], 'unchanged raw MSE test')
                        max_raw_mse_error = max(max_raw_mse_error, float(np.max(abs(tl-raw_mse[prefix]))))
                    else:
                        same(tl, raw_cuda[prefix], 'old CUDA/NumPy numerical envelope', 5e-5, 3e-5)
                        require(np.array_equal(tl.argmax(1), raw_cuda[prefix].argmax(1)), 'old CUDA decision agreement')
                        max_raw_cuda_error = max(max_raw_cuda_error, float(np.max(abs(tl-raw_cuda[prefix]))))
                    s = row['inverse_temperature']
                    require(np.isfinite(s) and 1e-6 <= s <= 100, 'fixed positive scale domain')
                    ce, gradient, curvature = statistics(vl, valid[1], s)
                    same([ce, gradient, curvature], [row['validation_ce'], row['derivative'], row['curvature']], 'independent scalar derivatives')
                    same([statistics(vl, valid[1], b)[1] for b in (1e-6, 100)], row['fixed_endpoint_derivatives'], 'fixed endpoint signs')
                    left, right = row['final_interval']
                    require(1e-6 <= left <= s <= right <= 100, 'final interval bounds')
                    same([statistics(vl, valid[1], b)[1] for b in (left, right)], row['final_interval_derivatives'], 'final endpoint derivatives')
                    if row['reason'] == 'interior_derivative_root':
                        require(abs(gradient) <= 5e-12 and right-left <= 16*np.finfo(float).eps*max(1., s), 'interior numerical stationarity')
                    elif row['reason'] == 'lower_bound':
                        require(s == 1e-6 and gradient >= -5e-12, 'lower bound optimality')
                    elif row['reason'] == 'upper_bound':
                        require(s == 100 and gradient <= 5e-12, 'upper bound optimality')
                    else:
                        raise AssertionError('unknown solver termination')
                    oracle = minimize_scalar(lambda q: statistics(vl, valid[1], q)[0],
                                             bounds=(1e-6, 100), method='bounded',
                                             options={'xatol': 1e-12, 'maxiter': 200})
                    require(oracle.success, 'independent SciPy scalar optimizer failed')
                    options = [(float(oracle.fun), float(oracle.x)),
                               (statistics(vl, valid[1], 1e-6)[0], 1e-6),
                               (statistics(vl, valid[1], 100)[0], 100.)]
                    oracle_ce, oracle_scale = min(options)
                    require(abs(ce-oracle_ce) <= 5e-11, 'independent bounded objective optimum')
                    raw_valid = statistics(vl, valid[1], 1)[0]
                    same(raw_valid, row['raw_validation_ce'], 'raw validation CE')
                    require(ce <= raw_valid+5e-12, 'validation objective worsened')
                    require(np.array_equal(vl.argmax(1), (s*vl).argmax(1)), 'validation argmax changed')
                    scaled = s*tl
                    same(scaled, predicted[array_key], 'calibrated test logits')
                    max_test_error = max(max_test_error, float(np.max(abs(scaled-predicted[array_key]))))
                    require(np.array_equal(tl.argmax(1), scaled.argmax(1)) and final_row['changed_decisions'] == 0,
                            'test argmax changed')
                    test_raw, test_calibrated = statistics(tl, test[1], 1)[0], statistics(tl, test[1], s)[0]
                    va, ta = float(np.mean(vl.argmax(1) == valid[1])), float(np.mean(tl.argmax(1) == test[1]))
                    same([test_raw, test_calibrated, va, ta], [final_row['raw_test_ce'], final_row['calibrated_test_ce'],
                         row['validation_accuracy'], final_row['test_accuracy']], 'all final metrics')
                    same(row['original_fit_selection_seconds'], prior_models[arm, seed]['fit_and_selection_seconds'], 'retained BP cost', 0, 0)
                    old = prior_edits[arm, seed]
                    prior_edit = old['fit_validation_feature_seconds']+old['all_four_solves_and_selection_seconds'] if family == 'mse' else 0.
                    same(row['prior_mse_edit_seconds'], prior_edit, 'retained MSE cost', 0, 0)
                    for field in ('calibration_seconds', 'shared_validation_feature_seconds', 'shared_test_feature_seconds'):
                        require(np.isfinite(final_row[field]) and final_row[field] >= 0, 'finite cost: '+field)
                    rows.append({'arm': arm, 'seed': seed, 'family': family, 'inverse_temperature': s,
                                 'oracle_inverse_temperature': oracle_scale, 'oracle_objective_difference': ce-oracle_ce,
                                 'independent_gradient': gradient, 'independent_curvature': curvature,
                                 'validation_ce': ce, 'raw_test_ce': test_raw, 'calibrated_test_ce': test_calibrated,
                                 'test_accuracy': ta, 'changed_decisions': 0})
    unique_validation = unique_test = prior_training = 0.
    for arm in ARMS:
        for seed in SEEDS:
            bp, mse = final[arm, seed, 'bp'], final[arm, seed, 'mse']
            for field in ('shared_validation_feature_seconds', 'shared_test_feature_seconds', 'original_fit_selection_seconds'):
                same(bp[field], mse[field], 'shared cost equality', 0, 0)
            unique_validation += bp['shared_validation_feature_seconds']
            unique_test += bp['shared_test_feature_seconds']
            prior_training += bp['original_fit_selection_seconds']
    scalar_time = sum(r['calibration_seconds'] for r in final.values())
    require(result['whole_seconds'] >= unique_validation+unique_test+scalar_time, 'full diagnostic covers inner costs')
    require(all(sha(root/name) == digest for name, digest in existing.items()), 'read-only artifacts changed')
    means = []
    for arm in ARMS:
        for family in FAMILIES:
            group = [r for r in rows if r['arm'] == arm and r['family'] == family]
            means.append({'arm': arm, 'family': family, **{key: float(np.mean([r[key] for r in group]))
                for key in ('raw_test_ce', 'calibrated_test_ce', 'test_accuracy', 'inverse_temperature')},
                'scale_min': min(r['inverse_temperature'] for r in group),
                'scale_max': max(r['inverse_temperature'] for r in group)})
    return {'passed': True, 'verified_scales': 30, 'test_candidates_reselected': False,
            'max_validation_logit_replay_error': max_validation_error,
            'max_calibrated_test_logit_replay_error': max_test_error,
            'max_original_mse_raw_test_logit_error': max_raw_mse_error,
            'max_original_cuda_raw_test_logit_error': max_raw_cuda_error,
            'original_cuda_envelope': {'absolute': 5e-5, 'relative': 3e-5},
            'max_scalar_oracle_objective_difference': max(abs(r['oracle_objective_difference']) for r in rows),
            'all_validation_and_test_argmax_unchanged': True,
            'records': rows, 'arm_family_means': means,
            'costs': {'new_calibration_whole_cpu_seconds': result['whole_seconds'],
                      'unique_validation_feature_seconds': unique_validation,
                      'unique_test_feature_seconds': unique_test, 'all_thirty_scalar_fits_seconds': scalar_time,
                      'prior_gpu_body_and_head_training_seconds': prior_training,
                      'prior_mse_fit_selection_seconds': sum(r['prior_mse_edit_seconds'] for r in final.values()),
                      'prior_mse_whole_cpu_seconds': old_edit['whole_seconds']},
            'immutable_input_sha256': existing, 'dataset_sha256': sha(data),
            'verifier_sha256': sha(Path(__file__)), 'split_verifier_sha256': sha(root/'verify_postfit.py'),
            'verification_seconds': time.perf_counter()-began,
            'limits': ['Numerical scalar optimality check, not outward-rounded interval arithmetic.',
                       'Body features use the pre-existing independent NumPy replay, previously compared with CUDA; no third body implementation here.',
                       'The official test was previously observed; calibration selection still uses validation only.',
                       'Hash consistency and source order are not independent timestamps or hardware attestation.',
                       'A validation-optimal scale can worsen test CE; all such outcomes are retained.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    result = verify(root, args.data)
    destination = root/'calibration_results'/'CALIBRATION_VERIFICATION.json'
    require(not destination.exists(), 'retain/version prior verification before re-running')
    destination.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('records', 'arm_family_means', 'immutable_input_sha256')}))
