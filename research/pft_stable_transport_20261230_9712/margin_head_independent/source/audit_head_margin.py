"""Independent exact stored/native margins and primal/dual bounds; no fitting."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import numpy as np

PROTOCOL_SHA = '6c10c21910373baa3f83136584d5a4b8db38c34f6cd7581871e9dbb2572dc1d4'
SOURCE_SHA = '6d0e129784636d080391dfecda1166ad54f5f66af78d9350d7f925389cd7d055'
INPUT_SHA = 'e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592'
INPUT_MANIFEST_SHA = 'd5100e2448079a733856c23e1a584c63e2b8979d19a3f0f1d186a8ce6aaf1fa4'
PRIOR_SMALL_SHA = '3fcbffbe37be4379905030179462de99df5fe34b8354cd16e9572ae73609ceb3'
PRIOR_ONE_ROW_SHA = '8b1e2363aa70eebacf24216ff891b324a90b2dad6a03e699e0fae64f03a755bb'
THRESHOLDS = [('solve_margin', Fraction(1, 512)), ('accept_margin', Fraction(1, 1024))]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def exact(value):
    return value if isinstance(value, Fraction) else Fraction.from_float(float(value))


def fraction_record(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def dot(a, b):
    if len(a) != len(b):
        raise ValueError('dot shape mismatch')
    return sum((x*y for x, y in zip(a, b)), Fraction(0))


def outward(bounds, digits=18):
    lo, hi = bounds
    if lo > hi:
        raise ValueError('reversed interval')
    scale = 10**digits
    low = lo.numerator*scale//lo.denominator
    high = -((-hi.numerator*scale)//hi.denominator)
    def decimal(value):
        s = str(abs(value)).rjust(digits+1, '0')
        return ('-' if value < 0 else '')+s[:-digits]+'.'+s[-digits:]
    low_text, high_text = decimal(low), decimal(high)
    low_float, high_float = float(lo), float(hi)
    if exact(low_float) > lo:
        low_float = math.nextafter(low_float, -math.inf)
    if exact(high_float) < hi:
        high_float = math.nextafter(high_float, math.inf)
    if not (Fraction(low_text) <= lo <= hi <= Fraction(high_text)
            and exact(low_float) <= lo and hi <= exact(high_float)):
        raise ArithmeticError('outward conversion failed')
    return {'lower_decimal': low_text, 'upper_decimal': high_text,
            'lower_binary64': low_float, 'upper_binary64': high_float,
            'decimal_places': digits, 'outward_conversion_verified': True}


def display(value):
    return outward((value, value))


def sqrt_bounds(value, bits=160):
    if value < 0:
        raise ValueError('negative square root')
    numerator = value.numerator << (2*bits)
    a = math.isqrt(numerator//value.denominator)
    b = a if a*a*value.denominator == numerator else a+1
    result = Fraction(a, 1 << bits), Fraction(b, 1 << bits)
    if not result[0]**2 <= value <= result[1]**2:
        raise ArithmeticError('square root enclosure failed')
    return result


def primal_dual(matrix, prior, delta, alpha, threshold):
    margins = [dot(row, [a+b for a, b in zip(prior, delta)]) for row in matrix]
    dual_field = [sum((alpha[i]*matrix[i][j] for i in range(len(matrix))), Fraction(0))
                  for j in range(len(prior))]
    primal = dot(delta, delta)/2
    dual = sum((a*(threshold-dot(row, prior)) for a, row in zip(alpha, matrix)), Fraction(0))
    dual -= dot(dual_field, dual_field)/2
    feasible, dual_feasible = all(v >= threshold for v in margins), all(a >= 0 for a in alpha)
    if feasible and dual_feasible and dual > primal:
        raise ArithmeticError('exact weak duality failed')
    return {'margins': margins, 'dual_field': dual_field, 'primal': primal, 'dual': dual,
            'primal_feasible': feasible, 'dual_feasible': dual_feasible}


def controls():
    f = Fraction
    one = primal_dual([[f(1)]], [f(0)], [f(1)], [f(1)], f(1))
    assert one['primal'] == one['dual'] == f(1, 2)
    invalid = primal_dual([[f(1)]], [f(2)], [f(0)], [f(-1)], f(1))
    assert invalid['primal_feasible'] and not invalid['dual_feasible']
    assert invalid['dual'] > invalid['primal']
    small = primal_dual([[f(1)]], [f(0)], [f(1, 768)], [f(1, 512)], f(1, 1024))
    large = primal_dual([[f(1)]], [f(0)], [f(1, 768)], [f(1, 512)], f(1, 512))
    assert small['primal_feasible'] and not large['primal_feasible']
    signed = primal_dual([[f(-1)]], [f(0)], [f(-1)], [f(1)], f(1))
    assert signed['primal'] == signed['dual'] == f(1, 2)
    trivial = primal_dual([[f(1)]], [f(0)], [f(1)], [f(0)], f(1))
    assert trivial['dual'] == 0 and trivial['primal'] == f(1, 2)
    for v in [f(-7, 3), f(0), f(1, 3), f(9, 10), f(1, 1 << 100)]:
        display(v)
    for v in [f(0), f(1, 4), f(2), f(1, 1 << 100)]:
        outward(sqrt_bounds(v))
    return {'passed': True, 'exact_closed_form_primal_dual': True,
            'negative_multiplier_invalid_lower_bound_control': True,
            'distinct_solve_and_accept_feasibility_control': True,
            'signed_constraint_direction_control': True,
            'zero_dual_does_not_claim_optimality': True,
            'signed_decimal_and_binary64_outward_conversion': True,
            'exact_rational_square_root_enclosures': True}


def read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def bind(args):
    checked = []
    def check(path, expected):
        if sha(path) != expected:
            raise ValueError('bound file changed: '+path.name)
        checked.append((path, expected))
    check(args.inputs, INPUT_SHA)
    check(args.input_manifest, INPUT_MANIFEST_SHA)
    check(args.protocol, PROTOCOL_SHA)
    check(args.source_manifest, SOURCE_SHA)
    check(args.prior_small_audit, PRIOR_SMALL_SHA)
    check(args.prior_one_row_audit, PRIOR_ONE_ROW_SHA)
    protocol = json.loads(args.protocol.read_text())
    if protocol['input_sha256'] != INPUT_SHA or protocol['input_manifest_sha256'] != INPUT_MANIFEST_SHA:
        raise ValueError('protocol input binding mismatch')
    for name, threshold in THRESHOLDS:
        q = protocol['numerical_problem'][name]
        if Fraction(q['numerator'], q['denominator']) != threshold:
            raise ValueError('threshold changed')
    manifest = json.loads(args.source_manifest.read_text())
    for item in manifest['files']:
        relative = Path(item['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('invalid source path')
        path = args.source_root/relative
        if path.is_symlink() or path.stat().st_size != item['bytes']:
            raise ValueError('source file type or size changed')
        check(path, item['sha256'])
    data = read_npz(args.inputs)
    input_manifest = json.loads(args.input_manifest.read_text())
    if set(data) != set(input_manifest['arrays']):
        raise ValueError('input array coverage mismatch')
    for key, value in data.items():
        item = input_manifest['arrays'][key]
        if (list(value.shape) != item['shape'] or str(value.dtype) != item['dtype']
                or array_sha(value) != item['sha256'] or not np.isfinite(value).all()):
            raise ValueError('input array identity mismatch: '+key)
    seal_path = args.construction/'HEAD_MARGIN_CONSTRUCTION_SEAL.json'
    check(seal_path, args.construction_seal_sha256)
    seal = json.loads(seal_path.read_text())
    for key, expected in [('input_sha256', INPUT_SHA), ('protocol_sha256', PROTOCOL_SHA),
                          ('source_manifest_sha256', SOURCE_SHA)]:
        if seal[key] != expected:
            raise ValueError('construction seal binding mismatch')
    expected_files = {'HEAD_MARGIN_CONSTRUCTION_RESULTS.json', 'HEAD_MARGIN_CANDIDATE.private.npz',
                      'HEAD_MARGIN_EXACT_WITNESS.private.json'}
    if len(seal['files']) != 3 or {x['path'] for x in seal['files']} != expected_files:
        raise ValueError('construction output coverage mismatch')
    for item in seal['files']:
        path = args.construction/item['path']
        if path.stat().st_size != item['bytes']:
            raise ValueError('construction output size mismatch')
        check(path, item['sha256'])
    fit = json.loads((args.construction/'HEAD_MARGIN_CONSTRUCTION_RESULTS.json').read_text())
    candidate = read_npz(args.construction/'HEAD_MARGIN_CANDIDATE.private.npz')
    native_path = args.native/'HEAD_MARGIN_NATIVE_RESULTS.json'
    check(native_path, args.native_result_sha256)
    native = json.loads(native_path.read_text())
    for key, expected in [('input_sha256', INPUT_SHA), ('protocol_sha256', PROTOCOL_SHA),
                          ('source_manifest_sha256', SOURCE_SHA),
                          ('construction_seal_sha256', args.construction_seal_sha256)]:
        if native[key] != expected:
            raise ValueError('native identity mismatch')
    check(args.native/'HEAD_MARGIN_NATIVE_ARRAYS.private.npz', native['native_arrays_sha256'])
    check(args.native/'HEAD_MARGIN_NATIVE_WITNESS.private.json', native['native_exact_witness_sha256'])
    actual = read_npz(args.native/'HEAD_MARGIN_NATIVE_ARRAYS.private.npz')
    return protocol, fit, candidate, native, actual, data, checked


def evaluate(fit, candidate, native, actual, data, args):
    if fit.get('status') != 'constructed':
        return {'evaluated': False, 'reason': 'original construction failed; no fallback',
                'all_declared_acceptance_gates_independently_passed': False}, {}
    expected = {'raw_returned_z', 'a3_f32', 'a3_f64', 'alpha', 'delta_f64', 'matrix_f64',
                'constraint_order', 'a3_row_f32', 'original_a3_f32'}
    if set(candidate) != expected:
        raise ValueError('fixed candidate array coverage mismatch')
    h, slots = data['captured_h3'], data['target_slots']
    if h.shape != (6, 7, 768) or slots.shape != (6,) or slots.dtype.kind not in 'iu':
        raise ValueError('fixed feature/target shape changed')
    if np.any(slots < 0) or np.any(slots >= 7):
        raise ValueError('target slot outside group')
    for key in ['captured_h3', 'base_w3', 'a3', 'b3']:
        if not np.array_equal(data[key], data[key].astype(np.float32).astype(np.float64)):
            raise ValueError('not exact promoted F32: '+key)
    new = candidate['a3_f32']
    if (new.shape != (1, 768) or new.dtype != np.float32 or not np.isfinite(new).all()
            or array_sha(new) != fit['candidate_a3_sha256']):
        raise ValueError('candidate F32 factor identity mismatch')
    if (not np.array_equal(candidate['original_a3_f32'].view(np.uint32), data['a3'].astype(np.float32).view(np.uint32))
            or array_sha(candidate['a3_row_f32']) != array_sha(new[0])):
        raise ValueError('candidate row or original snapshot mismatch')
    numerical_a = data['a3'].astype(np.float64)+candidate['delta_f64'][None]/float(data['b3'][0, 0])
    if (array_sha(numerical_a) != array_sha(candidate['a3_f64'])
            or array_sha(numerical_a.astype(np.float32)) != array_sha(new)):
        raise ValueError('declared storage formula mismatch')
    order = [(g, int(t), k) for g, t in enumerate(slots) for k in range(7) if k != t]
    if len(order) != 36 or candidate['constraint_order'].tolist() != [list(x) for x in order]:
        raise ValueError('frozen constraint order mismatch')
    numerical_d = np.stack([h[g, t].astype(np.float64)-h[g, k].astype(np.float64) for g, t, k in order])
    if array_sha(numerical_d) != array_sha(candidate['matrix_f64']):
        raise ValueError('declared numerical feature differences mismatch')
    matrix = [[exact(h[g, t, j])-exact(h[g, k, j]) for j in range(768)] for g, t, k in order]
    b = exact(data['b3'][0, 0])
    if b == 0:
        raise ValueError('original B3 is zero')
    prior = [exact(data['base_w3'][j])+b*exact(data['a3'][0, j]) for j in range(768)]
    delta = [b*(exact(new[0, j])-exact(data['a3'][0, j])) for j in range(768)]
    if (candidate['alpha'].shape != (36,) or candidate['alpha'].dtype != np.float64
            or candidate['raw_returned_z'].shape != (36,) or not np.isfinite(candidate['alpha']).all()
            or not np.isfinite(candidate['raw_returned_z']).all()):
        raise ValueError('raw multipliers are malformed/nonfinite')
    alpha = [exact(x) for x in candidate['alpha']]
    delta_squared, prior_squared = dot(delta, delta), dot(prior, prior)
    margin_results, private_bounds = [], []
    for name, threshold in THRESHOLDS:
        bound = primal_dual(matrix, prior, delta, alpha, threshold)
        valid = bound['primal_feasible'] and bound['dual_feasible']
        gap = bound['primal']-bound['dual']
        margin_results.append({
            'problem': name, 'threshold': str(threshold),
            'stored_primal_feasible': bound['primal_feasible'],
            'stored_satisfied_constraints': sum(x >= threshold for x in bound['margins']),
            'raw_alpha_dual_feasible': bound['dual_feasible'],
            'stored_half_squared_norm': display(bound['primal']),
            'raw_dual_expression': display(bound['dual']),
            'valid_primal_upper_bound': display(bound['primal']) if bound['primal_feasible'] else None,
            'valid_dual_lower_bound': display(bound['dual']) if bound['dual_feasible'] else None,
            'both_bounds_apply_to_same_problem': valid,
            'primal_dual_gap': display(gap) if valid else None,
            'gap_divided_by_stored_primal': display(gap/bound['primal']) if valid and bound['primal'] > 0 else None,
            'stored_norm_over_optimum_norm_upper': outward(sqrt_bounds(bound['primal']/bound['dual']))
                if valid and bound['dual'] > 0 else None,
            'exact_minimum_norm_optimality_proved': bool(valid and gap == 0),
        })
        private_bounds.append({'problem': name, 'threshold': fraction_record(threshold),
                               'stored_primal_feasible': bound['primal_feasible'],
                               'raw_alpha_dual_feasible': bound['dual_feasible'],
                               'primal': fraction_record(bound['primal']), 'dual': fraction_record(bound['dual']),
                               'gap': fraction_record(gap) if valid else None})
    stored_margins = bound['margins']
    source_witness = json.loads((args.construction/'HEAD_MARGIN_EXACT_WITNESS.private.json').read_text())
    read_fraction = lambda x: Fraction(int(x['numerator']), int(x['denominator']))
    source_exact_agrees = ([read_fraction(x) for x in source_witness['margins']] == stored_margins
                          and read_fraction(source_witness['update_norm_squared']) == delta_squared
                          and read_fraction(source_witness['prior_norm_squared']) == prior_squared)
    if not source_exact_agrees:
        raise ValueError('independent exact stored check differs from original witness')
    original_field_hashes_ok = all(array_sha(data[k].astype(np.float32)) == v
                                   for k, v in fit['original_f32_fields'].items())
    baseline = actual.get('baseline_logits')
    baseline_archived = bool(baseline is not None and baseline.shape == (6, 7)
                            and baseline.dtype == np.float32 and np.isfinite(baseline).all()
                            and array_sha(baseline) == array_sha(data['captured_logits'].astype(np.float32)))
    sources = {'h1': 'h1', 'z': 'native_z', 'h3': 'captured_h3', 'logits': 'captured_logits'}
    baseline_receipt = all(
        native['baseline'][key]['finite'] and native['baseline'][key]['bitwise_equal']
        and native['baseline'][key]['actual_sha256'] == native['baseline'][key]['target_sha256']
        == array_sha(data[source].astype(np.float32)) for key, source in sources.items())
    record = native['record']
    logits = actual.get('candidate_logits')
    native_finite = bool(logits is not None and logits.shape == (6, 7) and logits.dtype == np.float32
                         and np.isfinite(logits).all())
    native_identity = bool(native_finite and array_sha(logits) == record.get('native_logits_sha256')
                           and record.get('candidate_a3_sha256') == array_sha(new)
                           and record.get('candidate_equals_sealed_a3'))
    native_margins = ([exact(logits[g, t])-exact(logits[g, k]) for g, t, k in order]
                      if native_finite else None)
    if native_margins is not None:
        original_native_witness = json.loads((args.native/'HEAD_MARGIN_NATIVE_WITNESS.private.json').read_text())
        if [read_fraction(x) for x in original_native_witness['native_margins']] != native_margins:
            raise ValueError('independent native margins differ from original witness')
    accept = Fraction(1, 1024)
    rows = []
    for i, (g, t, k) in enumerate(order):
        row = {'constraint': i, 'group': g, 'target_slot': t, 'competitor_slot': k,
               'exact_stored_margin': display(stored_margins[i]),
               'stored_ge_solve_margin': stored_margins[i] >= Fraction(1, 512),
               'stored_ge_accept_margin': stored_margins[i] >= accept,
               'native_margin': display(native_margins[i]) if native_margins is not None else None,
               'native_ge_solve_margin': native_margins[i] >= Fraction(1, 512) if native_margins is not None else None,
               'native_ge_accept_margin': native_margins[i] >= accept if native_margins is not None else None}
        rows.append(row)
    all_stored = all(v >= accept for v in stored_margins)
    all_native = bool(native_margins is not None and all(v >= accept for v in native_margins))
    preservation = bool(native.get('all_other_fields_unchanged') and record.get('body_h1_z_h3_bitwise_unchanged'))
    scope_ok = bool(fit.get('candidate_id') == record.get('candidate_id') == 'shared_head_margin_f32'
                    and fit['solver']['solver_invocations'] == 1
                    and native.get('native_candidate_replays') == 1 and native.get('native_baseline_replays') == 1
                    and not fit.get('winner_selected') and not native.get('winner_selected'))
    accepted = bool(original_field_hashes_ok and baseline_archived and baseline_receipt and native_identity
                    and preservation and scope_ok and all_stored and all_native)
    if accepted != native['all_declared_acceptance_gates_passed']:
        raise ValueError('independent acceptance differs from original native gate')
    exact_d_gap = max(abs(matrix[i][j]-exact(numerical_d[i, j])) for i in range(36) for j in range(768))
    public = {
        'evaluated': True, 'candidate_id': 'shared_head_margin_f32', 'candidate_count': 1,
        'candidate_a3_sha256': array_sha(new), 'candidate_storage_and_identity_verified': True,
        'constraint_count': 36, 'constraint_order_verified': True, 'constraints': rows,
        'raw_alpha_negative_count': sum(a < 0 for a in alpha),
        'raw_returned_z_negative_count': int(np.sum(candidate['raw_returned_z'] < 0)),
        'raw_multipliers_clipped': False, 'new_dual_or_primal_optimization': False,
        'primal_dual_problems': margin_results,
        'actual_stored_update_squared_norm': display(delta_squared),
        'actual_stored_update_norm': outward(sqrt_bounds(delta_squared)),
        'original_exact_physical_head_squared_norm': display(prior_squared),
        'relative_update_to_original_physical_head': outward(sqrt_bounds(delta_squared/prior_squared)) if prior_squared > 0 else None,
        'minimum_exact_stored_margin': display(min(stored_margins)),
        'minimum_exact_native_margin': display(min(native_margins)) if native_margins is not None else None,
        'maximum_abs_native_vs_stored_margin': display(max(abs(a-b) for a, b in zip(native_margins, stored_margins)))
            if native_margins is not None else None,
        'maximum_abs_exact_feature_difference_vs_f64_matrix': display(exact_d_gap),
        'original_exact_witness_matches_independent_computation': source_exact_agrees,
        'archived_baseline_logits_bitwise_bound': baseline_archived,
        'baseline_h1_z_h3_logit_receipt_hashes_bound': baseline_receipt,
        'native_output_finite': native_finite, 'native_candidate_identity_bound': native_identity,
        'native_fixed_fields_and_hidden_preservation_reported': preservation,
        'full_post_native_weight_and_hidden_buffers_archived': False,
        'preservation_scope': 'Original/candidate A3 bytes and archived logits independently verified. Full hidden/weight buffers rely on sealed executed source and runtime byte checks.',
        'all_native_targets_unique_argmax_exactly': bool(native_margins is not None and all(v > 0 for v in native_margins)),
        'all_36_stored_margins_ge_accept': all_stored, 'all_36_native_margins_ge_accept': all_native,
        'all_declared_acceptance_gates_independently_passed': accepted,
        'original_gate_agrees': True, 'original_solver_status': fit['solver'],
        'original_native_descriptive_metrics': record.get('metrics'),
        'probability_threshold_required': False, 'radius_constraint': None,
        'historical_groups': 6, 'unique_historical_examples': 3, 'holdout': False,
    }
    private = {'candidate_id': public['candidate_id'], 'constraint_order': [list(x) for x in order],
               'exact_stored_margins': [fraction_record(x) for x in stored_margins],
               'exact_native_margins': [fraction_record(x) for x in native_margins] if native_margins is not None else None,
               'actual_stored_update_squared_norm': fraction_record(delta_squared),
               'original_exact_physical_head_squared_norm': fraction_record(prior_squared),
               'raw_alpha_dyadics': [fraction_record(x) for x in alpha],
               'primal_dual_problems': private_bounds,
               'maximum_abs_exact_feature_difference_vs_f64_matrix': fraction_record(exact_d_gap)}
    return public, private


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--controls-only', action='store_true')
    for name in ['inputs', 'input-manifest', 'protocol', 'source-root', 'source-manifest',
                 'construction', 'native', 'prior-small-audit', 'prior-one-row-audit']:
        parser.add_argument('--'+name, type=Path)
    for name in ['construction-seal-sha256', 'native-result-sha256']:
        parser.add_argument('--'+name)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    source_path, source_hash = Path(__file__).resolve(), sha(Path(__file__))
    control_result = controls()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.controls_only:
        target = args.out/'HEAD_MARGIN_INDEPENDENT_CONTROLS.json'
        if target.exists():
            raise ValueError('preserve previous controls receipt')
        output = {'schema': 'hepta.head_margin.independent_controls.v1', 'source_sha256': source_hash,
                  'actual_inputs_read': False, 'controls': control_result}
        target.write_text(json.dumps(output, indent=2)+'\n')
        print(json.dumps({'controls_passed': True, 'sha256': sha(target)}))
        return
    if any(value is None for name, value in vars(args).items() if name != 'controls_only'):
        raise ValueError('all exact-evidence paths and hashes are required')
    public_path = args.out/'HEAD_MARGIN_INDEPENDENT_AUDIT.json'
    private_path = args.out/'HEAD_MARGIN_INDEPENDENT_WITNESS.private.json'
    if public_path.exists() or private_path.exists():
        raise ValueError('preserve previous audit outputs')
    protocol, fit, candidate, native, actual, data, checked = bind(args)
    try:
        public, witness = evaluate(fit, candidate, native, actual, data, args)
    except Exception as error:
        public = {'evaluated': False, 'all_declared_acceptance_gates_independently_passed': False,
                  'error': {'type': type(error).__name__, 'message': str(error)}}
        witness = {}
    immutable = all(sha(path) == expected for path, expected in checked) and sha(source_path) == source_hash
    common = {'input_sha256': INPUT_SHA, 'input_manifest_sha256': INPUT_MANIFEST_SHA,
              'protocol_sha256': PROTOCOL_SHA, 'executed_source_manifest_sha256': SOURCE_SHA,
              'audit_source_sha256': source_hash, 'construction_seal_sha256': args.construction_seal_sha256,
              'construction_result_sha256': sha(args.construction/'HEAD_MARGIN_CONSTRUCTION_RESULTS.json'),
              'candidate_archive_sha256': sha(args.construction/'HEAD_MARGIN_CANDIDATE.private.npz'),
              'native_result_sha256': args.native_result_sha256,
              'native_arrays_sha256': native['native_arrays_sha256']}
    private = {'schema': 'hepta.head_margin.independent_witness.private.v1', **common, 'record': witness}
    fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(private, stream, indent=2, allow_nan=False)
        stream.write('\n')
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {'schema': 'hepta.head_margin.independent_audit.v1', 'complete': True, **common,
              'controls': control_result, 'record': public,
              'private_witness_file': private_path.name, 'private_witness_sha256': sha(private_path),
              'frozen_evidence_unchanged': immutable,
              'previous_small_radius_audit_sha256': PRIOR_SMALL_SHA,
              'previous_small_radius_audit_total_flag_preserved_false': True,
              'previous_small_radius_step_comparisons_preserved': '68/70 strict lower comparisons; two failures retained',
              'previous_one_row_audit_sha256': PRIOR_ONE_ROW_SHA,
              'previous_one_row_threshold_counts_preserved': '12 at least 9/10 and 12 below 9/10',
              'optimizer_invocations': 0, 'model_forwards': 0, 'candidate_changes': 0,
              'cost': {'wall_seconds_after_import': time.perf_counter()-started,
                       'process_cpu_seconds': usage.ru_utime+usage.ru_stime, 'peak_rss_kib': usage.ru_maxrss}}
    if not immutable:
        result['record']['all_declared_acceptance_gates_independently_passed'] = False
    public_path.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'evaluated': public['evaluated'],
                      'all_declared_acceptance_gates_independently_passed': public['all_declared_acceptance_gates_independently_passed'],
                      'public_sha256': sha(public_path), 'private_sha256': sha(private_path), 'cost': result['cost']}))


if __name__ == '__main__':
    main()
