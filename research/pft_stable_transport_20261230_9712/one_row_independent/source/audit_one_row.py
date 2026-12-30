"""Independent stored-row/native-array audit; no construction or model execution."""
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

HERE = Path(__file__).resolve().parent
HELPER_SHA = '68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6'
if hashlib.sha256((HERE/'rational_gelu_intervals.py').read_bytes()).hexdigest() != HELPER_SHA:
    raise ValueError('rational helper identity changed')
import rational_gelu_intervals as ri

CHOICES = ['largest_positive_head', 'most_negative_head']
PROFILES = ['float32', 'float16']


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def array_sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def exact(x): return ri.exact(x)
def fraction_record(x): return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
def interval_record(x): return {'lower': fraction_record(x[0]), 'upper': fraction_record(x[1])}
def canonical(x): return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def public_interval(bounds, digits=18):
    if bounds[0] > bounds[1]: raise ValueError('reversed interval')
    out = {'decimal_places': digits, 'outward_conversion_verified': True}
    for upper, x in zip([False, True], bounds, strict=True):
        scale = 10**digits
        n = -((-x.numerator*scale)//x.denominator) if upper else (x.numerator*scale)//x.denominator
        s = str(abs(n)).rjust(digits+1, '0'); value = ('-' if n < 0 else '')+s[:-digits]+'.'+s[-digits:]
        f = float(x)
        if not math.isfinite(f): raise ValueError('nonfinite public conversion')
        if (exact(f) < x) if upper else (exact(f) > x): f = math.nextafter(f, math.inf if upper else -math.inf)
        if not (Fraction(value) >= x and exact(f) >= x if upper else Fraction(value) <= x and exact(f) <= x):
            raise ArithmeticError('public conversion rounded inward')
        prefix = 'upper' if upper else 'lower'; out[prefix+'_decimal'], out[prefix+'_binary64'] = value, f
    return out


def negative_exp_bounds(a):
    a = exact(a)
    if a < 0: raise ValueError('negative-exponential argument must be nonnegative')
    if a >= 128:
        power = min(a.numerator//a.denominator, 100000)
        bounds = Fraction(0), Fraction(1, 1 << power)  # e > 2 gives exp(-a) <= 2^-floor(a).
    else:
        lo, hi = ri._exp_negative_bounds(a)
        bounds = max(Fraction(0), lo), min(Fraction(1), hi)
    return ri.outward_bounds(bounds)


def target_probability(scores, target):
    values = [exact(x) for x in scores]; peak = max(values)
    terms = [negative_exp_bounds(peak-x) for x in values]
    numerator = terms[target]
    other_lo = sum((x[0] for j, x in enumerate(terms) if j != target), Fraction(0))
    other_hi = sum((x[1] for j, x in enumerate(terms) if j != target), Fraction(0))
    return numerator[0]/(numerator[0]+other_hi), numerator[1]/(numerator[1]+other_lo)


def verify_controls():
    if not __debug__: raise ValueError('controls require enabled assertions')
    assert negative_exp_bounds(0) == (1, 1)
    for x in [Fraction(1, 2), Fraction(1)]:
        lo, hi = negative_exp_bounds(x)
        assert 1-x <= lo <= hi <= 1/(1+x)
    assert target_probability([0]*7, 0) == (Fraction(1, 7),)*2
    assert Fraction(1, 8) != target_probability([0]*7, 0)[0]  # Wrong denominator duplicates the target term.
    above, below = target_probability([4]+[0]*6, 0), target_probability([3]+[0]*6, 0)
    assert above[0] > Fraction(9, 10) and below[1] < Fraction(9, 10)
    assert sum(Fraction(4**n, math.factorial(n)) for n in range(11)) > 54
    assert target_probability([0, 4]+[0]*5, 0)[1] < Fraction(1, 2)
    assert target_probability([4]+[0]*6, 0) == target_probability([21]+[17]*6, 0)
    assert Fraction(9, 10) != exact(.9)  # Threshold is exact 9/10, not the F64 spelling.
    for x in [Fraction(1, 10), Fraction(-1, 7)]: public_interval((x, x))
    tiny = np.array([[.5, -.25], [2.**-24, 0.], [.125, .25], [0., -.5], [1., .5]], dtype=np.float64)
    fixture = {'base_w1': tiny, 'b1': np.array([[1., 0.], [0., 1.], [.5, -.5], [1., 1.]]),
               'a1': np.array([[.125, .25], [-.5, .125]])}
    manual = Fraction(0)
    for row in range(5):
        for col in range(2):
            value = exact(tiny[row, col])
            if row < 4: value += sum(exact(fixture['b1'][row, k])*exact(fixture['a1'][k, col]) for k in range(2))
            manual += value*value
    assert full_body_squared_norm(fixture) == manual
    return {'passed': True, 'uniform_probability_exact': True, 'duplicated_target_denominator_negative_control': True,
        'above_and_below_exact_nine_tenths_controls': True, 'positive_series_lower_control_for_exp4': True,
        'nonargmax_target_and_common_shift_controls': True, 'f64_threshold_is_not_exact_nine_tenths': True,
        'signed_outward_conversion_controls': True, 'integer_f16_full_body_norm_matches_fraction_oracle': True}


def frozen_choices(head):
    values = [exact(x) for x in head]
    positive = [i for i in range(4, len(values)) if values[i] > 0]
    negative = [i for i in range(4, len(values)) if values[i] < 0]
    return {CHOICES[0]: min(positive, key=lambda j: (-values[j], j)) if positive else None,
            CHOICES[1]: min(negative, key=lambda j: (values[j], j)) if negative else None}


def load_npz(path):
    with np.load(path, allow_pickle=False) as z: return {key: z[key].copy() for key in z.files}


def bind(args):
    for path, digest in [(args.protocol, args.protocol_sha256), (args.source_manifest, args.source_manifest_sha256),
        (args.construction/'ONE_ROW_CONSTRUCTION_SEAL.json', args.construction_seal_sha256),
        (args.native/'ONE_ROW_NATIVE_RESULTS.json', args.native_result_sha256)]:
        if sha(path) != digest: raise ValueError('caller-supplied identity mismatch: '+path.name)
    protocol = json.loads(args.protocol.read_text())
    for item in json.loads(args.source_manifest.read_text())['files']:
        path = (args.source_root/item['path']).resolve(); path.relative_to(args.source_root.resolve())
        if sha(path) != item['sha256'] or path.stat().st_size != item['bytes']: raise ValueError('sealed source changed')
    if sha(args.inputs) != protocol['input_sha256'] or sha(args.input_manifest) != protocol['input_manifest_sha256']:
        raise ValueError('original input binding changed')
    manifest = json.loads(args.input_manifest.read_text()); data = load_npz(args.inputs)
    if set(data) != set(manifest['arrays']): raise ValueError('original array coverage mismatch')
    for key, value in data.items():
        spec = manifest['arrays'][key]
        if (list(value.shape) != spec['shape'] or str(value.dtype) != spec['dtype']
                or array_sha(value) != spec['sha256'] or not np.isfinite(value).all()): raise ValueError('original array changed')
    seal = json.loads((args.construction/'ONE_ROW_CONSTRUCTION_SEAL.json').read_text())
    bound = {'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
             'source_manifest_sha256': args.source_manifest_sha256}
    files = [('ONE_ROW_CONSTRUCTION_RESULTS.json', 'results_sha256'), ('ONE_ROW_CANDIDATES.private.npz', 'candidate_archive_sha256'),
             ('ONE_ROW_CANDIDATE_MANIFEST.json', 'candidate_manifest_sha256')]
    for name, field in files:
        if sha(args.construction/name) != seal[field]: raise ValueError('sealed construction output changed')
    fit = json.loads((args.construction/'ONE_ROW_CONSTRUCTION_RESULTS.json').read_text())
    native = json.loads((args.native/'ONE_ROW_NATIVE_RESULTS.json').read_text())
    if any(any(obj[key] != expected for key, expected in bound.items()) for obj in [seal, fit, native]):
        raise ValueError('cross-artifact binding mismatch')
    if native['construction_seal_sha256'] != args.construction_seal_sha256: raise ValueError('native seal binding mismatch')
    if sha(args.native/'ONE_ROW_NATIVE_ARRAYS.private.npz') != native['native_arrays_sha256']: raise ValueError('native arrays changed')
    return protocol, seal, fit, native, data, load_npz(args.construction/'ONE_ROW_CANDIDATES.private.npz'), load_npz(args.native/'ONE_ROW_NATIVE_ARRAYS.private.npz')


def full_body_squared_norm(data):
    base = data['base_w1']
    if not np.array_equal(base.astype(np.float16).astype(np.float64), base):
        raise ValueError('original base is not exactly represented by its source F16 format')
    integers = np.ldexp(base, 24).astype(np.int64)
    total = Fraction(sum(int(x)**2 for x in integers.ravel()), 1 << 48)
    for row in range(4):
        merged = [exact(base[row, col])+sum(exact(data['b1'][row, k])*exact(data['a1'][k, col]) for k in range(2))
                  for col in range(base.shape[1])]
        total += sum(x*x for x in merged)-Fraction(sum(int(x)**2 for x in integers[row]), 1 << 48)
    return total


def parser():
    p = argparse.ArgumentParser()
    for name in ['inputs', 'input-manifest', 'protocol', 'source-manifest', 'source-root', 'construction', 'native', 'out']:
        p.add_argument('--'+name, type=Path, required=True)
    for name in ['protocol-sha256', 'source-manifest-sha256', 'construction-seal-sha256', 'native-result-sha256']:
        p.add_argument('--'+name, required=True)
    return p


def main():
    args = parser().parse_args(); started = time.perf_counter(); source_sha = sha(Path(__file__))
    public_path, private_path = args.out/'ONE_ROW_INDEPENDENT_AUDIT.json', args.out/'ONE_ROW_PROBABILITY_WITNESSES.private.json'
    if public_path.exists() or private_path.exists(): raise ValueError('preserve previous independent results')
    controls = verify_controls()
    protocol, seal, fit, native, data, candidates, actuals = bind(args)
    ids = [c+'_'+p for c in CHOICES for p in PROFILES]
    coverage = (fit['complete'] and native['complete'] and seal['planned_profiles'] == 4
                and [x['id'] for x in fit['records']] == ids and [x['id'] for x in native['records']] == ids)
    expected_array_keys = {choice+'__'+key for choice in CHOICES for key in [
        'delta', 'gauge', 'y', 'zstar', 'initial_lower_residual', 'initial_upper_residual', 'final_lower_residual',
        'final_upper_residual', 'final_width', 'row_index', 'new_row64', 'original_row_f64', 'original_row_f32', 'original_row_f16']}
    expected_array_keys |= {cid+'__'+key for cid in ids for key in ['stored_row', 'reloaded_f32', 'stored_f64_logits']}
    native_keys = {'baseline_logits'} | {cid+'__'+key for cid in ids for key in ['logits', 'selected_z']}
    complete_array_coverage = set(candidates) == expected_array_keys and set(actuals) == native_keys
    cm = json.loads((args.construction/'ONE_ROW_CANDIDATE_MANIFEST.json').read_text())
    candidate_manifest_matches = (cm['candidate_archive_sha256'] == seal['candidate_archive_sha256']
        and [x['id'] for x in cm['profiles']] == ids
        and all(all(item.get(key) == value for key, value in entry.items()) for item, entry in zip(fit['records'], cm['profiles'], strict=True)))
    choices = frozen_choices(data['head'])
    exact_merged_head = [exact(w)+exact(data['b3'][0, 0])*exact(a) for w, a in zip(data['base_w3'], data['a3'][0], strict=True)]
    choices_agree = choices == frozen_choices(exact_merged_head)
    baseline_hashes = {key: array_sha(data[source].astype(np.float32)) for key, source in
        [('h1', 'h1'), ('z', 'native_z'), ('h3', 'captured_h3'), ('logits', 'captured_logits')]}
    baseline_pass = (native['baseline_all_bitwise_equal'] and set(native['baseline']) == set(baseline_hashes)
        and all(x['bitwise_equal'] and x['finite'] and x['actual_sha256'] == x['target_sha256'] == baseline_hashes[key]
                for key, x in native['baseline'].items()))
    baseline_array_pass = (actuals['baseline_logits'].dtype == np.float32
        and array_sha(actuals['baseline_logits']) == baseline_hashes['logits'])
    fixed_names = ['base_ln_weight', 'base_ln_bias', 'base_w1', 'base_b1', 'a1', 'b1', 'base_w3', 'base_b3', 'a3', 'b3']
    fixed_hashes = {key: array_sha(data[key].astype(np.float32)) for key in fixed_names}
    body2, sb2 = full_body_squared_norm(data), exact(data['body_scale'])**2
    construction_flags = []
    for item in fit['constructions']:
        y = candidates[item['choice']+'__y']
        minimum = min(exact(x) for x in y.ravel())
        construction_flags.append({'choice': item['choice'], 'reported_computed_y_ge_one': item['computed_y_ge_one'],
            'exact_comparison_of_stored_y_ge_one': minimum >= 1, 'minimum_stored_y': public_interval((minimum, minimum)),
            'flag_matches_stored_y': item['computed_y_ge_one'] == (minimum >= 1),
            'floating_bracket_checks_reported': item['floating_bracket_checks_passed'], 'brackets_claimed_as_rigorous_real_intervals': False})
    rows, witnesses = [], []; nrows = {x['id']: x for x in native['records']}
    for item in fit['records']:
        cid = item['id']; report = {'id': cid, 'status': 'unresolved'}; rows.append(report)
        try:
            n = nrows[cid]; j = choices[item['choice']]
            if (cid != item['choice']+'_'+item['profile'] or n['choice'] != item['choice'] or n['profile'] != item['profile']
                    or item['stored_row_npz_key'] != cid+'__stored_row' or item['reloaded_f32_npz_key'] != cid+'__reloaded_f32'):
                raise ValueError('four-profile metadata identity mismatch')
            if item['status'] != 'stored' or n['status'] != 'replayed': raise ValueError('candidate unavailable for native audit')
            if j is None or j < 4 or item['row_index'] != j or n['row_index'] != j: raise ValueError('frozen row choice mismatch')
            stored, reloaded = candidates[item['stored_row_npz_key']], candidates[item['reloaded_f32_npz_key']]
            if stored.shape != (768,) or str(stored.dtype) != item['profile'] or reloaded.dtype != np.float32 or reloaded.shape != (768,):
                raise ValueError('candidate row storage layout mismatch')
            if array_sha(stored) != item['stored_row_sha256'] or array_sha(reloaded) != item['reloaded_f32_sha256']:
                raise ValueError('candidate row hash mismatch')
            if not np.array_equal(stored.astype(np.float32).view(np.uint32), reloaded.view(np.uint32)):
                raise ValueError('stored-to-native reload mismatch')
            original = data['base_w1'][j]
            for suffix, dtype in [('f64', np.float64), ('f32', np.float32), ('f16', np.float16)]:
                expected = original.astype(dtype); archived = candidates[item['choice']+'__original_row_'+suffix]
                if archived.dtype != expected.dtype or array_sha(archived) != array_sha(expected): raise ValueError('original row bytes mismatch')
            row64 = candidates[item['choice']+'__new_row64']
            index = candidates[item['choice']+'__row_index']
            if index.shape != () or index.dtype != np.int64 or int(index) != j or row64.shape != (768,) or row64.dtype != np.float64:
                raise ValueError('archived row index or F64 construction layout mismatch')
            if not np.array_equal((original+candidates[item['choice']+'__delta']).view(np.uint64), row64.view(np.uint64)):
                raise ValueError('original-plus-delta construction bytes mismatch')
            if not np.array_equal(row64.astype(item['profile']).view(np.uint8), stored.view(np.uint8)):
                raise ValueError('declared storage conversion mismatch')
            if array_sha(reloaded) != n['native_row_sha256'] or array_sha(original.astype(np.float32)) != item['original_f32_sha256']:
                raise ValueError('native row binding mismatch')
            unchanged = np.ones(768, dtype=bool); unchanged[j] = False
            rebuilt = data['base_w1'].astype(np.float32); before_other = array_sha(rebuilt[unchanged]); rebuilt[j] = reloaded
            other_bytes_pass = array_sha(rebuilt[unchanged]) == before_other
            logits, zs = actuals[cid+'__logits'], actuals[cid+'__selected_z']
            if logits.shape != (6, 7) or logits.dtype != np.float32 or zs.shape != (6, 7) or zs.dtype != np.float32:
                raise ValueError('native array layout mismatch')
            if array_sha(logits) != n['native_logits_sha256'] or not all(np.isfinite(x).all() for x in [stored, reloaded, logits, zs]):
                raise ValueError('native identity or finite condition failed')
            reference = candidates[cid+'__stored_f64_logits']
            if reference.shape != (6, 7) or reference.dtype != np.float64 or not np.isfinite(reference).all():
                raise ValueError('stored F64 reference layout mismatch')
            gap = max(abs(exact(x)-exact(y)) for x, y in zip(logits.ravel(), reference.ravel(), strict=True))
            changes = [exact(x)-exact(y) for x, y in zip(reloaded, original, strict=True)]
            norm2 = sum(x*x for x in changes); old2 = sum(exact(x)**2 for x in original)
            norm_bounds = ri.sqrt_bounds(norm2)
            groups, private_groups = [], []
            for g, slot_value in enumerate(data['target_slots']):
                slot = int(slot_value); values = [exact(x) for x in logits[g]]
                predicted = max(range(7), key=lambda k: values[k]); margin = min(values[slot]-value for k, value in enumerate(values) if k != slot)
                probability = target_probability(values, slot)
                threshold = 'at_least_exact_0_9' if probability[0] >= Fraction(9, 10) else ('strictly_below_exact_0_9' if probability[1] < Fraction(9, 10) else 'unresolved')
                groups.append({'group': g, 'target_slot': slot, 'argmax_slot': predicted, 'target_unique_argmax': margin > 0,
                    'matches_native_reported_argmax': predicted == n['native_metrics']['argmax_slots'][g],
                    'minimum_target_margin': public_interval((margin, margin)), 'target_probability': public_interval(probability),
                    'exact_0_9_threshold_status': threshold})
                private_groups.append({'group': g, 'target_slot': slot, 'minimum_target_margin': fraction_record(margin),
                    'target_probability_interval': interval_record(probability), 'native_logits': [fraction_record(x) for x in values]})
            witness = {'id': cid, 'row_index': j, 'stored_row_sha256': item['stored_row_sha256'],
                'native_logits_sha256': n['native_logits_sha256'], 'row_update_norm_squared': fraction_record(norm2),
                'original_row_norm_squared': fraction_record(old2), 'original_exact_merged_full_body_norm_squared': fraction_record(body2),
                'previous_four_row_scale_squared': fraction_record(sb2), 'max_abs_native_vs_stored_f64': fraction_record(gap), 'groups': private_groups}
            witnesses.append(witness)
            report.update(status='audited', row_index=j, storage_profile=item['profile'], row_bytes=stored.nbytes,
                selected_row_bytes_verified=True, fixed_row_choice_verified=True, original_row_snapshots_verified=True,
                declared_candidate_other_base_rows_bitwise_equal=other_bytes_pass, untouched_base_rows_sha256=before_other,
                native_other_base_rows_unchanged_reported=n['other_base_rows_unchanged'], native_finite_verified=True,
                update_norm=public_interval(norm_bounds), relative_to_original_row=public_interval(ri.sqrt_bounds(norm2/old2)) if old2 else None,
                relative_to_original_exact_merged_body=public_interval(ri.sqrt_bounds(norm2/body2)),
                relative_to_previous_four_row_scale=public_interval(ri.sqrt_bounds(norm2/sb2)), radius_constraint=None,
                reported_construction_update_norm=item['row_update_frobenius_norm'], reported_native_update_norm=n['row_update_frobenius_norm'],
                reported_native_norm_minus_exact_norm=public_interval((exact(n['row_update_frobenius_norm'])-norm_bounds[1], exact(n['row_update_frobenius_norm'])-norm_bounds[0])),
                max_abs_native_vs_stored_f64=public_interval((gap, gap)), reported_native_vs_f64_gap=n['max_abs_native_vs_stored_f64'],
                reported_gap_equals_exact_dyadic_gap=exact(n['max_abs_native_vs_stored_f64']) == gap,
                native_target_unique_argmax_groups=sum(x['target_unique_argmax'] for x in groups),
                native_reported_correct_groups=n['native_metrics']['correct_groups'], groups=groups,
                probability_threshold_counts={key: sum(x['exact_0_9_threshold_status'] == key for x in groups)
                    for key in ['at_least_exact_0_9', 'strictly_below_exact_0_9', 'unresolved']},
                private_witness_sha256=hashlib.sha256(canonical(witness)).hexdigest())
        except Exception as error:
            report.update(error_type=type(error).__name__, reason='independent_row_audit_unresolved')
            witnesses.append({'id': cid, 'status': 'unresolved', 'error_type': type(error).__name__, 'error': str(error)})
    audited = [row for row in rows if row['status'] == 'audited']
    core_pass = (len(audited) == 4 and coverage and complete_array_coverage and candidate_manifest_matches
        and baseline_pass and baseline_array_pass and native['fixed_base_biases_and_lora_unchanged']
        and all(row['selected_row_bytes_verified'] and row['declared_candidate_other_base_rows_bitwise_equal']
            and row['native_other_base_rows_unchanged_reported'] and row['native_finite_verified'] for row in audited))
    unchanged_paths = [(args.inputs, protocol['input_sha256']), (args.input_manifest, protocol['input_manifest_sha256']),
        (args.protocol, args.protocol_sha256), (args.source_manifest, args.source_manifest_sha256),
        (args.construction/'ONE_ROW_CONSTRUCTION_SEAL.json', args.construction_seal_sha256),
        (args.construction/'ONE_ROW_CONSTRUCTION_RESULTS.json', seal['results_sha256']),
        (args.construction/'ONE_ROW_CANDIDATES.private.npz', seal['candidate_archive_sha256']),
        (args.construction/'ONE_ROW_CANDIDATE_MANIFEST.json', seal['candidate_manifest_sha256']),
        (args.native/'ONE_ROW_NATIVE_RESULTS.json', args.native_result_sha256),
        (args.native/'ONE_ROW_NATIVE_ARRAYS.private.npz', native['native_arrays_sha256']),
        (HERE/'rational_gelu_intervals.py', HELPER_SHA), (Path(__file__), source_sha)]
    unchanged = all(sha(path) == digest for path, digest in unchanged_paths)
    for item in json.loads(args.source_manifest.read_text())['files']:
        unchanged &= sha(args.source_root/item['path']) == item['sha256']
    if not unchanged: raise ValueError('original evidence changed during independent audit')
    args.out.mkdir(parents=True, exist_ok=True)
    private = {'schema': 'hepta.one_row.independent_witnesses.private.v1', 'audit_source_sha256': source_sha,
        'input_sha256': protocol['input_sha256'], 'candidate_archive_sha256': seal['candidate_archive_sha256'],
        'native_arrays_sha256': native['native_arrays_sha256'], 'records': witnesses}
    fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream: json.dump(private, stream, indent=2, allow_nan=False); stream.write('\n')
    probability_counts = {key: sum(row['probability_threshold_counts'][key] for row in audited)
        for key in ['at_least_exact_0_9', 'strictly_below_exact_0_9', 'unresolved']}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {'schema': 'hepta.one_row.independent_audit.v1', 'complete': True, 'audit_source_sha256': source_sha,
        'helper_sha256': HELPER_SHA, 'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
        'source_manifest_sha256': args.source_manifest_sha256, 'construction_seal_sha256': args.construction_seal_sha256,
        'construction_result_sha256': seal['results_sha256'], 'candidate_archive_sha256': seal['candidate_archive_sha256'],
        'native_result_sha256': args.native_result_sha256, 'native_arrays_sha256': native['native_arrays_sha256'],
        'all_four_coverage_passed': bool(coverage), 'complete_array_coverage_passed': complete_array_coverage,
        'candidate_manifest_matches_records': candidate_manifest_matches, 'fixed_row_choices': choices,
        'exact_stored_real_head_extrema_agree_with_frozen_f64_choices': choices_agree,
        'baseline_receipt_hashes_bitwise_finite_bound': bool(baseline_pass), 'archived_baseline_logits_bitwise_bound': bool(baseline_array_pass),
        'original_fixed_field_f32_sha256': fixed_hashes,
        'native_fixed_fields_unchanged_reported': native['fixed_base_biases_and_lora_unchanged'],
        'full_native_after_weight_buffers_archived': False,
        'preservation_evidence_scope': 'Declared one-row buffers reconstructed independently; native preservation also relies on sealed executed source and its runtime byte-comparison flags. Full post-native weight buffers are not archived.',
        'construction_floating_flags': construction_flags, 'controls': controls, 'records': rows,
        'all_four_identity_storage_and_native_binding_checks_passed': bool(core_pass),
        'all_24_target_unique_argmax_proved_from_native_f32_bits': len(audited) == 4 and all(row['native_target_unique_argmax_groups'] == 6 for row in audited),
        'probability_threshold_counts': probability_counts, 'all_24_probabilities_at_least_exact_0_9': probability_counts['at_least_exact_0_9'] == 24,
        'probability_scope': 'Real softmax of the archived native F32 logits, using exact dyadic differences and rational exp(-nonnegative margin) bounds. Not a proof that a separately rounded Torch softmax reaches 0.9.',
        'threshold': 'exact rational 9/10', 'radius_constraint': None, 'new_support_is_original_base_row_j_ge_4': True,
        'previous_radius_limited_failures_unchanged': True, 'historical_groups': 6, 'unique_historical_examples': 3, 'holdout': False,
        'private_witness_file': private_path.name, 'private_witness_sha256': sha(private_path),
        'optimizer_steps': 0, 'model_forwards': 0, 'winner_selected': False, 'frozen_evidence_unchanged': bool(unchanged),
        'cost': {'wall_seconds_after_import': time.perf_counter()-started, 'process_cpu_seconds': usage.ru_utime+usage.ru_stime,
                 'peak_rss_kib': usage.ru_maxrss}}
    public_path.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'complete': True, 'core_checks': bool(core_pass), 'all_24_argmax': result['all_24_target_unique_argmax_proved_from_native_f32_bits'],
        'probability_threshold_counts': probability_counts, 'public_sha256': sha(public_path), 'private_sha256': sha(private_path), 'cost': result['cost']}))


if __name__ == '__main__': main()
