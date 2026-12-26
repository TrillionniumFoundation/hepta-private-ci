"""After-only bytes and saved-rational audit; no numerical arrays or solver."""
import hashlib
import json
import os
from pathlib import Path
import struct
import time
from fractions import Fraction
from decimal import Decimal, localcontext

START_CPU, START_WALL = time.process_time(), time.monotonic()
WS = Path('/workspace/scratch/601614ff46a5')
ROOT = WS / 'root_wsp_v72/protected_trust_region_v80'
ACTUAL = ROOT / 'actual'
OUT = WS / 'neuron_semantic_main_delta_v73/protected_trust_region_review_v80'
checks = []

def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def obj(path):
    return json.loads(path.read_bytes())

def rat(value):
    return Fraction(int(value['numerator']), int(value['denominator']))

def rdict(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator),
            'display': str(Decimal(value.numerator) / Decimal(value.denominator))}

def pin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

index = obj(ACTUAL / 'OUTPUT_INDEX.json')
check('26_indexed_originals', len(index['records']) == 26)
check('unique_index_names', len({r['name'] for r in index['records']}) == 26)
indexed = []
for row in index['records']:
    check('flat_name:' + row['name'], Path(row['name']).name == row['name'])
    observed = pin(ACTUAL / row['name'])
    check('whole_original:' + row['name'], all(observed[k] == row[k] for k in ('bytes', 'sha256')))
    indexed.append(observed)
check('complete_recorded_bytes', sum(r['bytes'] for r in indexed) == index['raw_bytes_before_index'] == 5624128)

result, terminal = obj(ACTUAL / 'RESULT.json'), obj(ACTUAL / 'TERMINAL.json')
norm = obj(WS / 'root_wsp_v72/rank4_norm_bound_v75/actual/RESULT.json')
check('completed_status', result['status'] == terminal['status'] == 'COMPLETED_PROTECTED_RESPONSE_DIAGNOSTIC')
check('no_terminal_error', terminal['error'] is None and not terminal['network_or_process_denials'])
check('original_norm_completed', norm['status'] == 'COMPLETED_NORM_DIAGNOSTIC')
layer, global_budget = rat(result['original_layer_radius_squared']), rat(result['original_global_radius_squared'])
check('exact_original_layer_budget', layer == rat(norm['layer_budget_squared']))
check('exact_original_global_budget', global_budget == rat(norm['global_budget_squared']))
other_ideal = sum((rat(v['ideal_squared']) for v in result['fixed_other'].values()), Fraction(0))
other_cpu = sum((rat(v['CPU_squared']) for v in result['fixed_other'].values()), Fraction(0))
reserve = max(other_ideal, other_cpu)
check('both_fixed_other_layers', set(result['fixed_other']) == {'scorer_3', 'act_head_2'})
check('exact_reserved_max', reserve == rat(result['fixed_other_reserved']))
check('exact_global_remainder', global_budget - reserve == rat(result['remaining_global_squared']) > 0)

baseline_path = WS / 'root_wsp_v72/rank4_candidate_v75/actual/BASELINE_RANK4.safetensors'
baseline = baseline_path.read_bytes()
hn = struct.unpack('<Q', baseline[:8])[0]
header = json.loads(baseline[8:8+hn])
a = header['model.scorer.1.A']
lo, hi = a['data_offsets']
lo, hi = lo + 8 + hn, hi + 8 + hn
check('baseline_exact_A_extent', len(baseline) == 16364 and 8+hn == 672 and hi-lo == 12288
      and a['dtype'] == 'F32' and a['shape'] == [4, 768])
summaries = {}
packets = {}
check('four_fixed_arms', set(result['arms']) == {'protection_only', 'radial', 'analytic', 'projected_gradient_2000'})
for name, arm in result['arms'].items():
    raw = (ACTUAL / (name + '.safetensors')).read_bytes()
    packets[name] = raw
    check('packet_identity:' + name, len(raw) == arm['packet']['bytes'] == 16364 and sha(raw) == arm['packet']['sha256'])
    check('all_non_A_bytes:' + name, raw[:lo] == baseline[:lo] and raw[hi:] == baseline[hi:])
    changed = sum(raw[j:j+4] != baseline[j:j+4] for j in range(lo, hi, 4))
    check('changed_A_word_count:' + name, changed == arm['changed_A_words'] == 3072)
    ideal, cpu = rat(arm['ideal_stored_norm_squared_exact']), rat(arm['CPU_stored_norm_squared_exact'])
    check('ideal_layer:' + name, (ideal <= layer) == arm['ideal_pass_layer'] is True)
    check('CPU_layer:' + name, (cpu <= layer) == arm['CPU_pass_layer'] is True)
    check('ideal_global:' + name, (ideal + other_ideal <= global_budget) == arm['ideal_pass_global'] is True)
    check('CPU_global:' + name, (cpu + other_cpu <= global_budget) == arm['CPU_pass_global'] is True)
    check('quality_false:' + name, arm['quality_qualified'] is False)
    summaries[name] = {'packet': pin(ACTUAL / (name + '.safetensors')),
                       'changed_A_words': changed, 'outside_A_byte_identical': True,
                       'ideal_global_total_squared': rdict(ideal + other_ideal),
                       'CPU_global_total_squared': rdict(cpu + other_cpu),
                       'ideal_global_slack_squared': rdict(global_budget-ideal-other_ideal),
                       'CPU_global_slack_squared': rdict(global_budget-cpu-other_cpu)}
check('analytic_PGD_complete_packet_equality', packets['analytic'] == packets['projected_gradient_2000'])
check('analytic_PGD_CPU_effective_bytes', (ACTUAL/'analytic_CPU_EFFECTIVE.f32le').read_bytes()
      == (ACTUAL/'projected_gradient_2000_CPU_EFFECTIVE.f32le').read_bytes())
pre_round_same = (ACTUAL/'analytic_E.f64le').read_bytes() == (ACTUAL/'projected_gradient_2000_E.f64le').read_bytes()
check('F64_pre_round_not_falsely_claimed_same', not pre_round_same)

trace = obj(ACTUAL / 'PROJECTED_GRADIENT_TRACE.json')
check('fixed_gradient_checkpoints', [x['step'] for x in trace['checkpoints']] == [0, 1, 32, 256, 2000])
check('saved_PGD32_loss_equality', trace['checkpoints'][2]['loss'] == result['arms']['analytic']['spectral_objective'])
check('saved_final_PGD_loss_equality', trace['checkpoints'][-1]['loss'] == result['arms']['analytic']['spectral_objective'])
check('full_network_training_false', trace['full_network_training'] is False)
ops = obj(ACTUAL / 'OPERATIONS.json')
expected = {'bisection_steps': 80, 'exact_integer_product_terms': 77184, 'numpy_matmul_calls': 51,
            'numpy_matmul_scalar_product_terms': 441770688, 'projected_gradient_steps': 2000,
            'solve_calls': 1, 'svd_calls': 2}
check('complete_operation_counts', result['operation_attempts'] == result['operation_returns']
      == ops['attempts'] == ops['returned'] == expected)
events = [json.loads(line) for line in (ACTUAL/'OPERATIONS.jsonl').read_bytes().splitlines()]
check('56_sequential_events', len(events) == 56 and [e['sequence'] for e in events] == list(range(56)))
after = obj(ACTUAL / 'RUNTIME_AFTER.json')
check('actual_runtime_ending_passed', after['ending_passed'] and not after['audit_denials']
      and not after['ending_origin_changes'] and not after['declared_absent_paths_became_present'])
with localcontext() as ctx:
    ctx.prec = 28
    losses = {k: Decimal(str(v['spectral_objective'])) for k, v in result['arms'].items()}
    displayed = {'analytic_vs_radial_loss_reduction_fraction': str((losses['radial']-losses['analytic'])/losses['radial']),
                 'analytic_vs_protection_only_loss_reduction_fraction': str((losses['protection_only']-losses['analytic'])/losses['protection_only']),
                 'scope': 'after-only arithmetic on saved decimal displays; not new matrix evaluation'}
report = {'schema': 'v80-after-only-independent-byte-and-saved-rational-audit',
          'reviewed_result': pin(ACTUAL/'RESULT.json'), 'original_norm_result': pin(WS/'root_wsp_v72/rank4_norm_bound_v75/actual/RESULT.json'),
          'baseline_packet': pin(baseline_path), 'protocol': pin(ROOT/'PROTOCOL_FROZEN.json'),
          'whole_indexed_originals': indexed, 'all_checks_passed': True, 'checks': checks,
          'fixed_other_ideal_sum': rdict(other_ideal), 'fixed_other_CPU_sum': rdict(other_cpu),
          'arms': summaries, 'saved_loss_display_arithmetic': displayed,
          'analytic_and_PGD_full_packet_byte_equal': True, 'analytic_and_PGD_pre_round_E_byte_equal': False,
          'timing_scope': 'after-only review; separate from V80 science',
          'CPU_seconds': time.process_time()-START_CPU, 'wall_seconds': time.monotonic()-START_WALL,
          'new_SVD_solve_matrix_product_norm_or_model_calls': 0,
          'saved_norms_recomputed_from_weights': False,
          'actual_Pocket4_deployment_or_full_model_quality_proved': False}
raw = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
fd = os.open(OUT/'AFTER_ONLY_VERIFICATION.json', os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
with os.fdopen(fd, 'wb') as out:
    out.write(raw);out.flush();os.fsync(out.fileno())
print(json.dumps({'all_checks_passed': True, 'checks': len(checks), 'output_bytes': len(raw),
                  'output_sha256': sha(raw), 'CPU_seconds': report['CPU_seconds'],
                  'wall_seconds': report['wall_seconds'], 'display': displayed}, ensure_ascii=False))
