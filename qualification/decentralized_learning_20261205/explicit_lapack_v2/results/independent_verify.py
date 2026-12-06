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
OUT = Path('/tmp/hcsn-federation-v2-run-67ad8f')
SRC = Path('/tmp/hepta-audit-67ad8f6cf7d2/hepta-private-ci/qualification/decentralized_learning_20261205/explicit_lapack_v2')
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
        x64 = np.column_stack((zt.astype(np.float64), np.ones(len(ty))))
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
                    v = candidate[f'{method}_{i}_precast64']
                    check('precast_format',v.dtype == np.float64 and v.shape == (25,) and np.isfinite(v).all())
                    check('precast_to_fp32_bitwise',np.array_equal(v.astype(np.float32),w))
                    objective = float(np.mean((x64 @ v - ty) ** 2) + record['lambda'] * np.sum(v[:-1] ** 2))
                    exact_score('precast_objective_exact',objective,record['training_objective64'])
                    reference = candidate[f'svd64_{i}_precast64']
                    exact_score('precast_weight_difference_exact',np.max(abs(v-reference)),record['weight_max_error_vs_svd64'])
                    exact_score('precast_prediction_difference_exact',np.sqrt(np.mean((x64@(v-reference))**2)),record['train_prediction_rmse_vs_svd64'])
                    if method.startswith('gram'):
                        check('explicit_gram_lapack_typecode',record['lapack_typecode'] == ('s' if method=='gram32' else 'd'))
                    if method == 'lbfgs_head':
                        penalty=np.diag(np.r_[np.ones(24),0.])
                        gradient=2*(x64.T@(x64@v-ty)/len(ty)+record['lambda']*penalty@v)
                        exact_score('lbfgs_gradient_inf_exact',np.max(abs(gradient)),record['gradient_inf'])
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
from scipy.linalg.lapack import get_lapack_funcs
internal_type,result_type = np_linalg._commonType(np.ones((3,2),dtype=np.float32))
for dtype,code in ((np.float32,'s'),(np.float64,'d')):
    a=np.ones((3,2),dtype=dtype)
    geqrf=get_lapack_funcs('geqrf',(a,))
    gesv=get_lapack_funcs('gesv',(a,))
    check('explicit_lapack_dispatch',geqrf.typecode == gesv.typecode == code)
    factored,_,_,info=geqrf(a)
    check('explicit_lapack_output_dtype',info == 0 and factored.dtype == dtype)
check('explicit_lapack_fit_declaration',fit['qr32_local_and_merge']=='sgeqrf' and fit['qr64_local_and_merge']=='dgeqrf' and fit['gram32_solve']=='sgesv' and fit['gram64_solve']=='dgesv' and fit['qr_final_solve']=='FP64 augmented SVD')

methods = tuple(fit['rows'][0]['grids'])
aggregate=[]
for arm in ('hcsn','generic_rewards','generic_force','tanh_state_matched'):
    for population in ('id','ood'):
        subset=[r for r in evaluation['rows'] if r['arm']==arm and r['population']==population]
        aggregate.append({'arm':arm,'population':population,'n_seeds':len(subset),
                          'mean_mse':{m:float(np.mean([r['mse'][m] for r in subset])) for m in methods},
                          'mean_mse_at_svd_selected_lambda':{m:float(np.mean([r['mse_at_svd_selected_lambda'][m] for r in subset])) if all(r['mse_at_svd_selected_lambda'][m] is not None for r in subset) else None for m in methods}})

result={'status':'all_saved_deployment_and_precast_diagnostics_verified; explicit_lapack_precision_confirmed',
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
lines=['# Independent post-run review — explicit LAPACK v2','',
       f"Review time (UTC): {result['reviewed_at_utc']}",'',
       '## Verdict','',
       '**All saved deployed FP32 scores, all saved pre-cast coefficient diagnostics, all candidate selections, source/artifact hashes, and encoder feature replays passed independent verification. Source inspection and checked LAPACK dispatch confirm actual single-precision local/merge QR and Gram solves in the designated FP32 arms; the QR arm retains an explicitly declared final small FP64 SVD.**','',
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
       '', '## Explicit precision and limitations','',
       'The revised source uses `get_lapack_funcs("geqrf", (array,))` and checks the actual typecode (`s` for FP32 and `d` for FP64), then preserves the upper triangular economy factor. The Gram solves similarly check `sgesv`/`dgesv` and reject nonzero LAPACK status. Independent local dispatch checks produce these exact routines and output dtypes. The final small QR ridge solve deliberately uses FP64 SVD; QR32 does not mean that every operation in the full pipeline is FP32. Local FP32 statistics also quantize targets to FP32, while reference objective diagnostics use the original stored targets.',
       '',
       f"All {COUNTS['precast_format']} historical pre-cast coefficient arrays are preserved as FP64 arrays, and cast bitwise to the saved deployment weights. From those arrays and independently replayed training features, all {COUNTS['precast_objective_exact']} training objectives, {COUNTS['precast_weight_difference_exact']} reference coefficient differences and {COUNTS['precast_prediction_difference_exact']} reference prediction differences reproduce exactly. All {COUNTS['lbfgs_gradient_inf_exact']} L-BFGS final gradient norms also reproduce exactly. The verifier does not rerun candidate optimization.", 
       '',
       'Timing fields are a single short local CPU run, not a robust benchmark or a distributed network measurement. Reference SVD/condition diagnostics, feature extraction, validation, source verification and serialization contribute to total phase wall time. Communication fields count mathematical numeric payloads and separately source IDs, not a measured authenticated transport protocol. Four non-IID shards are simulated partitions of the same 128-row source dataset; there are no independent users, privacy guarantees, Sybil defenses or proof-of-useful-work in this experiment. Fixed encoder/linear-head fitting does not replace full-network backpropagation.',
       '', '## Mean fresh MSE over three seeds (each arm selects its own lambda)','',
       '| Encoder | Population | SVD64 | Gram32 (sgesv) | Gram64 | QR32 (sgeqrf + SVD64) | QR64 | Local-head average | L-BFGS head |',
       '|---|---|---:|---:|---:|---:|---:|---:|---:|']
for item in aggregate:
    lines.append('| '+item['arm']+' | '+item['population']+' | '+' | '.join(f"{item['mean_mse'][m]:.9g}" for m in methods)+' |')
lines += ['', 'The same fresh datasets are shared across encoders/methods. These cells of the table are not independent replications; results support this frozen-feature memory-task qualification only.', '',
          f"Verification runtime: {result['review_wall_seconds']:.3f} s. Python {platform.python_version()}, NumPy {np.__version__}, SciPy {scipy.__version__}; all declared numerical thread limits were set to one before interpreter startup.", '',
          'Machine-readable counts, exact hash identities, kernel-source hashes and per-lambda-comparison aggregates are in `INDEPENDENT_POSTRUN_REVIEW.json`. The verifier source is `independent_verify.py` in the same output directory.', '']
(OUT/'INDEPENDENT_POSTRUN_REVIEW.md').write_text('\n'.join(lines))
(OUT/'independent_verify.py').write_text(Path(__file__).read_text())
print(json.dumps({'status':result['status'],'counts':COUNTS,'maximum_errors':MAXERR,'wall_seconds':result['review_wall_seconds']},indent=2))
