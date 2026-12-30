"""Read sealed F32 outputs; no model, candidate construction or optimization."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import numpy as np
import rational_gelu_intervals as ri

PARAMETERS = ('base_ln_weight', 'base_ln_bias', 'base_w1', 'base_b1', 'a1', 'b1', 'base_w3', 'base_b3', 'a3', 'b3')
INPUT_SHA = 'e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592'
MANIFEST_SHA = 'baa0fbeed5fd4f1936d24f6661abc5667dd3abe89cf9078aee42b710d526086d'
PROTOCOL_SHA = '9709eabd44f3a86ce0c33b37dc62281e6294b917f2fdeb9a8cf5e28dc73029a0'
SEAL_SHA = '3291a8157575f1b01fa2172b6d530f6da6d7e6a88f2122ba799d101ad45ead95'
NATIVE_SHA = '0938cb3e0c6087825e166c02083b272c562b8567fafe531792646eb5b9dd4617'
PARAMETER_SHA = 'c9f58184a2b48bbfe9906c1b3b5cc66c948bbe295d02f877c1263011952e4b1a'
HELPER_SHA = '68b6d5e3aabb6a446dfbd5adad132055331586df2c176f4e53cde4563f6a7dd6'
OLD_AUDIT_SHA = '3fcbffbe37be4379905030179462de99df5fe34b8354cd16e9572ae73609ceb3'

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def array_sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def same_bytes(a, b): return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()
def records(arrays):
    return {k: {'shape': list(a.shape), 'dtype': str(a.dtype), 'sha256': array_sha(a)} for k, a in sorted(arrays.items())}
def load_npz(path):
    with np.load(path, allow_pickle=False) as z: return {k: z[k].copy() for k in z.files}
def encode(value):
    if isinstance(value, F): return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, dict): return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [encode(v) for v in value]
    if isinstance(value, np.generic): return value.item()
    return value
def write(path, value, private=False):
    blob = (json.dumps(encode(value), indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o644)
    with os.fdopen(fd, 'wb') as stream: stream.write(blob)

def decimal_bounds(lo, hi=None):
    hi = lo if hi is None else hi; scale = 10**18
    low = lo.numerator*scale//lo.denominator
    high = -((-hi.numerator*scale)//hi.denominator)
    def text(n):
        body = str(abs(n)).rjust(19, '0')
        return ('-' if n < 0 else '')+body[:-18]+'.'+body[-18:]
    assert F(low, scale) <= lo <= hi <= F(high, scale)
    return {'lower_decimal': text(low), 'upper_decimal': text(high), 'outward_verified': True}

def exp_negative(a):
    if a < 0: raise ValueError('nonnegative exponential argument required')
    if a > 128: return F(0), F(1, 1 << min(4096, a.numerator//a.denominator))
    lo, hi = ri._exp_negative_bounds(a)
    return max(F(0), lo), max(F(0), hi)

def probability_bounds(logits, target):
    if not len(logits) or type(target) is not int or not 0 <= target < len(logits):
        raise ValueError('probability row or target invalid')
    values = [v if isinstance(v, F) else F(float(v)) for v in logits]
    maximum = max(values)
    intervals = [exp_negative(maximum-v) for v in values]
    low, high = intervals[target]
    other_low = sum((v[0] for i, v in enumerate(intervals) if i != target), F(0))
    other_high = sum((v[1] for i, v in enumerate(intervals) if i != target), F(0))
    lower, upper = low/(low+other_high), high/(high+other_low)
    if not 0 <= lower <= upper <= 1: raise ArithmeticError('probability enclosure failed')
    margins = [values[target]-v for i, v in enumerate(values) if i != target]
    return {'probability': (lower, upper), 'margins': margins,
            'unique_target_argmax': all(v > 0 for v in margins),
            'probability_ge_nine_tenths': lower >= F(9, 10),
            'probability_below_nine_tenths': upper < F(9, 10)}

def f32_integers(a):
    if a.dtype != np.float32 or not np.isfinite(a).all(): raise ValueError('finite F32 required')
    bits = np.ascontiguousarray(a).reshape(-1).view(np.uint32)
    nonzero = bits[(bits & 0x7fffffff) != 0]
    if not len(nonzero): return [0]*a.size, 0
    unit = min((int(b >> 23) & 255)-150 if (int(b >> 23) & 255) else -149 for b in nonzero)
    values = []
    for raw in bits:
        b = int(raw); exp = (b >> 23) & 255
        mantissa = (b & 0x7fffff)+(0x800000 if exp else 0)
        value = mantissa << ((exp-150 if exp else -149)-unit) if mantissa else 0
        values.append(-value if b >> 31 else value)
    return values, unit

def difference_norm_squared(old, new):
    if old.shape != new.shape: raise ValueError('norm shapes differ')
    a, ea = f32_integers(old); b, eb = f32_integers(new); e = min(ea, eb)
    total = sum(((x << (ea-e))-(y << (eb-e)))**2 for x, y in zip(a, b))
    return F(total)*F(2)**(2*e)

def body_norm_squared(base, b1, a1):
    if base.ndim != 2 or b1.ndim != 2 or a1.ndim != 2 or b1.shape[0] > base.shape[0] or b1.shape[1] != a1.shape[0] or a1.shape[1] != base.shape[1]:
        raise ValueError('body factor shapes differ')
    values, eb = f32_integers(base); left, el = f32_integers(b1); right, er = f32_integers(a1)
    unit = min(eb, el+er); width = base.shape[1]; rank = a1.shape[0]
    total = sum(x*x for x in values) << (2*(eb-unit))
    for row in range(b1.shape[0]):
        for col in range(width):
            base_value = values[row*width+col] << (eb-unit)
            change = sum(left[row*rank+k]*right[k*width+col] for k in range(rank)) << (el+er-unit)
            total += 2*base_value*change+change*change
    assert total >= 0
    return F(total)*F(2)**(2*unit)

def verify_archive(path, record):
    if path.is_symlink() or path.name != record['name'] or path.stat().st_size != record['bytes'] or sha(path) != record['sha256']:
        raise ValueError('sealed artifact mismatch: '+path.name)

def evaluate(args):
    source = args.source_root
    paths = {'input': args.input, 'old_audit': args.old_audit,
        'source_manifest': source/'COLUMN_SHIFT_SOURCE_MANIFEST.json',
        'protocol': source/'ACTIVATION_COLUMN_SHIFT_PROTOCOL.json',
        'input_manifest': source/'GELU_INPUT_MANIFEST.json',
        'seal': args.construction/'COLUMN_SHIFT_CONSTRUCTION_SEAL.json',
        'native_result': args.native/'COLUMN_SHIFT_NATIVE_RESULTS.json',
        'parameter_manifest': args.native/'COLUMN_SHIFT_PARAMETER_MANIFEST.json',
        'audit_source': Path(__file__), 'interval_helper': Path(ri.__file__)}
    for key, expected in [('input', INPUT_SHA), ('old_audit', OLD_AUDIT_SHA), ('source_manifest', MANIFEST_SHA),
        ('protocol', PROTOCOL_SHA), ('seal', SEAL_SHA), ('native_result', NATIVE_SHA), ('parameter_manifest', PARAMETER_SHA),
        ('interval_helper', HELPER_SHA), ('input_manifest', 'd5100e2448079a733856c23e1a584c63e2b8979d19a3f0f1d186a8ce6aaf1fa4')]:
        if sha(paths[key]) != expected: raise ValueError('bound identity mismatch: '+key)
    if paths['interval_helper'].resolve() != Path(__file__).with_name('rational_gelu_intervals.py').resolve():
        raise ValueError('unexpected interval helper import path')
    source_manifest = json.loads(paths['source_manifest'].read_text())
    for item in source_manifest['files']:
        rel = Path(item['path']); path = source/rel
        if rel.is_absolute() or '..' in rel.parts or path.is_symlink() or path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
            raise ValueError('frozen source file mismatch')
        paths['source:'+item['path']] = path
    seal = json.loads(paths['seal'].read_text())
    expected_names = {'COLUMN_SHIFT_'+x for x in ['CONSTRUCTION_RESULTS.json', 'CANDIDATE.private.npz', 'ANALYTIC.private.npz', 'CANDIDATE_MANIFEST.json']}
    if len(seal['files']) != 4 or {v['name'] for v in seal['files']} != expected_names:
        raise ValueError('construction coverage changed')
    for item in seal['files']:
        folder = args.construction_arrays if item['name'].endswith('.npz') else args.construction
        path = folder/item['name']; verify_archive(path, item); paths[item['name']] = path
    native = json.loads(paths['native_result'].read_text())
    pm = json.loads(paths['parameter_manifest'].read_text())
    if {v['name'] for v in native['artifacts']} != {'COLUMN_SHIFT_'+x for x in ['NATIVE_ARRAYS.private.npz', 'ORIGINAL_PARAMETERS.private.npz', 'FINAL_PARAMETERS.private.npz', 'PARAMETER_MANIFEST.json']}:
        raise ValueError('native artifact coverage changed')
    for item in native['artifacts']:
        path = args.native/item['name']; verify_archive(path, item); paths[item['name']] = path
    before = {k: sha(v) for k, v in paths.items()}
    protocol = json.loads(paths['protocol'].read_text())
    im = json.loads(paths['input_manifest'].read_text())
    data = load_npz(args.input)
    if records(data) != im['arrays']: raise ValueError('original input array identity mismatch')
    candidate = load_npz(paths['COLUMN_SHIFT_CANDIDATE.private.npz'])
    analytic = load_npz(paths['COLUMN_SHIFT_ANALYTIC.private.npz'])
    arrays = load_npz(paths['COLUMN_SHIFT_NATIVE_ARRAYS.private.npz'])
    original = load_npz(paths['COLUMN_SHIFT_ORIGINAL_PARAMETERS.private.npz'])
    final = load_npz(paths['COLUMN_SHIFT_FINAL_PARAMETERS.private.npz'])
    cm = json.loads(paths['COLUMN_SHIFT_CANDIDATE_MANIFEST.json'].read_text())
    construct = json.loads(paths['COLUMN_SHIFT_CONSTRUCTION_RESULTS.json'].read_text())
    if records(candidate) != cm['candidate_arrays'] or records(analytic) != cm['analytic_arrays']:
        raise ValueError('candidate/analytic array identity mismatch')
    if records(original) != pm['original_arrays'] or records(final) != pm['final_arrays']:
        raise ValueError('parameter array identity mismatch')
    if set(original) != set(PARAMETERS) or set(final) != set(PARAMETERS):
        raise ValueError('complete ten-field parameter coverage required')
    if set(candidate) != {'base_w1_f32', 'selected_rows', 'targets'}:
        raise ValueError('candidate array coverage changed')
    if set(arrays) != {prefix+name for prefix in ['baseline_', 'candidate_'] for name in ['h1', 'z', 'h3', 'logits']}:
        raise ValueError('native array coverage changed')
    verify_archive(paths['COLUMN_SHIFT_CANDIDATE.private.npz'], cm['candidate'])
    verify_archive(paths['COLUMN_SHIFT_ANALYTIC.private.npz'], cm['analytic'])
    for item in pm['archives']: verify_archive(args.native/item['name'], item)
    ids = {'input_sha256': INPUT_SHA, 'protocol_sha256': PROTOCOL_SHA, 'source_manifest_sha256': MANIFEST_SHA}
    checks = {'all_record_identities': all(record[k] == v for record in [seal, construct, cm, native, pm] for k, v in ids.items()),
        'construction_seal_binding': native['construction_seal_sha256'] == pm['construction_seal_sha256'] == SEAL_SHA,
        'one_candidate_no_retry': seal['planned_candidates'] == construct['planned_candidates'] == construct['attempted_candidates'] == 1 and construct['selection_or_retry'] is False and native['selection_or_retry'] is False,
        'fixed_protocol': protocol['activation_floor'] == 6 and protocol['candidates'] == 1 and protocol['storage_profiles'] == ['float32'] and protocol['target']['target_slot_probability'] == '901/1000' and protocol['target']['each_other_slot_probability'] == '99/6000',
        'native_structural_record': native['record']['status'] == 'replayed' and native['all_native_structural_gates_passed'] is True and native['input_sources_and_construction_unchanged'] is True,
        'construct_structural_record': construct['record']['status'] == 'stored' and construct['all_construction_structural_gates_passed'] is True and construct['input_and_sources_unchanged'] is True,
        'original_execution_counts': native['calls'] == {'baseline_scorer_forwards': 6, 'candidate_scorer_forwards': 6} and native['encoder_forwards'] == native['production_writes'] == 0,
        'original_native_environment': native['torch'] == '2.13.0+cpu' and native['per_group_shape'] == [1, 7, 768] and native['groups_concatenated'] is False}
    rows = candidate['selected_rows']; slots = data['target_slots']
    if rows.ndim != 1 or rows.dtype != np.int64 or slots.shape != (6,) or not np.issubdtype(slots.dtype, np.integer) or np.any(slots < 0) or np.any(slots > 6):
        raise ValueError('fixed row/slot shape mismatch')
    expected_rows = np.flatnonzero((np.arange(768) >= 4) & (data['head'] != 0))
    checks['selected_rows_fixed'] = np.array_equal(rows, expected_rows) and rows.tolist() == construct['record']['selected_rows']
    expected_original = {k: np.array(data[k], dtype=np.float32, copy=True, order='C') for k in PARAMETERS}
    checks['original_parameter_input_binding'] = all(same_bytes(original[k], expected_original[k]) for k in PARAMETERS)
    checks['original_parameter_cast_exact'] = all(np.array_equal(data[k], expected_original[k].astype(data[k].dtype)) for k in PARAMETERS)
    if any(a.dtype != np.float32 or not np.isfinite(a).all() for a in list(original.values())+list(final.values())+list(arrays.values())):
        raise ValueError('nonfinite or non-F32 native buffers')
    checks['complete_parameter_shapes'] = all(original[k].shape == final[k].shape == expected_original[k].shape for k in PARAMETERS)
    checks['candidate_final_base_bytes'] = same_bytes(final['base_w1'], candidate['base_w1_f32'])
    checks['nine_other_fields_bitwise_unchanged'] = all(same_bytes(original[k], final[k]) for k in PARAMETERS if k != 'base_w1')
    mask = np.ones(768, dtype=bool); mask[rows] = False
    checks['unselected_base_rows_bitwise_unchanged'] = same_bytes(original['base_w1'][mask], final['base_w1'][mask])
    for key, source_key in [('h1', 'h1'), ('z', 'native_z'), ('h3', 'captured_h3'), ('logits', 'captured_logits')]:
        observed = arrays['baseline_'+key]; expected = data[source_key].astype(np.float32)
        shape = (6, 7) if key == 'logits' else (6, 7, 768)
        if observed.shape != shape or arrays['candidate_'+key].shape != shape:
            raise ValueError('native array shape mismatch')
        checks['baseline_'+key+'_bitwise'] = same_bytes(observed, expected) and array_sha(observed) == native['baseline'][key]['actual_sha256'] == native['baseline'][key]['target_sha256']
    checks['candidate_h1_bitwise_unchanged'] = same_bytes(arrays['candidate_h1'], arrays['baseline_h1'])
    checks['native_logit_hash_binding'] = array_sha(arrays['candidate_logits']) == native['record']['native_logits_sha256']
    checks['target_arrays_and_slots'] = same_bytes(candidate['targets'], analytic['targets']) and candidate['targets'].shape == (6, 7) and np.array_equal(np.argmax(candidate['targets'], axis=1), slots)
    field_checks = {}
    for key in PARAMETERS:
        expected = candidate['base_w1_f32'] if key == 'base_w1' else original[key]
        field_checks[key] = {'shape': list(final[key].shape), 'dtype': str(final[key].dtype),
            'original_sha256': array_sha(original[key]), 'actual_sha256': array_sha(final[key]),
            'expected_sha256': array_sha(expected), 'exact_expected_bytes': same_bytes(final[key], expected)}
    binding = {'fields': field_checks, 'all_fields_match_expected': all(v['exact_expected_bytes'] for v in field_checks.values()),
        'unselected_base_rows_bitwise_unchanged': checks['unselected_base_rows_bitwise_unchanged'],
        'complete_scorer_parameter_buffer_scope': True, 'encoder_parameters_loaded_or_archived': False}
    checks['all_reported_parameter_bindings_match'] = pm['binding'] == native['parameter_binding'] == construct['record']['storage_binding'] == binding
    physical_head = [F(float(x))+F(float(original['b3'][0, 0]))*F(float(y)) for x, y in zip(original['base_w3'], original['a3'][0])]
    checks['selected_rows_match_exact_stored_head'] = rows.tolist() == [i for i, w in enumerate(physical_head) if i >= 4 and w != 0]
    delta2 = difference_norm_squared(original['base_w1'], final['base_w1'])
    original2 = body_norm_squared(original['base_w1'], original['b1'], original['a1'])
    if original2 <= 0: raise ValueError('positive original body norm required')
    probability_records = [probability_bounds(row, int(target)) for row, target in zip(arrays['candidate_logits'], slots)]
    checks['all_six_exact_target_argmax'] = all(r['unique_target_argmax'] for r in probability_records)
    checks['all_six_strict_probability_ge_nine_tenths'] = all(r['probability_ge_nine_tenths'] for r in probability_records)
    y = analytic['Y']
    if y.shape != (42, len(rows)) or y.dtype != np.float64 or not np.isfinite(y).all():
        raise ValueError('activation trace shape or finiteness mismatch')
    ymin = F(float(y.min())); floor_passed = bool(np.all(y >= 6))
    checks['original_floor_flag_faithfully_reported'] = floor_passed == construct['record']['activation_floor_met_in_binary64'] and ymin == F(construct['record']['minimum_activation'])
    checks['original_no_optimality_or_interval_claim_preserved'] = construct['record']['global_QP_optimality_proved'] is False and construct['record']['rigorous_interval_bound'] is False and construct['global_QP_optimality_proved'] is False
    stored_logits = analytic['stored_f64_full_graph_logits']
    if stored_logits.shape != (6, 7) or not np.isfinite(stored_logits).all():
        raise ValueError('stored F64 logit reference shape mismatch')
    difference = max(abs(F(float(a))-F(float(b))) for a, b in zip(arrays['candidate_logits'].flat, stored_logits.flat))
    changed = original['base_w1'].view(np.uint32) != final['base_w1'].view(np.uint32)
    old_audit = json.loads(args.old_audit.read_text())
    checks['old_negative_audit_preserved'] = old_audit['all_requested_audit_checks_passed'] is False
    after = {k: sha(v) for k, v in paths.items()}
    checks['all_input_source_and_artifact_identities_unchanged'] = before == after
    private = {'schema': 'hepta.column_shift.independent_private.v1', 'identities_before': before, 'identities_after': after,
        'checks': checks, 'exact_probability_records': probability_records, 'physical_update_squared': delta2,
        'original_full_stored_real_body_norm_squared': original2, 'relative_update_squared': delta2/original2,
        'minimum_archived_activation': ymin, 'floor_shortfall': max(F(0), F(6)-ymin),
        'native_vs_archived_f64_logit_max_difference': difference}
    public_rows = [{'group': i, 'target_slot': int(slots[i]), 'probability': decimal_bounds(*r['probability']),
        'exact_unique_target_argmax': r['unique_target_argmax'], 'probability_ge_nine_tenths': r['probability_ge_nine_tenths'],
        'probability_below_nine_tenths': r['probability_below_nine_tenths'],
        'minimum_native_target_margin': decimal_bounds(min(r['margins']))} for i, r in enumerate(probability_records)]
    report = {'schema': 'hepta.column_shift.independent_public.v1', 'audit_completed': True,
        'integrity_and_native_target_checks_passed': all(checks.values()), 'checks': checks,
        'activation_floor_six_passed': floor_passed, 'all_goals_including_floor_passed': all(checks.values()) and floor_passed,
        'source_manifest_sha256': MANIFEST_SHA, 'protocol_sha256': PROTOCOL_SHA, 'input_sha256': INPUT_SHA,
        'construction_seal_sha256': SEAL_SHA, 'native_result_sha256': NATIVE_SHA,
        'audit_source_sha256': before['audit_source'], 'interval_helper_sha256': HELPER_SHA,
        'records': public_rows, 'verified_target_groups': sum(r['unique_target_argmax'] for r in probability_records),
        'strict_probability_pass_groups': sum(r['probability_ge_nine_tenths'] for r in probability_records),
        'strict_probability_below_groups': sum(r['probability_below_nine_tenths'] for r in probability_records),
        'strict_probability_unresolved_groups': sum(not r['probability_ge_nine_tenths'] and not r['probability_below_nine_tenths'] for r in probability_records),
        'minimum_archived_activation': decimal_bounds(ymin), 'activation_values_below_six': int(np.count_nonzero(y < 6)),
        'floor_shortfall': decimal_bounds(max(F(0), F(6)-ymin)),
        'physical_update_norm': decimal_bounds(*ri.sqrt_bounds(delta2)),
        'original_full_stored_real_body_norm': decimal_bounds(*ri.sqrt_bounds(original2)),
        'relative_to_original_full_body': decimal_bounds(*ri.sqrt_bounds(delta2/original2)),
        'selected_rows_count': int(rows.size), 'changed_base_weights': int(np.count_nonzero(changed)),
        'changed_base_rows': int(np.count_nonzero(np.any(changed, axis=1))), 'parameter_binding': binding,
        'native_vs_archived_f64_max_logit_difference': decimal_bounds(difference),
        'unselected_preactivations_bitwise_unchanged': same_bytes(arrays['candidate_z'][..., mask], arrays['baseline_z'][..., mask]),
        'unselected_activations_bitwise_unchanged': same_bytes(arrays['candidate_h3'][..., mask], arrays['baseline_h3'][..., mask]),
        'actual_execution_counts': native['calls'], 'new_audit_model_forwards': 0, 'new_candidates': 0,
        'new_optimizations': 0, 'new_gelu_evaluations': 0, 'private_npz_archives_read': 6,
        'global_QP_optimality_proved': False, 'tau_six_approximation_theorem_qualified': False,
        'tau_six_theorem_scope': 'Not established: the archived activation floor fails, and this audit does not interval-verify the construction theorem.',
        'previous_negative_audit_sha256': OLD_AUDIT_SHA, 'previous_negative_audit_overall': old_audit['all_requested_audit_checks_passed'],
        'scope': 'Exact real softmax of the saved native F32 logits; complete ten-field scorer buffers only. Six exposed historical groups, three examples. No native rerun, encoder, holdout, optimality, or full-model training claim.'}
    return report, private

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['source-root', 'input', 'old-audit', 'construction', 'construction-arrays', 'native', 'out']:
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    try:
        report, private = evaluate(args)
    except Exception as exc:
        private = {'schema': 'hepta.column_shift.audit_failure.private.v1',
                   'error_type': type(exc).__name__, 'error': str(exc)}
        report = {'schema': 'hepta.column_shift.independent_public.v1', 'audit_completed': False,
                  'integrity_and_native_target_checks_passed': False, 'all_goals_including_floor_passed': False,
                  'error_type': type(exc).__name__, 'audit_source_sha256': sha(__file__),
                  'new_audit_model_forwards': 0, 'new_candidates': 0, 'new_optimizations': 0}
    report['independent_audit_cost'] = {'wall_seconds': time.monotonic()-started,
        'process_cpu_seconds': time.process_time()-cpu_started,
        'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'imports_included_in_timer': False}
    witness = args.out/'COLUMN_SHIFT_INDEPENDENT_WITNESS.private.json'
    write(witness, private, private=True)
    report['private_witness_sha256'] = sha(witness)
    write(args.out/'COLUMN_SHIFT_INDEPENDENT_AUDIT.json', report)
    print(json.dumps({k: report[k] for k in ['audit_completed', 'integrity_and_native_target_checks_passed', 'all_goals_including_floor_passed']}))
    return 0 if report['audit_completed'] and report['integrity_and_native_target_checks_passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
