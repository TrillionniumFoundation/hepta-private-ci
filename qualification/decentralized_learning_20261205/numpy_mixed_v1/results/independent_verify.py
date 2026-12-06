"""Independent artifact verifier. Does not fit or change any candidate."""
from pathlib import Path
import hashlib
import inspect
import json
import platform
import sys
import time
from datetime import datetime, timezone

import numpy as np
import scipy
import numpy.linalg._linalg as np_linalg

ROOT = Path('/tmp/hcsn-input-67ad8f')
OUT = Path('/tmp/hcsn-federation-run-67ad8f')
SRC = Path('/tmp/hepta-audit-67ad8f6cf7d2/hepta-private-ci/qualification/decentralized_learning_20261205')
BASE = ROOT / 'qualification/hcsn_continuation_20261205/dynamic_network'
ORIGINAL = BASE / 'standardized_fp32_readout/fp32_run'
START = time.perf_counter()
COUNTS = {}
MAXERR = {}

def check(name, condition):
    if not condition:
        raise AssertionError(name)
    COUNTS[name] = COUNTS.get(name, 0) + 1

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def js(p):
    return json.loads(p.read_text())

def exact_score(name, a, b):
    error = abs(float(a) - float(b))
    MAXERR[name] = max(error, MAXERR.get(name, 0.))
    check(name, error == 0.)

def score(z, w, y):
    prediction = z @ w[:-1] + w[-1]
    check('fp32_prediction_dtype', prediction.dtype == np.dtype('float32'))
    return float(np.mean((prediction.astype(np.float64) - y) ** 2))

seal = js(OUT/'CANDIDATES_SEAL.json')
fit = js(OUT/'FIT.json')
evaluation = js(OUT/'EVALUATION.json')
started = js(OUT/'FRESH_DATA_ACCESS_STARTED.json')
fetch = js(ROOT/'FETCH_RECEIPT.json')
check('fit_seal', digest(OUT/'FIT.json') == seal['fit_sha256'])
check('input_receipt_seal', digest(ROOT/'FETCH_RECEIPT.json') == seal['input_receipt_sha256'])
check('source_commit', fit['source_commit'] == fetch['commit'] == '951e6f06b6b5a0595a3714df7767426f8e71c546')
for name, sha in seal['source_files'].items():
    check('experiment_source_seal', digest(SRC/name) == sha)
for name, sha in seal['candidates'].items():
    check('candidate_seal', digest(OUT/name) == sha)
for entry in fetch['files']:
    check('input_file_seal', digest(ROOT/entry['path']) == entry['sha256'])
for name, sha in js(ORIGINAL/'SOURCE_SEAL.json')['sha256'].items():
    check('original_source_seal', digest(ROOT/name) == sha)
for name, sha in evaluation['data_artifacts'].items():
    check('fresh_artifact_seal', digest(OUT/name) == sha)
check('evaluation_seal', evaluation['candidate_seal_sha256'] == digest(OUT/'CANDIDATES_SEAL.json'))
check('access_marker_seal', started['candidates_seal_sha256'] == digest(OUT/'CANDIDATES_SEAL.json'))
check('recorded_phase_order', datetime.fromisoformat(seal['sealed_at_utc']) < datetime.fromisoformat(started['started_at_utc']) < datetime.fromisoformat(evaluation['completed_at_utc']))
check('no_fresh_during_fit_declaration', fit['fresh_data_generated'] is False)

sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE/'deployment_precision'))
from backend import Network32
from experiment import data

for row in fit['rows']:
    seed, arm = row['seed'], row['arm']
    with np.load(BASE/f'task_run/data_{seed}.npz', allow_pickle=False) as old:
        tx, ty, vx, vy = (old[k] for k in ('train_x','train_y','validation_x','validation_y'))
    with np.load(OUT/row['candidate_file'], allow_pickle=False) as candidate, np.load(ORIGINAL/f'{seed}_{arm}_standardized_fp32.npz', allow_pickle=False) as original:
        params = {k: candidate[k] for k in ('input','bias','recurrent','readout','offset')}
        for k in ('input','bias','recurrent','center32','scale32'):
            check('candidate_preserves_original_encoder_normalizer', np.array_equal(candidate[k], original[k]))
        check('feature_only_head_zero', not np.any(params['readout']) and not np.any(params['offset']))
        network = Network32(arm)
        train = network.forward(params, tx.astype(np.float32))
        valid = network.forward(params, vx.astype(np.float32))
        with np.load(ORIGINAL/f'{seed}_{arm}_fit_arrays.npz', allow_pickle=False) as features:
            check('train_forward_bitwise', np.array_equal(train['features'], features['raw_train_features32']))
            check('validation_forward_bitwise', np.array_equal(valid['features'], features['raw_validation_features32']))
        ft = train['features'].astype(np.float64)
        std = ft.std(0)
        center = ft.mean(0).astype(np.float32)
        scale = np.where(std == 0., 1., std).astype(np.float32)
        check('train_only_center_bitwise', np.array_equal(center, candidate['center32']))
        check('train_only_scale_bitwise', np.array_equal(scale, candidate['scale32']))
        zt, zv = ((v['features']-center)/scale for v in (train,valid))
        for method, records in row['grids'].items():
            recomputed = []
            for i, record in enumerate(records):
                key = f'{method}_{i}'
                if record['eligible']:
                    w = candidate[key]
                    check('candidate_weight_format', w.shape == (25,) and w.dtype == np.dtype('float32') and np.isfinite(w).all())
                    loss = score(zv,w,vy)
                    exact_score('validation_scores_exact',loss,record['validation_mse32'])
                    exact_score('training_scores_exact',score(zt,w,ty),record['training_mse32'])
                    recomputed.append((loss,i))
                else:
                    check('ineligible_candidate_not_saved', key not in candidate.files)
            selected = row['candidates'][method]
            best_loss,best_index = min(recomputed)
            check('validation_argmin_selected', selected['index'] == best_index)
            exact_score('selected_validation_scores_exact',best_loss,selected['validation_mse32'])
            check('selected_lambda_matches_grid', selected['lambda'] == records[best_index]['lambda'])
            check('selected_weights_match_saved',np.array_equal(np.asarray(selected['weights32'],dtype=np.float32),candidate[f'{method}_{best_index}']))

fresh_by_pair = {}
for seed, data_seed in zip((65201,65203,65209),seal['fresh_seeds'],strict=True):
    for population in ('id','ood'):
        actual_seed = data_seed + (seal['fresh_ood_offset'] if population == 'ood' else 0)
        with np.load(OUT/f'fresh_{population}_{actual_seed}.npz', allow_pickle=False) as saved:
            x,y = saved['x'],saved['y']
        gx,gy = data(actual_seed,seal['episodes'])
        if population == 'ood':
            gx[:,:,0] *= 1.5
            gx[:,:,2] *= 1.5
            gy *= 1.5
        check('fresh_data_generator_replay_bitwise',np.array_equal(x,gx) and np.array_equal(y,gy))
        fresh_by_pair[(seed,population)] = (x,y)

for row in evaluation['rows']:
    seed,arm,population = row['seed'],row['arm'],row['population']
    f = next(r for r in fit['rows'] if (r['seed'],r['arm']) == (seed,arm))
    x,y = fresh_by_pair[(seed,population)]
    with np.load(OUT/f['candidate_file'], allow_pickle=False) as candidate:
        params = {k:candidate[k] for k in ('input','bias','recurrent','readout','offset')}
        forward = Network32(arm).forward(params,x.astype(np.float32))
        z = (forward['features']-candidate['center32'])/candidate['scale32']
        with np.load(OUT/f'{seed}_{arm}_{population}_features.npz', allow_pickle=False) as saved:
            check('fresh_forward_bitwise',np.array_equal(z,saved['normalized_features32']))
        exact_score('fresh_mass_error_exact',forward['mass_error'],row['mass_error'])
        exact_score('fresh_minimum_state_exact',forward['minimum_state'],row['minimum_state'])
        fixed_index = f['candidates']['svd64']['index']
        for method,selected in f['candidates'].items():
            exact_score('fresh_selected_score_exact',score(z,candidate[f"{method}_{selected['index']}"],y),row['mse'][method])
            key = f'{method}_{fixed_index}'
            if key in candidate.files:
                exact_score('fresh_fixed_lambda_score_exact',score(z,candidate[key],y),row['mse_at_svd_selected_lambda'][method])
            else:
                check('fresh_fixed_lambda_missing_correct',row['mse_at_svd_selected_lambda'][method] is None)

common_type_source = inspect.getsource(np_linalg._commonType)
qr_source = inspect.getsource(np_linalg.qr)
solve_source = inspect.getsource(np_linalg.solve)
internal_type,result_type = np_linalg._commonType(np.ones((3,2),dtype=np.float32))
check('numpy_qr_internal_double_confirmed', internal_type == np.float64 and result_type == np.float32 and "else 'd->d'" in qr_source)
check('numpy_solve_internal_double_confirmed', 'DD->D' in solve_source and 'dd->d' in solve_source)

methods = tuple(fit['rows'][0]['grids'])
aggregate=[]
for arm in ('hcsn','generic_rewards','generic_force','tanh_state_matched'):
    for population in ('id','ood'):
        subset=[r for r in evaluation['rows'] if r['arm']==arm and r['population']==population]
        aggregate.append({'arm':arm,'population':population,'n_seeds':len(subset),
                          'mean_mse':{m:float(np.mean([r['mse'][m] for r in subset])) for m in methods},
                          'mean_mse_at_svd_selected_lambda':{m:float(np.mean([r['mse_at_svd_selected_lambda'][m] for r in subset])) if all(r['mse_at_svd_selected_lambda'][m] is not None for r in subset) else None for m in methods}})

result={'status':'deployment_scores_and_selection_verified; precision_label_correction_required',
        'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
        'review_wall_seconds':time.perf_counter()-START,'counts':COUNTS,'maximum_absolute_score_differences':MAXERR,
        'source_commit':fit['source_commit'],'candidate_seal_sha256':digest(OUT/'CANDIDATES_SEAL.json'),
        'fit_sha256':digest(OUT/'FIT.json'),'evaluation_sha256':digest(OUT/'EVALUATION.json'),
        'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,
        'numpy_qr_internal_type':np.dtype(internal_type).name,'numpy_qr_result_type':np.dtype(result_type).name,
        'numpy_common_type_source_sha256':hashlib.sha256(common_type_source.encode()).hexdigest(),
        'numpy_qr_source_sha256':hashlib.sha256(qr_source.encode()).hexdigest(),
        'numpy_solve_source_sha256':hashlib.sha256(solve_source.encode()).hexdigest(),
        'aggregate':aggregate}
(OUT/'INDEPENDENT_POSTRUN_REVIEW.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
lines=['# Independent post-run review — original NumPy mixed-precision run','',
       f"Review time (UTC): {result['reviewed_at_utc']}",'',
       '## Verdict','',
       '**The saved deployed FP32 scores, all candidate selections, all pinned source/artifact hashes, and all encoder feature replays passed independent verification. The original `qr32` and `gram32` labels must be qualified as mixed precision. This run does not establish true single-precision QR or single-precision linear solves.**','',
       'The verifier independently loaded saved candidates, original inputs and evaluation data; it did not call the experiment runner\'s `fit`, `evaluate`, `mse`, or selection logic. It did not change a candidate or generate a new optimization trial. It reused the source-pinned `Network32` implementation, because that implementation defines the claimed encoder.','',
       '## Verified evidence','',
       f"- Pinned source commit: `{fit['source_commit']}`.",
       f"- Candidate seal SHA-256: `{result['candidate_seal_sha256']}`.",
       f"- FIT SHA-256: `{result['fit_sha256']}`.",
       f"- EVALUATION SHA-256: `{result['evaluation_sha256']}`.",
       f"- All {COUNTS['input_file_seal']} receipt files, {COUNTS['original_source_seal']} original source closure pins, {COUNTS['experiment_source_seal']} experiment source files, {COUNTS['candidate_seal']} candidate files and {COUNTS['fresh_artifact_seal']} fresh data/feature files match their recorded SHA-256 digests.",
       f"- All {COUNTS['train_forward_bitwise']} train and {COUNTS['validation_forward_bitwise']} validation encoder feature replays are bitwise equal to the pinned original features; all train-only centers/scales are bitwise equal.",
       f"- All {COUNTS['validation_scores_exact']} eligible candidates' deployed FP32 train/validation MSE values were recomputed exactly; {COUNTS['validation_argmin_selected']} independently recomputed validation argmins match the stored selections.",
       f"- All {COUNTS['fresh_data_generator_replay_bitwise']} fresh input/target artifacts match exact seeded source-generator replay; all {COUNTS['fresh_forward_bitwise']} fresh normalized encoder feature arrays are bitwise equal after full recurrence replay.",
       f"- All {COUNTS['fresh_selected_score_exact']} selected-candidate and {COUNTS['fresh_fixed_lambda_score_exact']} fixed-lambda fresh deployment scores match exactly (maximum absolute discrepancy 0).",
       '- Recorded phase timestamps put candidate freeze before the fresh-data access marker and evaluation completion; marker and evaluation bind the same candidate seal. These are local reproducibility records, not an independent trusted timestamp or proof of consent/usefulness.',
       '', '## Precision correction and limitations','',
       'NumPy 2.3.5 `numpy.linalg._linalg._commonType` promotes real FP32 inputs to FP64 internally. Its QR uses the `d->d` implementation and casts the result back to the declared result dtype; `numpy.linalg.solve` similarly dispatches the `dd->d` kernel. The original `qr32` thus uses FP32 input/factor quantization around double-precision local and merge QR, followed by an explicit double-precision small SVD. The original `gram32` forms/sums Gram statistics in FP32 but solves the resulting system in double precision before an FP32 output conversion. The deployed head matrix products and coefficient arrays are actually FP32. A separate sealed experiment with explicit single-precision LAPACK dispatch is needed for a true FP32 numerical claim.',
       '',
       'Only FP32 candidate coefficients were saved. Consequently this review verifies every saved deployment score but cannot independently reconstruct the exact historical pre-cast FP64 coefficient vectors behind `training_objective64`, `weight_max_error_vs_svd64`, and `train_prediction_rmse_vs_svd64`. Those fields are original run diagnostics; repeating the optimizer now would not make them independently saved historical evidence. The corrected experiment should save those coefficient vectors.',
       '',
       'Timing fields are a single short local CPU run, not a robust benchmark or a distributed network measurement. Reference SVD/condition diagnostics, feature extraction, validation, source verification and serialization contribute to total phase wall time. Communication fields count mathematical numeric payloads and separately source IDs, not a measured authenticated transport protocol. Four non-IID shards are simulated partitions of the same 128-row source dataset; there are no independent users, privacy guarantees, Sybil defenses or proof-of-useful-work in this experiment. Fixed encoder/linear-head fitting does not replace full-network backpropagation.',
       '', '## Mean fresh MSE over three seeds (each arm selects its own lambda)','',
       '| Encoder | Population | SVD64 | Gram32 mixed | Gram64 | QR32 mixed | QR64 | Local-head average | L-BFGS head |',
       '|---|---|---:|---:|---:|---:|---:|---:|---:|']
for item in aggregate:
    lines.append('| '+item['arm']+' | '+item['population']+' | '+' | '.join(f"{item['mean_mse'][m]:.9g}" for m in methods)+' |')
lines += ['', 'The same fresh datasets are shared across encoders/methods. These cells of the table are not independent replications; results support this frozen-feature memory-task qualification only.', '',
          f"Verification runtime: {result['review_wall_seconds']:.3f} s. Python {platform.python_version()}, NumPy {np.__version__}, SciPy {scipy.__version__}; all declared numerical thread limits were set to one before interpreter startup.", '',
          'Machine-readable counts, exact hash identities, kernel-source hashes and per-lambda-comparison aggregates are in `INDEPENDENT_POSTRUN_REVIEW.json`. The verifier source is `independent_verify.py` in the same output directory.', '']
(OUT/'INDEPENDENT_POSTRUN_REVIEW.md').write_text('\n'.join(lines))
(OUT/'independent_verify.py').write_text(Path(__file__).read_text())
print(json.dumps({'status':result['status'],'counts':COUNTS,'maximum_errors':MAXERR,'wall_seconds':result['review_wall_seconds']},indent=2))
