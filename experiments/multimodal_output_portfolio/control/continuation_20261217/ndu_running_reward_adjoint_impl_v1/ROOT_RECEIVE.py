import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / 'actual_one'
checks = 0


def check(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)


def read(name):
    return json.loads((OUT / name).read_text())


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


normal = json.loads((BASE / 'ROOT_ORIGINAL_EXECUTION.json').read_text())
check(normal['result']['exit_code'] == 0 and 'session_id' not in normal['result'], 'original completed command')
terminal = json.loads(normal['result']['output'])
expected_names = {'ADMISSION.json', 'CASE_RECORDS.json', 'REQUEST_TRACE.json', 'TEST_LOG.txt', 'RESULT.json', 'READBACK.json', 'MANIFEST.json'}
check({p.name for p in OUT.iterdir()} == expected_names, 'exact seven output files')
check(len(terminal['outputs']) == 7 and {x['name'] for x in terminal['outputs']} == expected_names, 'terminal output set')
for row in terminal['outputs']:
    actual = identity((OUT / row['name']).read_bytes())
    check(all(actual[k] == row[k] for k in actual), 'terminal output identity ' + row['name'])
manifest = read('MANIFEST.json')
check(manifest['payload_count'] == len(manifest['payloads']) == 6, 'manifest excludes itself')
for row in manifest['payloads']:
    check(identity((OUT / row['name']).read_bytes()) == {k: row[k] for k in ['bytes', 'sha256', 'git_blob']}, 'manifest original ' + row['name'])
check(manifest['payload_bytes'] == sum(x['bytes'] for x in manifest['payloads']), 'manifest total')
spec = json.loads((BASE / 'INPUT.json').read_text())
admission = read('ADMISSION.json')
check(admission['input'] == identity((BASE / 'INPUT.json').read_bytes()), 'original input')
check(admission['file_pins'] == spec['file_pins'], 'all declared source pins')
for row in spec['file_pins']:
    check(identity(Path(row['path']).read_bytes()) == {k: row[k] for k in ['bytes', 'sha256', 'git_blob']}, 'source unchanged ' + row['role'])
post = read('READBACK.json')
check(post['all_same_bytes'] and len(post['postimages']) == len(spec['file_pins']) + 1, 'complete postimage set')
for row in post['postimages']:
    check(row['same_bytes'] and identity(Path(row['path']).read_bytes()) == {k: row[k] for k in ['bytes', 'sha256', 'git_blob']}, 'exact postimage ' + row['path'])
result, trace = read('RESULT.json'), read('REQUEST_TRACE.json')
counts = {'graph_requests': 15, 'graph_returns': 10, 'graph_errors': 5, 'expected_rejections': 5, 'accepted_primary_passes': 8, 'probe_returns': 2, 'shared_three_Jacobian_contractions': 1}
check(result['counts'] == trace['counts'] == terminal['counts'] == counts, 'actual counts')
check(result['tests_run'] == 14 and not any(result[k] for k in ['failures', 'errors', 'skipped', 'work_error']), 'actual test outcomes')
check(result['status'] == terminal['status'] == manifest['status'] == 'COMPLETE_FIXED_RUNNING_REWARD_MENU', 'normal status')
check(result['work_CPU_nanoseconds'] <= 10_000_000_000 and result['work_wall_nanoseconds'] <= 20_000_000_000 and result['maximum_resident_bytes'] <= 134_217_728, 'actual resource envelope')
check(result['training_steps'] == result['H_or_native_calls'] == 0 and not result['Torch_loaded'], 'scope')
events = trace['events']
check(len(events) == 15 and [e['request_index'] for e in events] == list(range(1, 16)), 'actual request order')
check(sum(e['outcome'] == 'returned' for e in events) == 10, 'actual returns')
check(sum(e['outcome'] == 'raised' and e['exception_type'] == 'ValueError' for e in events) == 5, 'actual expected rejections')
menu = json.loads((BASE / 'FIXED_MENU.original.json').read_text())
records = read('CASE_RECORDS.json')['records']
check(len(records) == 14 and len({r['id'] for r in records}) == 14, 'case records')
by_id = {r['id']: r for r in records}
maximum = Fraction(0)


def close(value, exact, tolerance=Fraction(1, 500000000000)):
    global maximum
    check(isinstance(value, (float, int)) and math.isfinite(value), 'finite observed scalar')
    error = abs(Fraction(value) - Fraction(exact))
    maximum = max(maximum, error)
    check(error <= tolerance, 'exact rational expectation')


for case in menu['accepted_cases']:
    record = by_id[case['id']]
    check(record['status'] == 'PASS', 'accepted case passed')
    observed, targets = record['result'], case['expected_from_analytic_derivation']
    close(observed['value'], targets['value'])
    for family in ['terminal_gradient', 'edge_weight_gradient', 'reward_rate_gradient']:
        check(len(observed[family]) == len(targets[family]), 'gradient family shape')
        for a, b in zip(observed[family], targets[family]):
            close(a, b)
    close(observed['max_implicit_residual'], 0)
    check(next(e['result'] for e in events if e['id'] == case['id']) == observed, 'same actual API return')
for case in menu['rejected_cases']:
    record = by_id[case['id']]
    check(record['status'] == 'REJECTED_AS_EXPECTED' and record['exception_type'] == 'ValueError', 'reject case')
check(by_id['R_nan_rate']['actual_NaN_rate_constructed'], 'actual NaN input')
check(by_id['R_infinite_rate']['actual_positive_infinity_rate_constructed'], 'actual Infinity input')
check(by_id['D_shared_alias_and_unused_rate']['unreachable_nonzero_rate_Jacobian_times_exact_zero_cotangent'], 'unreachable rate chain')
close(result['shared_parameter_gradient'], Fraction(5, 144))
probe = by_id['P_fixed_shared_theta_pair']
check(probe['status'] == 'PASS' and len(probe['probes']) == 2, 'two original probes')
values = []
for p, offset in zip(probe['probes'], ['-1/65536', '1/65536']):
    check(p['theta'] == offset and p['status'] == 'RETURNED_AND_MATCHED', 'fixed probe')
    theta = Fraction(offset)
    exact = ((2 + theta/4) * (Fraction(5, 8) + 3*theta/64) + 2)/(6 + theta/4) - Fraction(1, 32) + theta/64
    check(Fraction(p['analytic_forward_value']) == exact, 'independent rational probe formula')
    close(p['result']['value'], exact)
    values.append(p['result']['value'])
fd = (values[1]-values[0]) * 32768
check(fd == result['central_difference'], 'reported finite difference from saved values')
check(abs(Fraction(fd)-Fraction(5,144)) <= Fraction(1,50000000), 'finite difference exact target')
check('Ran 14 tests' in (OUT / 'TEST_LOG.txt').read_text() and (OUT / 'TEST_LOG.txt').read_text().rstrip().endswith('OK'), 'actual unittest log')
receipt = {'normal': True, 'checks': checks, 'original_chunk_id': normal['result']['chunk_id'], 'exit_code': 0,
           'output_count': 7, 'counts': counts, 'maximum_error_against_exact_rationals': str(maximum),
           'maximum_error_float': float(maximum), 'shared_gradient': result['shared_parameter_gradient'],
           'finite_difference': fd, 'finite_difference_error_exact': str(abs(Fraction(fd)-Fraction(5,144))),
           'work_CPU_nanoseconds': result['work_CPU_nanoseconds'], 'work_wall_nanoseconds': result['work_wall_nanoseconds'],
           'maximum_resident_bytes': result['maximum_resident_bytes'], 'new_graph_evaluations_in_receiver': 0,
           'actual_model_training': False, 'HIA_execution': False, 'global_optimum_or_quality_claim': False}
with (BASE / 'ROOT_NORMAL.json').open('x') as stream:
    stream.write(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(receipt, ensure_ascii=False))
