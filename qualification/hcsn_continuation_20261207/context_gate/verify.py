"""Independent archive verifier: no fitting, random generation or encoder import.

The FP32 envelope uses gamma_128 times an absolute expression majorant.
Each head has at most 49 products, 48 additions, two subtractions, one
query multiplication (or scale division), and a final bias addition. Thus
128 rounding factors conservatively cover even serial summation. Query signs
are exact. FP64 reference rounding and gradual underflow receive extra terms.
This verifies the archived head computation, not the PDE or the task generator.
"""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT, NEW = HERE.parents[2], HERE.parent
OLD = ROOT/'qualification/hcsn_rollover_audit_20261206/robustness_results'
REPAIR = NEW/'raw_norm_repair/artifacts'
SEEDS = (860201, 860203, 860209, 860213, 860221, 860239)
ARMS = ('hcsn', 'financial_polynomial', 'generic_financial', 'generic_polynomial',
        'affine_financial', 'affine_polynomial', 'quadratic_financial',
        'quadratic_polynomial', 'tanh')
CONDS = ('id', 'amplitude', 'timing', 'distractor', 'half_step', 'quarter_step', 'eighth_step')
POPS, VARIANTS = (890701, 890703), ('linear_cap_1000', 'context_gate')
U32, U64 = 2.**-24, 2.**-53
GAMMA = 128*U32/(1-128*U32) + 128*U64/(1-128*U64)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def pins(base, mapping):
    for name, expected in mapping.items():
        require(sha(base/name) == expected, 'changed artifact: '+str(base/name))


def finite(value, shape, dtype, label):
    require(value.shape == shape and value.dtype == dtype and np.isfinite(value).all(), label)


def close(actual, expected, label):
    require(np.allclose(actual, expected, rtol=2e-13, atol=2e-15), label)


def semantics(archive, count):
    """Recover selected values and queries from the saved observable inputs."""
    expected_keys = {c+'__'+k for c in CONDS[:4] for k in ('x', 'y')}
    require(set(archive.files) == expected_keys, 'population archive key set')
    fields, ticks = {}, np.arange(40)[None, :]
    for condition in ('id', 'amplitude', 'timing'):
        x, y = archive[condition+'__x'], archive[condition+'__y']
        finite(x, (count, 40, 5), np.dtype('float64'), 'observable input geometry')
        finite(y, (count,), np.dtype('float64'), 'target geometry')
        values = []
        for mask_channel, value_channel, bounds in (
                (1, 0, (0, 4) if condition == 'timing' else (0, 0)),
                (3, 2, (12, 24) if condition == 'timing' else (14, 20))):
            mask = x[:, :, mask_channel]
            require(np.all((mask == 0) | (mask == 1)), 'binary message mask')
            start = mask.argmax(1)
            require(np.all((start >= bounds[0]) & (start <= bounds[1])), 'message timing')
            active = (ticks >= start[:, None]) & (ticks < start[:, None]+4)
            require(np.array_equal(mask, active), 'four contiguous message samples')
            value = x[np.arange(count), start, value_channel]
            require(np.array_equal(x[:, :, value_channel], active*value[:, None]), 'masked content')
            values.append(value)
        q = x[:, -1, 4]
        require(np.all(abs(q) == 1), 'observable sign query')
        query_start = (x[:, :, 4] != 0).argmax(1)
        lo, hi = (29, 35) if condition == 'timing' else (30, 30)
        require(np.all((query_start >= lo) & (query_start <= hi)), 'query timing')
        require(np.array_equal(x[:, :, 4], (ticks >= query_start[:, None])*q[:, None]), 'query persistence')
        require(np.array_equal(y, np.where(q < 0, values[0], values[1])), 'target selected by input query')
        fields[condition] = values+[q]
    original, y = archive['id__x'], archive['id__y']
    require(np.array_equal(archive['amplitude__x'], original*np.array([1.5, 1., 1.5, 1., 1.])), 'amplitude view')
    require(np.array_equal(archive['amplitude__y'], 1.5*y), 'amplitude target')
    require(all(np.array_equal(a, b) for a, b in zip(fields['id'], fields['timing'])), 'timing latent content')
    noise = archive['distractor__x']
    finite(noise, original.shape, np.dtype('float64'), 'distractor geometry')
    finite(archive['distractor__y'], (count,), np.dtype('float64'), 'distractor target')
    require(np.array_equal(noise[:, :, [1, 3, 4]], original[:, :, [1, 3, 4]]), 'distractor masks/query')
    require(np.array_equal(archive['distractor__y'], y), 'distractor latent target')
    query = np.array([archive[(c if c in CONDS[:4] else 'id')+'__x'][:, -1, 4] for c in CONDS], dtype=np.float32)
    targets = np.array([archive[(c if c in CONDS[:4] else 'id')+'__y'] for c in CONDS])
    return query, targets


def expanded(features, query, raw_center):
    centered = np.subtract(features, raw_center, dtype=np.float32)
    return np.concatenate([centered, centered*query[..., None], query[..., None]], axis=-1)


def budgets(weights):
    finite(weights, (50,), np.dtype('float32'), 'gate coefficient geometry')
    rational = [Fraction(float(a)) for a in weights[:-1]]
    square = sum((a*a for a in rational), Fraction(0))
    endpoints = [sum(((rational[j]+sign*rational[24+j])**2 for j in range(24)), Fraction(0)) for sign in (-1, 1)]
    require(2*square <= 1000000 and max(endpoints) <= 1000000, 'exact serialized slope budget')
    return {'coefficient_norm': float(np.sqrt(float(square))),
            'conditional_raw_slope_max': float(np.sqrt(float(max(endpoints)))),
            'exact_rational_budget_pass': True}


def replay(features, query, bundle, key, variant, saved):
    """Independent FP32 replay and error bound against real-coefficient FP64 reference."""
    require(features.dtype == np.float32 and np.isfinite(features).all(), 'finite FP32 features')
    finite(saved, features.shape[:-1], np.dtype('float32'), 'saved FP32 predictions')
    w = bundle[key+'__weights']
    center = bundle[key+'__center']
    phi = features.astype(np.float64)
    if variant == 'context_gate':
        raw = bundle[key+'__raw_center']
        z = expanded(features, query, raw)-center
        zr = phi-raw.astype(float)
        real = np.concatenate([zr, query[..., None]*zr, query[..., None]], axis=-1)-center.astype(float)
        base = abs(phi)+abs(raw.astype(float))
        magnitude = np.concatenate([base, abs(query[..., None])*base, abs(query[..., None])], axis=-1)+abs(center.astype(float))
    else:
        scale = bundle[key+'__scale']
        require(np.all(scale == 1), 'baseline has unchanged raw-coordinate unit scales')
        z = (features-center)/scale
        real = (phi-center.astype(float))/scale.astype(float)
        magnitude = (abs(phi)+abs(center.astype(float)))/abs(scale.astype(float))
    # No producer helper, fit or encoder implementation is imported here.
    value = z@w[:-1]+w[-1]
    reference = real@w[:-1].astype(float)+float(w[-1])
    majorant = magnitude@abs(w[:-1].astype(float))+abs(float(w[-1]))
    envelope = GAMMA*majorant + 128*np.finfo(np.float32).smallest_subnormal*(1+np.abs(w[:-1].astype(float)).sum())
    error = abs(saved.astype(float)-reference)
    replay_error = abs(saved.astype(float)-value.astype(float))
    require(np.all(error <= envelope), 'stored output exceeds FP32 arithmetic envelope')
    require(np.all(replay_error <= 2*envelope), 'independent FP32 replay exceeds two-operation envelope')
    return {'maximum_reference_error': float(error.max()), 'maximum_replay_error': float(replay_error.max()),
            'maximum_rounding_envelope': float(envelope.max()),
            'maximum_envelope_fraction': float(np.max(np.divide(error, envelope, out=np.zeros_like(error), where=envelope > 0)))}


def check_seals(output):
    seal, source = read(output/'CANDIDATES_SEAL.json'), read(output/'SOURCE_SEAL.json')
    require(set(seal['sha256']) == {'candidates.npz', 'fit_predictions.npz', 'FIT.json', 'SOURCE_SEAL.json', 'QUALIFICATION.json'}, 'candidate seal closure')
    pins(output, seal['sha256'])
    require(seal['test_populations'] == list(POPS) and seal['evaluation_generated'] is False, 'frozen test declarations')
    inherited = read(OLD/'SOURCE_SEAL.json')['sha256']
    extra = {str(p.relative_to(ROOT)) for p in (HERE/'head.py', HERE/'experiment.py', HERE/'PROTOCOL.md', HERE/'verify.py', NEW/'evaluate_raw_norm.py', NEW/'raw_norm_repair/fit_raw_norm.py')}
    require(set(source['sources']) == set(inherited) | extra, 'complete source closure including verifier')
    require(all(source['sources'][k] == v for k, v in inherited.items()), 'inherited source pins')
    pins(ROOT, source['sources'])
    expected_inputs = [OLD/n for n in ('fit_arrays.npz', 'candidates.npz', 'FIT.json', 'training_data.npz', 'validation_data.npz')]
    expected_inputs += [REPAIR/'candidates_cap_1000.npz', REPAIR/'CANDIDATES_SEAL.json', NEW/'frozen_tables.npz', NEW/'TABLES.json']
    require(set(source['inputs']) == {str(p.relative_to(ROOT)) for p in expected_inputs}, 'input closure')
    pins(ROOT, source['inputs'])
    baseline = read(REPAIR/'CANDIDATES_SEAL.json')
    pins(REPAIR, baseline['sha256'])
    pins(OLD, baseline['parent_input_sha256'])
    require(sha(NEW/'raw_norm_repair/fit_raw_norm.py') == baseline['source_sha256']['fit_raw_norm.py'], 'baseline fit source pin')
    require(sha(NEW/'frozen_tables.npz') == read(NEW/'TABLES.json')['sha256'], 'geometry seal')
    require(source['fresh_holdout_generated'] is False and source['new_populations'] == list(POPS), 'fit does not declare test access')
    require(source['head_coefficients'] == 50 and source['comparator_coefficients'] == 25 and source['raw_feature_slope_budget'] == 1000, 'architecture disclosure')
    require(set(source['environment']['threads'].values()) == {'1'}, 'frozen single-thread environment')
    require(read(output/'QUALIFICATION.json')['passed'] is True, 'producer algebra qualification')
    return source, seal


def fit_check(output):
    source, seal = check_seals(output)
    train, validation = np.load(OLD/'training_data.npz'), np.load(OLD/'validation_data.npz')
    tq, ty = semantics(train, 256)
    vq, vy = semantics(validation, 128)
    arrays, gate = np.load(OLD/'fit_arrays.npz'), np.load(output/'candidates.npz')
    predictions = np.load(output/'fit_predictions.npz')
    linear, original = np.load(REPAIR/'candidates_cap_1000.npz'), np.load(OLD/'candidates.npz')
    require(np.array_equal(arrays['train_targets'], ty[:6]) and np.array_equal(arrays['validation_targets'], vy[:6]), 'archived training targets')
    keys = [f'{seed}_{arm}' for seed in SEEDS for arm in ARMS]
    require(set(gate.files) == {k+'__'+n for k in keys for n in ('weights', 'center', 'raw_center')}, 'all 54 heads retained')
    require(set(predictions.files) == {k+'__'+n for k in keys for n in ('training_predictions', 'validation_predictions')}, 'all fit predictions retained')
    for seed, name in itertools.product(SEEDS, ('input', 'bias', 'recurrent')):
        key = f'{seed}__hidden__{name}'
        require(np.array_equal(linear[key], original[key]) and linear[key].dtype == original[key].dtype == np.float32, 'unchanged hidden parameters')
    report, fit = [], read(output/'FIT.json')
    records = {(r['seed'], r['arm']): r for r in fit['rows']}
    require(len(records) == len(fit['rows']) == fit['candidate_count'] == 54, 'fit row coverage')
    require(set(records) == set(itertools.product(SEEDS, ARMS)), 'fit coordinate coverage')
    require(fit['hidden_training_steps'] == 0 and fit['fresh_holdout_generated'] is False and fit['head_selection_performed'] is False, 'fit scope')
    for seed, arm in itertools.product(SEEDS, ARMS):
        key, row = f'{seed}_{arm}', records[seed, arm]
        ft, fv = arrays[key+'__train_features'], arrays[key+'__validation_features']
        finite(ft, (6, 256, 24), np.dtype('float32'), 'training feature geometry')
        finite(fv, (6, 128, 24), np.dtype('float32'), 'validation feature geometry')
        c, rc, w = (gate[key+'__'+n] for n in ('center', 'raw_center', 'weights'))
        finite(c, (49,), np.dtype('float32'), 'expanded center geometry')
        finite(rc, (24,), np.dtype('float32'), 'raw center geometry')
        require(np.array_equal(rc, ft.astype(float).reshape(-1, 24).mean(0).astype(np.float32)), 'training-only raw center')
        psi = expanded(ft, tq[:6], rc).reshape(-1, 49).astype(float)
        require(np.array_equal(c, psi.mean(0).astype(np.float32)), 'training-only expanded center')
        bias = np.float32(ty[:6].mean()+(c.astype(float)-psi.mean(0))@w[:-1].astype(float))
        require(w[-1] == bias, 'serialized training-mean intercept')
        budget = budgets(w)
        for name, value in budget.items():
            close(row[name], value, 'fit budget record')
        lw, lc, ls = (linear[key+'__'+n] for n in ('weights', 'center', 'scale'))
        finite(lw, (25,), np.dtype('float32'), 'linear weights')
        finite(lc, (24,), np.dtype('float32'), 'linear center')
        finite(ls, (24,), np.dtype('float32'), 'linear scale')
        require(np.all(ls == 1) and sum((Fraction(float(v))**2 for v in lw[:-1]), Fraction(0)) <= 1000000, 'exact linear raw cap')
        stats = []
        for name, f, q, y in (('training', ft, tq[:6], ty[:6]), ('validation', fv, vq[:6], vy[:6])):
            saved = predictions[key+'__'+name+'_predictions']
            stats.append(replay(f, q, gate, key, 'context_gate', saved))
            nmse = np.mean((saved.astype(float)-y)**2, axis=1)/np.mean(y*y, axis=1)
            close(row[name+'_nmse'], nmse, 'all saved fit losses')
        require(row['lambda'] >= 0 and 0 <= row['kkt_relative'] <= 1e-7 and row['postcast_shrinks'] >= 0, 'reported solver qualification')
        report.append({'seed': seed, 'arm': arm, **budget, 'prediction_checks': stats})
    return gate, linear, {'source_count': len(source['sources']), 'fit_heads': 54,
        'fit_scalar_predictions': 54*6*(256+128), 'candidate_seal_sha256': sha(output/'CANDIDATES_SEAL.json'),
        'fit_checks': report, 'solver_scope': 'Recorded pre-cast KKT residual checked for admission; unrounded optimizer not archived or refitted.'}


def paired_summary(records):
    result = []
    for condition, arm in itertools.product(CONDS, ARMS):
        gaps = [[records[p, s, condition, arm, 'context_gate']['nmse']-records[p, s, condition, arm, 'linear_cap_1000']['nmse'] for p in POPS] for s in SEEDS]
        means = np.mean(gaps, axis=1)
        result.append({'condition': condition, 'arm': arm, 'per_seed_population_averaged_nmse_change': means.tolist(),
                       'nmse_change_mean': float(means.mean()), 'gate_wins_of_six_seeds': int((means < 0).sum()),
                       'all_twelve_paired_changes': gaps})
    financial = []
    for condition, arm, variant in itertools.product(CONDS, ARMS[1:], VARIANTS):
        means = [np.mean([records[p, s, condition, 'hcsn', variant]['nmse']-records[p, s, condition, arm, variant]['nmse'] for p in POPS]) for s in SEEDS]
        financial.append({'condition': condition, 'comparator': arm, 'variant': variant,
                          'hcsn_minus_comparator_per_seed_nmse': means, 'mean_change': float(np.mean(means)),
                          'hcsn_wins_of_six_seeds': int(np.count_nonzero(np.array(means) < 0))})
    return {'gate_vs_linear_all_nine_arms': result, 'hcsn_vs_all_eight_controls': financial,
            'unit': 'Six encoder seeds paired over the same two test populations; conditions share episodes. No 1512-independent-sample claim.'}


def evaluation_check(output, gate, linear):
    started, evaluation = read(output/'EVALUATION_STARTED.json'), read(output/'EVALUATION.json')
    require(started['candidate_seal_sha256'] == sha(output/'CANDIDATES_SEAL.json') and started['new_populations'] == list(POPS) and started['refit_or_reselection'] is False, 'evaluation began from sealed candidates')
    expected_files = {f'population_{p}.npz' for p in POPS} | {f'predictions_{p}_{s}.npz' for p in POPS for s in SEEDS}
    require(set(evaluation['artifact_sha256']) == expected_files, 'complete evaluation archive coverage')
    pins(output, evaluation['artifact_sha256'])
    records = {(r['population'], r['seed'], r['condition'], r['arm'], r['variant']): r for r in evaluation['rows']}
    require(len(records) == len(evaluation['rows']) == evaluation['head_rows'] == 1512, '1512 unique rows')
    require(set(records) == set(itertools.product(POPS, SEEDS, CONDS, ARMS, VARIANTS)), 'full Cartesian row coverage')
    require(evaluation['encoder_calls'] == 756 and evaluation['refit_or_reselection'] is False and evaluation['actual_device'] == 'NumPy CPU', 'evaluation scope')
    checks = []
    diagnostics = ('mass_error', 'minimum_state', 'mean_events_per_unit', 'drive_saturation_fraction',
                   'maximum_top_edge_mass', 'stored_state_scalars', 'mean_final_refractory')
    for population in POPS:
        query, targets = semantics(np.load(output/f'population_{population}.npz'), 512)
        for seed in SEEDS:
            saved = np.load(output/f'predictions_{population}_{seed}.npz')
            require(set(saved.files) == {'features', 'predictions', 'queries', 'targets'}, 'prediction archive key set')
            finite(saved['features'], (7, 9, 512, 24), np.dtype('float32'), 'all evaluation features')
            finite(saved['predictions'], (7, 9, 2, 512), np.dtype('float32'), 'all evaluation predictions')
            finite(saved['queries'], (7, 512), np.dtype('float32'), 'all evaluation queries')
            finite(saved['targets'], (7, 512), np.dtype('float64'), 'all evaluation targets')
            require(np.array_equal(saved['queries'], query) and np.array_equal(saved['targets'], targets), 'queries from observed inputs, targets from selected content')
            for ci, condition in enumerate(CONDS):
                for ai, arm in enumerate(ARMS):
                    paired_rows = [records[population, seed, condition, arm, v] for v in VARIANTS]
                    require(all(paired_rows[0][d] == paired_rows[1][d] for d in diagnostics), 'one shared encoder diagnostics record')
                    for vi, variant in enumerate(VARIANTS):
                        row, pred = paired_rows[vi], saved['predictions'][ci, ai, vi]
                        check = replay(saved['features'][ci, ai], query[ci], linear if vi == 0 else gate, f'{seed}_{arm}', variant, pred)
                        mse, zero = float(np.mean((pred.astype(float)-targets[ci])**2)), float(np.mean(targets[ci]**2))
                        close([row['mse'], row['zero_mse'], row['nmse']], [mse, zero, mse/zero], 'recomputed test loss')
                        require(all(np.isfinite(row[t]) and row[t] >= 0 for t in ('encoder_seconds', 'setup_seconds', 'head_seconds')), 'timing admission')
                        if vi == 1:
                            require(row['encoder_seconds'] == row['setup_seconds'] == 0, 'shared encoder charged once')
                            for name, value in budgets(gate[f'{seed}_{arm}__weights']).items():
                                close(row[name], value, 'evaluation budget record')
                        if arm != 'tanh':
                            require(0 <= row['mass_error'] <= 1e-4 and row['minimum_state'] >= -1e-7, 'reported probability invariants')
                        delay = (2, 2, 2, 2, 4, 8, 16)[ci]
                        require(row['stored_state_scalars'] == 8*(28 if arm == 'tanh' else 26+delay), 'clock-dependent state geometry')
                        checks.append(check)
    summaries = {(r['condition'], r['arm'], r['variant']): r for r in evaluation['summary']}
    require(len(summaries) == len(evaluation['summary']) == 126, 'complete aggregate coverage')
    for condition, arm, variant in itertools.product(CONDS, ARMS, VARIANTS):
        rows = [records[p, s, condition, arm, variant] for p in POPS for s in SEEDS]
        close([summaries[condition, arm, variant][n] for n in ('mse', 'nmse')], [np.mean([r[n] for r in rows]) for n in ('mse', 'nmse')], 'aggregate replay')
    require(read(output/'SUMMARY.json')['summary'] == evaluation['summary'], 'summary artifact')
    return {'evaluation_rows': len(checks), 'evaluation_scalar_predictions': len(checks)*512,
            'evaluation_sha256': sha(output/'EVALUATION.json'), 'verified_evaluation_artifacts': evaluation['artifact_sha256'],
            'rounding_maxima': {k: max(r[k] for r in checks) for k in checks[0]}, **paired_summary(records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--fit-only', action='store_true')
    parser.add_argument('--qualify-inputs', action='store_true')
    args = parser.parse_args()
    require(not args.report.exists(), 'refusing to overwrite a verification report')
    report = {'passed': True, 'verifier_sha256': sha(Path(__file__)), 'generation_or_fitting_performed': False,
              'scope': 'Saved feature integrity/sharing and independently implemented head arithmetic; no independent PDE replay.',
              'fp32_envelope': {'unit_roundoff': U32, 'gamma128_plus_fp64_gamma128': GAMMA,
                                'assumptions': 'IEEE FP32 normal arithmetic or gradual underflow, no overflow; finite archive values.'}}
    if args.qualify_inputs:
        require(not args.fit_only and args.output is None, 'input qualification cannot access candidate/test output')
        semantics(np.load(OLD/'training_data.npz'), 256)
        semantics(np.load(OLD/'validation_data.npz'), 128)
        report.update(phase='old_input_qualification', fresh_holdout_loaded=False)
    else:
        require(args.output is not None, '--output required for candidate verification')
        gate, linear, fit = fit_check(args.output)
        report.update(fit)
        report.update(phase='fit_only' if args.fit_only else 'complete', fresh_holdout_loaded=not args.fit_only)
        if not args.fit_only:
            report.update(evaluation_check(args.output, gate, linear))
    args.report.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k in ('passed', 'phase', 'fit_heads', 'evaluation_rows', 'fresh_holdout_loaded', 'verifier_sha256')}))


if __name__ == '__main__':
    main()
