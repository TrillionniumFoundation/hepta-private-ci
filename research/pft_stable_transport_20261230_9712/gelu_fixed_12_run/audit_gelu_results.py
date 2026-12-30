"""Read-only frozen GELU result audit; exact Fraction storage budgets, no fitting."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import time
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def same_float(left, right):
    return struct.pack('>d', float(left)) == struct.pack('>d', float(right))


def exact(value):
    return Fraction.from_float(float(value))


def rational(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def read_bound(args):
    for path, digest in [(args.protocol, args.protocol_sha256), (args.source_manifest, args.source_manifest_sha256),
                         (args.fit_dir/'GELU_FIT_SEAL.json', args.fit_seal_sha256),
                         (args.native_result, args.native_result_sha256)]:
        if sha(path) != digest:
            raise ValueError('caller-supplied artifact identity mismatch: '+path.name)
    protocol = json.loads(args.protocol.read_text())
    for item in json.loads(args.source_manifest.read_text())['files']:
        path = (args.source_root/item['path']).resolve()
        path.relative_to(args.source_root.resolve())
        if sha(path) != item['sha256']:
            raise ValueError('frozen source identity mismatch')
    if sha(args.inputs) != protocol['input_sha256'] or sha(args.input_manifest) != protocol['input_manifest_sha256']:
        raise ValueError('original private input identity mismatch')
    manifest = json.loads(args.input_manifest.read_text())
    seal = json.loads((args.fit_dir/'GELU_FIT_SEAL.json').read_text())
    expected = {'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
                'source_manifest_sha256': args.source_manifest_sha256}
    fit_path, archive_path = args.fit_dir/'GELU_F64_RESULTS.json', args.fit_dir/'GELU_CANDIDATES.private.npz'
    if sha(fit_path) != seal['results_sha256'] or sha(archive_path) != seal['candidate_archive_sha256']:
        raise ValueError('fit result or private candidate archive identity mismatch')
    fit, native = json.loads(fit_path.read_text()), json.loads(args.native_result.read_text())
    for artifact in [seal, fit, native]:
        if any(artifact[key] != value for key, value in expected.items()):
            raise ValueError('cross-artifact task binding mismatch')
    if native['fit_seal_sha256'] != args.fit_seal_sha256:
        raise ValueError('native replay is bound to a different fit')
    with np.load(args.inputs, allow_pickle=False) as z:
        inputs = {key: z[key].copy() for key in z.files}
    if set(inputs) != set(manifest['arrays']):
        raise ValueError('original input array coverage mismatch')
    for key, value in inputs.items():
        item = manifest['arrays'][key]
        if (list(value.shape) != item['shape'] or str(value.dtype) != item['dtype']
                or array_sha(value) != item['sha256'] or not np.isfinite(value).all()):
            raise ValueError('original input array identity mismatch: '+key)
    with np.load(archive_path, allow_pickle=False) as z:
        candidates = {key: z[key].copy() for key in z.files}
    return protocol, seal, fit, native, inputs, candidates


def exact_budget(inputs, a1, a3, protocol, radius):
    """All physical differences/products/squared sums are exact dyadic rationals."""
    if a1.dtype != np.float32 or a3.dtype != np.float32 or not np.isfinite(a1).all() or not np.isfinite(a3).all():
        raise ValueError('exported factors must be finite original-format F32 arrays')
    for key in ['a1', 'b1', 'a3', 'b3']:
        old = inputs[key]
        if not np.array_equal(old, old.astype(np.float32).astype(np.float64)):
            raise ValueError('original factor is not exactly F32-representable')
    if a1.shape != inputs['a1'].shape or a3.shape != inputs['a3'].shape:
        raise ValueError('exported factor shape mismatch')
    width = a1.shape[1]
    if a1.shape != (2, width) or a3.shape != (1, width) or inputs['b1'].shape != (4, 2) or inputs['b3'].shape != (1, 1):
        raise ValueError('frozen LoRA layout mismatch')
    da = [[exact(a1[k, j])-exact(inputs['a1'][k, j]) for j in range(width)] for k in range(2)]
    b = [[exact(inputs['b1'][r, k]) for k in range(2)] for r in range(4)]
    body2 = Fraction(0)
    for row in range(4):
        for column in range(width):
            change = b[row][0]*da[0][column]+b[row][1]*da[1][column]
            body2 += change*change
    b3 = exact(inputs['b3'][0, 0])
    head2 = sum((b3*(exact(a3[0, j])-exact(inputs['a3'][0, j])))**2 for j in range(width))
    sb, sh = exact(protocol['body_scale']), exact(protocol['head_scale'])
    if sb <= 0 or sh <= 0:
        raise ValueError('normalization scales must be positive')
    limit_float = radius+protocol['stored_budget_atol']+protocol['stored_budget_rtol']*radius
    limit = exact(limit_float)
    normalized2 = body2/(sb*sb)+head2/(sh*sh)
    bound2 = limit*limit
    witness = {'body_physical_norm_squared': rational(body2), 'head_physical_norm_squared': rational(head2),
        'body_scale': rational(sb), 'head_scale': rational(sh), 'declared_radius': rational(exact(radius)),
        'actual_f64_limit': rational(limit), 'normalized_physical_norm_squared': rational(normalized2),
        'limit_squared': rational(bound2), 'exact_slack': rational(bound2-normalized2),
        'comparison_passed': normalized2 <= bound2}
    return witness, limit_float


def audit_trace(row, protocol):
    trace, checks = row['trace'], []
    structure = len(trace) <= protocol['max_steps']
    accepted, rejected = 0, 0
    for number, iteration in enumerate(trace, 1):
        structure &= iteration['iteration'] == number
        trials = iteration['line_search']
        structure &= [x['power'] for x in trials] == protocol['line_search_powers'][:len(trials)]
        accepted_positions = [j for j, x in enumerate(trials) if x['accepted']]
        structure &= bool(iteration['accepted']) == bool(accepted_positions)
        structure &= not accepted_positions or accepted_positions == [len(trials)-1]
        for trial in trials:
            if not trial['accepted']:
                rejected += 1
                continue
            accepted += 1
            before, after = iteration['before_objective'], trial['actual_objective']
            lower, decrease = trial['analytic_decrease_lower_bound'], trial['actual_decrease']
            finite = all(math.isfinite(x) for x in [before, after, lower, decrease, trial['threshold'], trial['alpha']])
            if not finite:
                raise ValueError('accepted trace contains a nonfinite value')
            expected_threshold = protocol['descent_threshold']*max(1., before)
            checks.append({'iteration': number, 'power': trial['power'],
                'alpha_matches_frozen_power': same_float(trial['alpha'], 2.**(-trial['power'])),
                'threshold_matches_protocol': same_float(trial['threshold'], expected_threshold),
                'recorded_decrease_matches_f64_subtraction': same_float(decrease, before-after),
                'positive_actual_decrease': decrease > 0,
                'lower_exceeds_prescribed_threshold': lower > expected_threshold,
                'lower_le_recorded_actual_decrease': lower <= decrease,
                'lower_le_exact_dyadic_difference_of_reported_objectives': exact(lower) <= exact(before)-exact(after),
                'lower_minus_recorded_actual': lower-decrease})
    structure &= accepted == row['accepted_steps']
    return {'trace_structure_passed': bool(structure), 'accepted_steps': accepted,
        'rejected_line_trials': rejected, 'accepted_step_checks': checks,
        'all_recorded_lower_bounds_passed': all(x['lower_le_recorded_actual_decrease'] for x in checks),
        'all_exact_difference_lower_bounds_passed': all(x['lower_le_exact_dyadic_difference_of_reported_objectives'] for x in checks),
        'all_recorded_acceptance_conditions_passed': all(all(x[key] for key in [
            'alpha_matches_frozen_power', 'threshold_matches_protocol', 'recorded_decrease_matches_f64_subtraction',
            'positive_actual_decrease', 'lower_exceeds_prescribed_threshold']) for x in checks)}


def parser():
    p = argparse.ArgumentParser()
    for name in ['inputs', 'input-manifest', 'protocol', 'source-manifest', 'source-root', 'fit-dir', 'native-result', 'out']:
        p.add_argument('--'+name, type=Path, required=True)
    for name in ['protocol-sha256', 'source-manifest-sha256', 'fit-seal-sha256', 'native-result-sha256']:
        p.add_argument('--'+name, required=True)
    return p


def main():
    args = parser().parse_args(); started = time.perf_counter()
    public_path = args.out/'GELU_INDEPENDENT_AUDIT.json'
    private_path = args.out/'GELU_EXACT_BUDGET_WITNESSES.private.json'
    if public_path.exists() or private_path.exists():
        raise ValueError('preserve existing independent audit')
    protocol, seal, fit, native, inputs, candidates = read_bound(args)
    grid = [(f'{f}_r{r:g}_eta{e:g}', f, r, e) for f in protocol['families'] for r in protocol['radii'] for e in protocol['etas']]
    ids = [x[0] for x in grid]
    coverage = (len(ids) == protocol['candidate_count'] == 12 and len(set(ids)) == 12
        and [x['id'] for x in fit['records']] == ids and [x['id'] for x in native['records']] == ids
        and fit['complete'] and native['complete'] and seal['all_planned_candidates_recorded'] == 12)
    expected_arrays = {row['id']+'__'+key for row in fit['records'] if row['status'] == 'exported'
                       for key in ['u', 'a1', 'a3', 'ideal_logits', 'stored_f64_logits']}
    array_coverage = set(candidates) == expected_arrays
    baseline = native['baseline']
    baseline_hashes = {key: array_sha(inputs[source].astype(np.float32)) for key, source in
        [('h1', 'h1'), ('z', 'native_z'), ('h3', 'captured_h3'), ('logits', 'captured_logits')]}
    baseline_pass = (set(baseline) == {'h1', 'z', 'h3', 'logits'} and native['baseline_all_bitwise_equal']
        and all(x['bitwise_equal'] and x['finite'] and x['max_abs_error'] == 0
                and x['actual_sha256'] == x['captured_sha256'] == baseline_hashes[key] for key, x in baseline.items()))
    by_id = {x['id']: x for x in fit['records']}
    native_by_id = {x['id']: x for x in native['records']}
    rows, witnesses = [], []
    for cid, family, radius, eta in grid:
        public = {'id': cid, 'audit_completed': False}
        rows.append(public)
        try:
            row, nr = by_id[cid], native_by_id[cid]
            public.update(fit_status=row['status'], native_status=nr['status'],
                family_and_grid_match=row['family'] == family and same_float(row['radius'], radius) and same_float(row['eta'], eta),
                fixed_lambda_matches=same_float(row['ridge'], eta*fit['initial_joint_ridge_scale']))
            if row['status'] != 'exported':
                public['reason'] = 'no_exported_factors_to_audit'
                continue
            public['trace'] = audit_trace(row, protocol)
            for name in ['a1', 'a3', 'u']:
                if array_sha(candidates[cid+'__'+name]) != row['candidate_array_sha256'][name]:
                    raise ValueError('candidate array identity mismatch')
            witness, limit = exact_budget(inputs, candidates[cid+'__a1'], candidates[cid+'__a3'], protocol, radius)
            witness.update(id=cid, candidate_array_sha256=row['candidate_array_sha256'])
            witnesses.append(witness)
            storage = row['storage']
            public.update(audit_completed=True, exact_physical_budget_passed=witness['comparison_passed'],
                private_exact_witness_sha256=hashlib.sha256(canonical(witness)).hexdigest(),
                limit_matches_frozen_f64_expression=same_float(storage['stored_budget_limit'], limit),
                floating_budget_flag_agrees_with_exact=storage['stored_budget_passed'] == witness['comparison_passed'],
                candidate_array_sha256=row['candidate_array_sha256'],
                native_replayed_finite=nr['status'] == 'replayed' and nr.get('native_outputs_finite') is True,
                native_budget_flag_matches_exact=nr.get('stored_budget', {}).get('stored_budget_passed') == witness['comparison_passed'])
        except Exception as error:
            public.update(audit_completed=False, error_type=type(error).__name__, reason='independent_candidate_audit_failed')
    completed = [row for row in rows if row['audit_completed']]
    count_matches = (fit['exported_candidates'] == sum(x['status'] == 'exported' for x in fit['records'])
        and fit['failed_candidates'] == sum(x['status'] == 'failed' for x in fit['records'])
        and native['actual_candidate_count'] == len(native['records']) == 12
        and native['planned_candidate_count'] == 12)
    requested = ['family_and_grid_match', 'fixed_lambda_matches', 'exact_physical_budget_passed',
        'limit_matches_frozen_f64_expression', 'floating_budget_flag_agrees_with_exact',
        'native_replayed_finite', 'native_budget_flag_matches_exact']
    records_pass = len(completed) == 12 and all(all(row[key] for key in requested) for row in completed)
    trace_pass = len(completed) == 12 and all(row['trace']['trace_structure_passed'] and row['trace']['all_recorded_lower_bounds_passed']
        and row['trace']['all_recorded_acceptance_conditions_passed'] for row in completed)
    exact_difference_pass = len(completed) == 12 and all(row['trace']['all_exact_difference_lower_bounds_passed'] for row in completed)
    unchanged = (sha(args.inputs) == protocol['input_sha256'] and sha(args.input_manifest) == protocol['input_manifest_sha256']
        and sha(args.protocol) == args.protocol_sha256 and sha(args.source_manifest) == args.source_manifest_sha256
        and sha(args.fit_dir/'GELU_FIT_SEAL.json') == args.fit_seal_sha256
        and sha(args.fit_dir/'GELU_F64_RESULTS.json') == seal['results_sha256']
        and sha(args.fit_dir/'GELU_CANDIDATES.private.npz') == seal['candidate_archive_sha256']
        and sha(args.native_result) == args.native_result_sha256)
    for item in json.loads(args.source_manifest.read_text())['files']:
        unchanged &= sha(args.source_root/item['path']) == item['sha256']
    if not unchanged:
        raise ValueError('audit input or source bytes changed')
    source_sha = sha(Path(__file__))
    private = {'schema': 'hepta.gelu.exact_storage_budget_witnesses.private.v1',
        'audit_source_sha256': source_sha, 'input_sha256': protocol['input_sha256'],
        'candidate_archive_sha256': seal['candidate_archive_sha256'], 'protocol_sha256': args.protocol_sha256,
        'arithmetic': 'Exact Fraction over actual F32 factors and actual F64 protocol-scale/limit dyadics',
        'witnesses': witnesses}
    args.out.mkdir(parents=True, exist_ok=True)
    fd = os.open(private_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(private, stream, indent=2, allow_nan=False); stream.write('\n')
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {'schema': 'hepta.gelu.independent_results_audit.v1', 'complete': True,
        'audit_source_sha256': source_sha, 'protocol_sha256': args.protocol_sha256,
        'source_manifest_sha256': args.source_manifest_sha256, 'input_sha256': protocol['input_sha256'],
        'fit_seal_sha256': args.fit_seal_sha256, 'native_result_sha256': args.native_result_sha256,
        'fit_result_sha256': seal['results_sha256'], 'candidate_archive_sha256': seal['candidate_archive_sha256'],
        'all_twelve_coverage_passed': bool(coverage), 'candidate_array_coverage_passed': array_coverage,
        'reported_counts_match': bool(count_matches), 'baseline_bitwise_finite_hash_binding_passed': bool(baseline_pass),
        'baseline_f32_hashes_independently_recomputed_from_bound_input': baseline_hashes,
        'all_twelve_candidate_checks_passed': bool(records_pass), 'all_reported_accepted_step_checks_passed': bool(trace_pass),
        'additional_exact_difference_of_reported_objectives_check_passed': bool(exact_difference_pass),
        'all_requested_audit_checks_passed': bool(coverage and array_coverage and count_matches and baseline_pass and records_pass and trace_pass),
        'native_report_aggregate_flags': {'finite': native['all_exported_candidates_replayed_finite'],
                                        'stored_budget': native['all_exported_stored_budgets_passed']},
        'records': rows, 'private_witness_file': private_path.name, 'private_witness_sha256': sha(private_path),
        'private_exact_numerators_or_denominators_in_public_report': False,
        'scope': 'Stored-factor physical budgets are exact rational comparisons. Trace inequalities check sealed recorded scalars, not interval enclosures of a neural forward.',
        'per_iteration_ridge_not_recorded': True, 'fixed_lambda_check_scope': 'Per-candidate common formula plus identity of frozen loop source',
        'optimization_steps': 0, 'model_forwards': 0, 'new_selection_performed': False,
        'frozen_inputs_and_sources_unchanged': bool(unchanged),
        'cost': {'wall_seconds_after_import': time.perf_counter()-started,
                 'process_cpu_seconds': usage.ru_utime+usage.ru_stime, 'process_peak_rss_kib': usage.ru_maxrss}}
    public_path.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'complete': True, 'all_requested_audit_checks_passed': result['all_requested_audit_checks_passed'],
        'public_result_sha256': sha(public_path), 'private_witness_sha256': sha(private_path), 'cost': result['cost']}))


if __name__ == '__main__':
    main()
