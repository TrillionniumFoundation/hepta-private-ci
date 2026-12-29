"""Full saved-byte/record joins only; no solver, model, or source imports."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import io
import itertools
import json
import signal
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'ndu_theory/joint_allocation_exact_v1'
MF_SHA = 'bb681ca6819e71fb28cc6064ae03a733222fc16c2dd41cd5cc5eaff0c15536a0'
ZIP_SHA = 'c6c2edd634c78db0044dac18480b022491e521922cbd10aee6af5f9339e12b61'
JOB = '1a2bf772a25-49c7-f3f9'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-joint-allocation-exact-29c21622-v1'


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_json(path):
    return json.loads(path.read_bytes())


def envelope(path):
    value = read_json(path)
    need(value.get('isError') is False, 'Successful original tool response')
    return value.get('structuredContent') or json.loads(value['content'][0]['text'])


def literal(node):
    """Read only the frozen constant case grammar; do not execute cases.py."""
    if isinstance(node, ast.Constant):
        need(type(node.value) in (int, str, bool, type(None)), 'Constant grammar')
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [literal(item) for item in node.elts]
        return items if isinstance(node, ast.List) else tuple(items)
    if isinstance(node, ast.Dict):
        return {literal(k): literal(v) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = literal(node.operand)
        need(type(value) is int, 'Signed integer constant')
        return -value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        left, right = literal(node.left), literal(node.right)
        need(type(left) is list and type(right) is int and 0 <= right <= 8,
             'Finite source-list repetition only')
        return left * right
    raise ValueError('No executable source expression admitted')


def tuple_values(value):
    need(type(value) is dict and set(value) == {'tuple'}, 'Exact tuple projection')
    return value['tuple']


def original_zip(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(len(infos) == len({i.filename for i in infos}) and not z.comment,
         'No duplicate member or ZIP comment')
    result = {}
    for item in infos:
        p = PurePosixPath(item.filename)
        need(not p.is_absolute() and '..' not in p.parts and p.as_posix() == item.filename
             and not item.is_dir() and not item.flag_bits & 1
             and item.compress_type == zipfile.ZIP_STORED
             and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG),
             'Complete canonical stored regular member')
        body = z.read(item)
        need(len(body) == item.file_size, 'Complete member EOF and CRC')
        result[item.filename] = body
    z.close()
    return result


def main():
    signal.signal(signal.SIGALRM, lambda *unused: (_ for _ in ()).throw(TimeoutError()))
    signal.setitimer(signal.ITIMER_REAL, 30)
    terminal = ROOT / 'terminal_decoded'
    raw = (ROOT / 'ACTUAL_ORIGINALS.zip').read_bytes()
    need(pin(raw) == {'bytes': 1193983, 'sha256': ZIP_SHA}, 'Whole actual archive')
    files = original_zip(raw)
    report = read_json(terminal / 'ARCHIVE_REPORT.json')
    need(len(files) == 42 and report['passed'] is True and report['member_count'] == 42
         and report['members'] == {k: pin(v) for k, v in files.items()}
         and report['expanded_bytes'] == sum(map(len, files.values()))
         and report['path'] == REMOTE + '/first_exact_v1/ORIGINALS.zip'
         and {k: report[k] for k in ('bytes', 'sha256')} == pin(raw), 'Full archive report')
    for name in ('PROCESS.json', 'RESULT.json'):
        need(files[name] == (terminal / name).read_bytes(), 'Whole terminal bytes')
    doc = {k: json.loads(v) for k, v in files.items() if k.endswith('.json')}
    source = original_zip(files['SOURCE_ORIGINALS.zip'])
    mf = json.loads(source['SOURCE_MANIFEST.json'])
    need(pin(source['SOURCE_MANIFEST.json'])['sha256'] == MF_SHA
         and len(source) == 42 and set(source) == set(mf['files']) | {'SOURCE_MANIFEST.json'},
         'Nested full source closure')
    for name, body in source.items():
        need(body == (SOURCE / name).read_bytes(), 'All actual source bytes equal reviewed source')
        if name != 'SOURCE_MANIFEST.json':
            need(pin(body) == mf['files'][name], 'Every source manifest member')
    before = doc['SOURCE_BEFORE.json']
    need(before == doc['SOURCE_AFTER.json'] and before['files'] == {k: pin(v) for k, v in source.items()}
         and before['manifest'] == pin(source['SOURCE_MANIFEST.json'])
         and before['bytes'] == sum(map(len, source.values())), 'Full source before/after')
    normal = read_json(ROOT / 'ACTUAL_NORMAL_REQUEST.original.json')
    need(normal == read_json(ROOT.parent / 'ndu_theory/joint_allocation_exact_v1_delivery/NORMAL_REQUEST.json'),
         'Unmodified exact science normal')
    start = envelope(ROOT / 'ACTUAL_START.original.json')
    status = envelope(ROOT / 'ACTUAL_STATUS01.original.json')
    logs = envelope(ROOT / 'ACTUAL_LOGS01.original.json')
    need(start['job']['id'] == status['job_id'] == logs['job_id'] == JOB
         and start['reused'] is False and start['launch']['ok'] is True
         and all(start['job'][key] == normal[key] for key in ('args', 'executable', 'cwd', 'idempotency_key')),
         'One original exact normal/job association')
    need(status['state'] == 'succeeded' and status['exit_code'] == 0
         and all(status[key] is True for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
         and all(status[key] is False for key in ('timed_out', 'cancelled', 'automatic_retry')),
         'Complete actual normal terminal success')
    receipt_raw = (terminal / 'RECEIPT.json').read_bytes()
    need(bytes.fromhex(logs['stdout']['bytes_hex']) == receipt_raw
         and logs['stdout']['offset'] == 0 and logs['stdout']['next_offset'] == len(receipt_raw)
         and logs['stdout']['size'] == len(receipt_raw) and logs['stdout']['eof'] is True
         and logs['stderr']['bytes_hex'] == '' and logs['stderr']['next_offset'] == 0
         and status['log_bytes']['stdout'] == {'seen': len(receipt_raw), 'stored': len(receipt_raw)}
         and status['log_bytes']['stderr'] == {'seen': 0, 'stored': 0}, 'Full original stdout and empty stderr')
    receipt = json.loads(receipt_raw)
    need(receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors'] == []
         and receipt['source_manifest_sha256'] == MF_SHA and receipt['result'] == dict(name='RESULT.json', **pin(files['RESULT.json']))
         and {k: receipt['archive'][k] for k in ('bytes', 'sha256')} == pin(raw), 'Complete receipt')
    request = doc['REQUEST.json']
    need(request == {'root': REMOTE + '/source_package', 'source_sha': MF_SHA, 'output': REMOTE + '/first_exact_v1'},
         'Recorded exact source/output request')
    index = doc['RECORD_INDEX.json']
    rows = tuple_values(index['records'])
    need(len(rows) == index['record_count'] == 34 and index['each_record_complete_and_durable'] is True
         and index['per_face_durability_claimed'] is False, '34 complete records; no per-face durability overclaim')
    need(index['complete_file_prefix'] == {k: dict(name=k, **pin(v)) for k, v in files.items() if k != 'RECORD_INDEX.json'}
         and index['bytes_before_index'] == sum(len(v) for k, v in files.items() if k != 'RECORD_INDEX.json'),
         'Complete original final-index prefix')
    records = []
    for i, row in enumerate(rows, 1):
        name = 'records/%03d.original.json' % i
        value = doc[name]
        need(row == dict(sequence=i, label=value['label'], name=name, durable=True, **pin(files[name]))
             and value['sequence'] == i, 'Every complete durable record/ACK')
        records.append(value)
    definitions = {}
    for node in ast.parse(source['source/cases.py']).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            definitions[node.targets[0].id] = literal(node.value)
    result = doc['RESULT.json']
    cases = tuple_values(result['cases'])
    need(result['passed'] is True and len(cases) == 6, 'Six actual completed cases')
    face_order = [(list(face), active) for face in itertools.product(('L', 'F', 'U'), repeat=4) for active in (False, True)]
    case_rows = []
    total_operations = 0
    for i, (case, definition) in enumerate(zip(cases, definitions['CASES'])):
        request, solve, baseline, verified, compared = records[5*i:5*i+5]
        labels = ['REQUEST', 'SOLVER_RETURN', 'BASELINES_RETURN', 'KKT_VERIFICATION_RETURN', 'COMPARISON_VERIFICATION_RETURN']
        need([r['label'] for r in records[5*i:5*i+5]] == ['%02d.%s.%s' % (i, definition['id'], label) for label in labels], 'Fixed case order')
        need(request['value'] == definition and case['case'] == definition['id'], 'Whole preregistered equation input')
        answer, checks, comparison = solve['value'], verified['value'], compared['value']
        faces = tuple_values(answer['faces'])
        need(answer['face_attempts'] == len(faces) == 162
             and [(tuple_values(f['face']), f['budget_active']) for f in faces] == face_order,
             'Every original L/F/U and budget face in exact order')
        need(checks['passed'] is True and len(checks['checks']) == 8 and all(v is True for v in checks['checks'].values())
             and comparison['passed'] is True and len(comparison['checks']) == 12
             and all(v is True for v in comparison['checks'].values()), 'All original 120 positive verifier conditions')
        for key in ('allocation', 'lambda', 'mu', 'nu'):
            need(case[key] == answer[key], 'Summary uses actual returned KKT witness')
        need(case['joint_value'] == answer['value'] == checks['objective'] == comparison['joint_value']
             == {'rational': definition['expected']['optimum']}, 'Exact manual optimum value matches independent actual return')
        for summary, returned, expected in [('single_value', 'greedy_value', 'greedy'), ('uniform_value', 'uniform_value', 'uniform')]:
            need(case[summary] == comparison[returned] == {'rational': definition['expected'][expected]}, 'Both fixed exact comparator values')
        need(case['gaps'] == comparison['gaps'] == {'joint_minus_greedy': {'rational': definition['expected']['greedy_gap']},
             'joint_minus_uniform': {'rational': definition['expected']['uniform_gap']}}, 'Both saved exact differences')
        for key, row in zip(('request', 'solver', 'baselines', 'verification', 'comparison_verification'), rows[5*i:5*i+5]):
            need(case[key] == row, 'Case summary points to full original record')
        operations = sum(r['value']['arithmetic_operations'] for r in (solve, baseline, verified, compared))
        need(operations == case['operations'], 'Actual saved arithmetic count')
        total_operations += operations
        case_rows.append({k: case[k] for k in ('case', 'allocation', 'joint_value', 'single_value', 'uniform_value', 'gaps', 'budget_slack')})
    negative_rows = []
    for i, negative in enumerate(tuple_values(result['negative_controls'])):
        request, returned = records[30+2*i:32+2*i]
        value = returned['value']; condition = negative['expected_failed_condition']
        need(request['value']['definition'] == definitions['NEGATIVE_CONTROLS'][i]
             and value['passed'] is False and len(value['checks']) == 8
             and [k for k, v in value['checks'].items() if v is False] == [condition]
             and all(v is True for k, v in value['checks'].items() if k != condition)
             and negative['rejection_observed'] is True
             and negative['request'] == rows[30+2*i] and negative['return'] == rows[31+2*i],
             'Each intended damaged witness fails only its declared relation')
        total_operations += negative['operations']
        negative_rows.append({'id': negative['id'], 'sole_failed_condition': condition})
    need(result['counts'] == {'case_solves': 6, 'face_attempts': 972, 'KKT_verifications': 8,
         'comparison_verifications': 6, 'single_line_returns': 24, 'uniform_returns': 6,
         'complete_records': 34, 'positive_boolean_conditions': 120, 'expected_rejection_gates': 2,
         'counted_arithmetic_operations': total_operations} and total_operations == 46795, 'All actual matrix counts')
    process = doc['PROCESS.json']
    need(process['error'] is None and process['preservation_errors'] == [] and not process['work_expired']
         and not process['cancelled'] and process['complete_original_records'] == 34
         and process['model_target_native_codec_interval_calls'] == 0
         and process['resources'] == receipt['resources'] == doc['ENVIRONMENT.json']['resources'], 'Complete actual process scope')
    review = {'schema': 'root.joint-allocation.saved-originals-review.v1', 'passed': True, 'job_id': JOB,
        'archive': pin(raw), 'complete_members': 42, 'nested_source_members': 42,
        'source_manifest_sha256': MF_SHA, 'complete_records': 34, 'actual_counts': result['counts'],
        'all_original_source_and_record_bytes_consumed': True, 'all_finite_face_returns_retained': True,
        'actual_cases': case_rows, 'actual_negative_controls': negative_rows,
        'work_seconds': float.fromhex(process['work_wall_seconds_hex']),
        'elapsed_seconds_at_receipt': float.fromhex(receipt['elapsed_seconds_hex']),
        'user_cpu_seconds': float.fromhex(process['user_cpu_seconds_hex']),
        'system_cpu_seconds': float.fromhex(process['system_cpu_seconds_hex']), 'max_rss_kib': process['max_rss_kib'],
        'saved_reader_source_imports_or_solver_calls': 0, 'saved_reader_model_native_codec_calls': 0,
        'original_same_run_independent_KKT_checks_not_reexecuted': True,
        'actual_scope': 'Six fixed synthetic rational concave quadratics, not real model quality or dynamic global optimality.'}
    (ROOT / 'ROOT_READBACK_REVIEW.json').open('x').write(json.dumps(review, sort_keys=True, indent=2) + '\n')
    print(json.dumps({k: review[k] for k in ('passed', 'job_id', 'complete_members', 'complete_records', 'actual_counts', 'work_seconds', 'elapsed_seconds_at_receipt')}))


if __name__ == '__main__':
    main()
