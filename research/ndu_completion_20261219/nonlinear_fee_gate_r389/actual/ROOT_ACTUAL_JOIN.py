from pathlib import Path
from fractions import Fraction
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
EXEC = ROOT / 'r388_saved_fee_gate8_execution_v1'
EXT = ROOT / 'r388_saved_fee_gate8_execution_v1_external'
OUT = ROOT / 'r389_saved8_publication'

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def read(path):
    raw = path.read_bytes()
    return raw, json.loads(raw)

def fraction(value):
    if type(value) is list:
        n, d = map(int, value)
    else:
        assert set(value) == {'numerator_hex', 'denominator_hex'}
        n, d = int(value['numerator_hex'], 16), int(value['denominator_hex'], 16)
    assert d > 0
    f = Fraction(n, d)
    assert (f.numerator, f.denominator) == (n, d)
    return f

def band(value):
    assert value['type'] == 'Band'
    f = value['fields']
    return fraction(f['lo']), fraction(f['hi'])

def semantic_sha(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()

freeze_raw, freeze = read(EXEC / 'RUN_FREEZE.json')
assert pin(freeze_raw) == {'bytes': 3237, 'sha256': 'f7ae918df547418ba3ae90d55deed3e7d1640f791dc3728fbdc019b9b83cd847'}
raw, actual = read(EXEC / 'actual_v1/RESULT.json')
assert pin(raw) == {'bytes': 121167, 'sha256': '80a29c4081e3c5c173f3a37154b0d394ce8a49bb9998c5a89db41e6f1a96cf2f'}
assert actual['status'] == 'PASS' and actual['first_error'] is None and actual['secondary_errors'] == []
assert actual['operation_key'] == freeze['operation_key']
assert actual['sources_before'] == actual['sources_after'] == freeze['files']
assert actual['inputs_before'] == actual['inputs_used'] == actual['inputs_after'] == freeze['inputs']
for name, expected in (freeze['files'] | freeze['inputs']).items():
    assert pin((EXEC / name).read_bytes()) == expected
assert actual['interpreter_before'] == actual['interpreter_after'] == freeze['interpreter']['pin']
with Path(freeze['interpreter']['path']).open('rb') as stream:
    assert hashlib.file_digest(stream, 'sha256').hexdigest() == actual['interpreter_after']['sha256']
_, start = read(EXEC / 'actual_v1/START.json')
assert start['freeze'] == pin(freeze_raw) and start['operation_key'] == actual['operation_key']
assert start['sources_before'] == freeze['files'] and start['inputs_before'] == freeze['inputs']
assert start['environment'] == actual['environment']
env = actual['environment']
assert len(env['affinity']) == 1 and env['nice'] >= 15
assert env['limits'] == {'RLIMIT_AS': [536870912, 536870912], 'RLIMIT_CORE': [0, 0],
    'RLIMIT_CPU': [120, 150], 'RLIMIT_FSIZE': [67108864, 67108864], 'RLIMIT_NOFILE': [64, 64]}
transport_raw, transport = read(EXEC / 'transport_v1/RESULT.json')
assert transport['exit_code'] == 0 and transport['terminal_known'] and transport['launch_attempted'] and transport['launch_returned']
assert transport['first_error'] is None and transport['secondary_errors'] == transport['io_errors'] == []
assert not transport['timed_out'] and not transport['termination_requested']
for label, name in [('stdout', 'STDOUT.original'), ('stderr', 'STDERR.original')]:
    b = (EXEC / 'transport_v1' / name).read_bytes()
    assert transport[label] == (pin(b) | {'complete_after_terminal': True})
assert (EXT / 'LAUNCHER.stdout.original').read_bytes() == transport_raw
assert (EXT / 'LAUNCHER.stderr.original').read_bytes() == b''
_, terminal = read(OUT / 'EXEC_TERMINAL.json')
assert terminal['exit_code'] == 0 and terminal['output'] == ''
_, child_summary = read(EXEC / 'transport_v1/STDOUT.original')
assert child_summary['status'] == child_summary['scientific_status'] == 'PASS'
assert child_summary['complete_result_retained'] and child_summary['result'] == pin(raw)
assert child_summary['first_error'] is child_summary['retention_error'] is None and child_summary['secondary_errors'] == []
_, transport_request = read(EXEC / 'transport_v1/REQUEST.json')
assert transport_request['argv'] == [freeze['interpreter']['path'], '-I', '-S', '-B', str(EXEC / 'RUN_OWNER.py'), pin(freeze_raw)['sha256']]
assert transport_request['cwd'] == str(EXEC) and transport_request['operation_key'] == freeze['operation_key']
assert transport_request['wall_seconds'] == 195 and transport_request['cleanup_wait_seconds'] == 5
old_raw, old_actual = read(EXEC / 'inputs/NONLINEAR_RESULT.original.json')
_, old_acceptance = read(EXEC / 'inputs/ROOT_SAVED_JOIN.original.json')
_, contract = read(EXEC / 'inputs/SAVED_FIXED8_INPUT.json')
q = actual['qualification']
assert q['status'] == 'PASS' and q['current_case'] is q['first_error'] is None
assert q['entered'] == q['returned'] == len(q['cases']) == 8
assert q['contract'] == contract and q['accepted_join'] == old_acceptance
assert old_acceptance['status'] == 'PASS' and old_acceptance['actual'] == pin(old_raw)
assert old_actual['sources_before'] == old_actual['sources_after'] == contract['source_pins']
assert old_actual['interpreter_before'] == old_actual['interpreter_after'] == contract['interpreter_pin']
rows = []; expected_workload_cases = []; scale = Fraction(1 << 61)
for i, (case, old, item) in enumerate(zip(q['cases'], old_actual['qualification']['cases'][:8], contract['cases'], strict=True)):
    assert case['id'] == old['id'] == item['id'] == f'N{i+1:02d}' and case['index'] == i
    assert case['status'] == 'MAPPED_DECLARED_MODEL_ONLY' and case['entered'] and case['returned']
    consumer = case['consumer']; mapping = consumer['mapping']; output = case['output']
    assert consumer['status'] == mapping['status'] == 'COMPLETE' and consumer['stage'] == mapping['stage'] == 'RETURN'
    assert consumer['first_error'] is mapping['first_error'] is None
    assert consumer['raw_pin'] == pin(old_raw) and consumer['selected_case'] == {'id': case['id'], 'index': i}
    assert mapping['adapter_entered'] == mapping['adapter_returned'] == 1
    assert output == consumer['result'] == mapping['result']
    assert output['projection'] == mapping['projection'] and output['binding'] == mapping['context'] == item['context']
    problem = old['input']['problem']; fields = problem['fields']; kernel = old['candidate_journal']
    assert semantic_sha(problem) == output['binding']['problem_sha256']
    assert semantic_sha(kernel['result']['selected_policy']) == output['binding']['policy_sha256']
    gain = fraction(kernel['result']['initial_gain_lower']); assert gain == fraction(kernel['gain_lower']['root'])
    setup = fields['setup']; extra = Fraction(0) if setup is None else band(setup['fields']['incremental_candidate_cost'])[1]
    projection = output['projection']; adapter = output['adapter']; packed = mapping['returned_packet']
    assert fraction(projection['gross_difference_lower']) == gain and fraction(projection['extra_fee_upper']) == extra
    assert fraction(adapter['input']['candidate_lower']) == gain and fraction(adapter['input']['extra_fee_upper']) == extra
    assert fraction(adapter['input']['baseline_upper']) == fraction(adapter['input']['common_shift']) == 0
    assert fraction(adapter['input']['scale']) == scale
    if setup is None:
        transported = gain
        assert all(projection[k] is None for k in ['common_cost', 'common_rate', 'setup_domain', 'setup_slopes'])
    else:
        sf = setup['fields']; a = fraction(projection['h_a']); b = fraction(projection['h_b']); domain = band(sf['domain'])
        assert a > abs(b)
        slopes = ((a-b, a) if b >= 0 else (a, a-b)) if domain[1] <= 0 else (((a, a+b) if b >= 0 else (a+b, a)) if domain[0] >= 0 else (a-abs(b), a+abs(b)))
        assert tuple(map(fraction, projection['setup_slopes'])) == slopes
        assert tuple(map(fraction, projection['setup_domain'])) == domain
        for name in ['common_cost', 'common_rate']:
            assert tuple(map(fraction, projection[name])) == band(sf[name])
        transported = (gain-extra) / (slopes[1] if gain >= extra else slopes[0])
    assert fraction(projection['transported_gain_lower']) == transported
    assert (gain * scale).denominator == (extra * scale).denominator == 1
    words = [(gain * scale).numerator, 0, (extra * scale).numerator]
    assert all(0 <= w < 1 << 64 for w in words)
    assert list(map(str, words)) == item['expected_words'] == adapter['arguments_decimal_strings'] == packed['arguments']
    decision = words[0] > words[1] and words[0] - words[1] > words[2]
    assert decision is (gain > extra) and decision is item['expected_decision']
    assert output['integer_gate_expected'] is output['conditional_positive_gain'] is adapter['expected_integer_decision'] is decision
    for packet in [adapter, packed]:
        assert all(fraction(e) == 0 for e in packet['outward_errors'])
        assert fraction(packet['rounding_loss']) == 0 and fraction(packet['scaled_margin']) == scale * (gain-extra)
    for name in ['physical_generator_admitted', 'physical_cost_model_admitted', 'native_execution_performed', 'native_identity_admitted', 'deployment_authorized', 'global_optimum_claimed', 'kernel_numerical_acceptance_recomputed']:
        assert output[name] is False
    expected_workload_cases.append({'function': 'ndu_gate', 'arguments': words, 'expected': {'status': 'returned', 'values': [decision]}})
    rows.append({'id': case['id'], 'arguments_decimal_strings': list(map(str, words)), 'decision': decision,
                 'signed_transported_lower': [str(transported.numerator), str(transported.denominator)]})
workload_raw = q['workload_utf8'].encode()
assert pin(workload_raw) == q['workload_pin'] == {'bytes': 916, 'sha256': 'f8f5fab3d1d5fe96e1041a50587000e22db4323fb4046cbedaed8bd505e652ba'}
assert json.loads(workload_raw) == {'schema': 'hepta.hia.agent.workload.v1', 'cases': expected_workload_cases}
assert sum(row['decision'] for row in rows) == 4
assert q['summary'] == child_summary['mapping_summary']
assert q['summary']['total_pack_calls'] == 24 and q['summary']['integer_true'] == q['summary']['integer_false'] == 4
for name in ['risk_calls', 'H_calls', 'isqrt_calls', 'model_calls', 'provider_calls', 'native_calls', 'old_qualification_calls']:
    assert q['summary'][name] == 0
join = {'schema': 'hepta.saved8-fee-gate.root-actual-join.v1', 'status': 'PASS',
    'operation_key': actual['operation_key'], 'actual': pin(raw), 'freeze': pin(freeze_raw),
    'complete_source_before_after_equal': True, 'complete_input_before_use_after_equal': True,
    'interpreter_before_after_current_equal': True, 'outer_and_child_exit': 0, 'complete_dual_streams': True,
    'original_nonlinear_result': pin(old_raw), 'original_saved_acceptance': pin((EXEC / 'inputs/ROOT_SAVED_JOIN.original.json').read_bytes()),
    'entered': 8, 'returned': 8, 'integer_true': 4, 'integer_false': 4, 'fixed_rounding_loss_zero': True,
    'workload': pin(workload_raw), 'workload_has_explicit_repetition_settings': False,
    'rows': rows, 'actual_generator_or_physical_cost_admission': False, 'native_execution': False,
    'kernel_or_H_or_risk_or_pack_functions_rerun_by_root_join': 0,
    'scope': 'Independent saved-data arithmetic, binding and transport join for the fixed eight declared-model cases.',
    'cost_scope': '663268495 ns owner and 1123818872 ns parent overlap; neither is a complete fee calibration or net NDU benefit.'}
(OUT / 'ROOT_ACTUAL_JOIN.json').write_text(json.dumps(join, indent=2) + '\n')
(OUT / 'WORKLOAD_SAVED.original.json').write_bytes(workload_raw)
print(json.dumps({'status': 'PASS', 'actual': pin(raw), 'join': pin((OUT / 'ROOT_ACTUAL_JOIN.json').read_bytes()), 'rows': rows}))
