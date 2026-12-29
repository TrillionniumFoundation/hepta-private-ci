import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
parser = argparse.ArgumentParser(description='Read-only CMOV measurement recheck; no VM/native execution.')
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
output_dir = args.output_dir.resolve()
if output_dir == HERE:
    parser.error('output directory must differ from the retained evidence directory')
output_dir.mkdir(parents=True, exist_ok=True)
RAW = HERE / 'measurements.json.gz'
OUT = output_dir / 'CMOV_MEASUREMENTS_PRECHECK.json'
CORE = '1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83'
ELF = '525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31'
EXPECTED_RAW = '14055f94c62f6140a6fc69e13dd9d55cb70a15fca8165474882fe1aaac8f5250'
U, Q, N, W = 2**32 - 1, 2**29 - 1, 2**30 - 1, 2**64 - 1
raw = gzip.decompress(RAW.read_bytes())
assert len(raw) == 2020651 and hashlib.sha256(raw).hexdigest() == EXPECTED_RAW
m = json.loads(raw)
workload_bytes = (BASE / 'hia_fixed_gain_masked_inputs/workload.json').read_bytes()
w = json.loads(workload_bytes)
assert hashlib.sha256(workload_bytes).hexdigest() == m['workload']['sha256']
assert w['repetitions'] == 1 and w['warmup_iterations'] == 0
assert len(w['cases']) == len(m['observations']) == m['planned_cases'] == 512
assert m['planned_workload_complete'] is True
assert m['baseline_artifact'] == m['candidate_artifact']
assert m['baseline_artifact']['sha256'] == ELF
assert m['outcome'] == 'unchanged' and m['metric'] == 'artifact_bytes'
assert m['baseline_value'] == m['candidate_value'] == '13728'
assert m['universal_equivalence_or_native_refinement_proved'] is False
assert m['context'] == {'id': 'ctx-8363791fa9364f92b71a37d7e5f338c7', 'sha256': '11b903feb5901ffac555172b8153006d86c5c666bdfab7acbca348ee5bd49eaa'}

case_rows, returns, traps, tuples = [], [], [], set()
for index, (case, obs) in enumerate(zip(w['cases'], m['observations'])):
    args = case['arguments']
    assert len(args) == 6 and all(type(v) is int and 0 <= v <= W for v in args)
    assert obs['index'] == index and obs['arguments'] == args
    assert obs['function'] == case['function'] == 'cell_fixed_gain_step'
    assert tuple(args) not in tuples
    tuples.add(tuple(args))
    x, y, qx, qy, mode, noise = args
    valid = (x <= U and y <= U and qx <= Q and qy <= Q and mode <= 1
             and noise <= N and 0 <= x - 8*qx <= 7 and 0 <= y - 8*qy <= 7)
    status = 'returned' if valid else 'trapped'
    expected_values = [(((4+mode)*x + (2-mode)*y + 7)//8) + noise] if valid else None
    assert case['expected']['status'] == status
    if valid:
        assert 0 <= expected_values[0] <= U
        assert case['expected']['values'] == expected_values
        returns.append(index)
    else:
        traps.append(index)
    for arm in ('baseline', 'candidate'):
        native, vm = obs[arm+'_native'], obs[arm+'_vm']
        assert native['status'] == vm['status'] == status
        ledger = vm['ledger']
        assert ledger['input_sha256'] == ledger['program_sha256'] == CORE
        assert ledger['status'] == status and ledger['word_bits'] == 64
        assert ledger['source_used'] is False
        assert ledger['claims'] == {'backend_refinement_proved': False, 'finite_core_execution': True, 'whole_language_soundness_proved': False}
        assert all(value == 0 for value in ledger['resources'].values())
        if valid:
            assert native['values'] == vm['values'] == ledger['values'] == expected_values
            assert ledger['result'] == expected_values[0] and ledger['steps'] == 59
            assert native['mismatch'] is False and int(native['elapsed_ns']) >= 0
        else:
            assert native['returncode'] == -6 and vm['trap_code'] == 'overflow'
            assert ledger['error']['code'] == 'overflow'
    assert obs['baseline_vm'] == obs['candidate_vm']
    case_rows.append({'index': index, 'arguments': args, 'expected_status': status,
                      'expected_values': expected_values, 'both_native_arms_match': True,
                      'both_vm_arms_match': True})
assert (len(returns), len(traps)) == (399, 113)

arm_rows = {}
for arm in ('baseline', 'candidate'):
    native = m['native_runs'][arm]
    normal = native['normal']
    report = normal['report']
    assert normal['started'] is True and normal['termination_confirmed'] is True
    assert normal['returncode'] == 0 and normal['status'] == 'returned'
    assert report['artifact_sha256'] == ELF and report['complete'] is True
    assert report['completed_cases'] == report['planned_cases'] == report['measured_calls'] == 399
    assert report['repetitions'] == 1 and report['warmup'] == 0
    assert report['observations'] == [m['observations'][i][arm+'_native'] for i in returns]
    measured_ns = sum(int(o['elapsed_ns']) for o in report['observations'])
    assert measured_ns == int(report['total_native_ns']) == int(native['total_native_ns'])
    assert len(native['traps']) == 113 and [v['index'] for v in native['traps']] == traps
    for probe in native['traps']:
        assert probe['started'] is True and probe['termination_confirmed'] is True
        assert probe['status'] == 'trapped' and probe['returncode'] == -6 and probe['report'] is None
        observed = m['observations'][probe['index']][arm+'_native']
        assert observed == {'returncode': -6, 'status': 'trapped'}
    ref = m['reference_runs'][arm]
    ref_report = ref['report']
    assert ref['started'] is True and ref['termination_confirmed'] is True
    assert ref['returncode'] == 0 and ref['status'] == 'returned'
    assert ref_report['artifact_sha256'] == CORE and ref_report['complete'] is True
    assert ref_report['completed_cases'] == ref_report['planned_cases'] == 512
    assert ref_report['repetitions'] == 1 and ref_report['warmup'] == 0
    assert ref_report['native_code_executed'] is False
    assert ref_report['observations'] == [o[arm+'_vm'] for o in m['observations']]
    arm_rows[arm] = {'measured_return_calls': 399, 'isolated_abort_probes': 113,
        'unique_workload_cases_exercised': 512, 'normal_subprocesses': 1,
        'abort_subprocesses': 113, 'all_native_subprocesses_started_and_terminated': True,
        'normal_returncode': 0, 'abort_returncode': -6, 'warmup_calls': 0, 'repetitions': 1,
        'measured_return_call_ns_sum': str(measured_ns),
        'normal_subprocess_wall_ns': normal['wall_ns'],
        'abort_subprocess_wall_ns_sum': str(sum(int(v['wall_ns']) for v in native['traps'])),
        'vm_case_executions': 512, 'vm_subprocess_wall_ns': ref['wall_ns'],
        'vm_executed_native_code': False}
reference_subprocess_wall_sum = sum(int(v['wall_ns']) for v in m['reference_runs'].values())
result = {'status': 'measurements_all_cases_verified_cost_pending',
    'review_method': 'Read immutable raw bytes with Python arbitrary-precision JSON integers; independently calculate guarded six-word mathematical ABI; compare every workload/observation/native-run/VM-run entry. No evaluator or native execution.',
    'raw': {'path': str(RAW), 'bytes': len(raw), 'sha256': EXPECTED_RAW},
    'frozen_workload': {'path': str(BASE/'hia_fixed_gain_masked_inputs/workload.json'), 'bytes': len(workload_bytes), 'sha256': hashlib.sha256(workload_bytes).hexdigest()},
    'unique_six_word_tuples': len(tuples), 'max_input_word': str(max(v for args in tuples for v in args)),
    'input_words_above_binary64_exact_integer_limit': sum(v > 2**53 for args in tuples for v in args),
    'formula': 'ceil(((4+mode)*x+(2-mode)*y)/8)+noise; u32 x/y, q<=2^29-1, mode<=1, noise<=2^30-1, exact quotient remainder 0..7',
    'accepted_cases': len(returns), 'rejected_cases': len(traps), 'per_arm': arm_rows,
    'total_measured_return_calls': 798, 'total_isolated_abort_probes': 226,
    'total_native_case_exercises': 1024, 'total_unique_native_inputs': 512,
    'total_vm_case_executions': 1024, 'new_native_executions_by_this_review': 0,
    'reported_reference_wall_ns': m['reference_wall_ns'],
    'reference_subprocess_wall_ns_sum': str(reference_subprocess_wall_sum),
    'reported_reference_wall_minus_subprocess_sum_ns': str(int(m['reference_wall_ns']) - reference_subprocess_wall_sum),
    'reference_wall_scope_note': 'Reported reference_wall_ns differs from the sum of the two recorded subprocess wall_ns. Preserve both scopes; do not treat them as identical or double-count them.',
    'metric': m['metric'], 'baseline_value': m['baseline_value'], 'candidate_value': m['candidate_value'],
    'outcome': m['outcome'], 'self_baseline': True,
    'scope': '399 returned values and 113 expected aborts per arm; abort probes have no per-call latency report. Finite measurements do not replace separately retained all-input refinement. Self-baseline shows no optimization or adoption.',
    'case_review': case_rows}
OUT.write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k != 'case_review'}))
