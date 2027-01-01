"""Read original bytes and gates after the one real run; never import scientific code."""
import argparse
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/ca8ebade3ce1/runtime_compute')
T = BASE / 'joint_mass26_local_transport_source_v2'
A = BASE / 'execution/joint_mass26_actual_local_v1'
H = BASE / 'joint_mass26_local_launch_record_v1'
RUN_SHA = '0d433828a63f23c6a485b1b706e55e980c37052814303479eb0b17bed289616d'


def require(value, name):
    if not value:
        raise ValueError(name)


def raw(path, cap=2097152):
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'NO_SYMLINK')
    require(path.is_file() and path.stat().st_size <= cap, 'BOUNDED_REGULAR_FILE')
    return path.read_bytes()


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def decoded(path):
    return json.loads(raw(path))


def scan(root):
    result = {}
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'NO_TREE_SYMLINK')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = pin(raw(path))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--terminal-json', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    terminal_raw = raw(Path(args.terminal_json))
    terminal = json.loads(terminal_raw)
    require(terminal['exit_code'] == 0 and not terminal.get('session_id'), 'AUTHORITATIVE_TOOL_EXIT_ZERO')
    run_raw = raw(T / 'LOCAL_RUN_V1.json')
    require(pin(run_raw)['sha256'] == RUN_SHA, 'FROZEN_RUN')
    run = json.loads(run_raw)
    before = scan(A)
    names = {'science/' + name for name in run['normal_science_paths']}
    names |= {'science.stdout.log', 'science.stderr.log', 'RUN_RECEIPT.json', 'ARTIFACT_MANIFEST.json'}
    require(set(before) == names and len(before) == 114, 'EXACT_114_ORIGINALS')
    receipt, manifest = decoded(A / 'RUN_RECEIPT.json'), decoded(A / 'ARTIFACT_MANIFEST.json')
    q, gate = decoded(A / 'science/QUALIFICATION.json'), decoded(A / 'science/TERMINAL_GATE.json')
    require(receipt['passed_before_final_exit'] is True and manifest['passed_before_final_exit'] is True
            and manifest['scientific_passed'] is True and q['passed'] is True and gate['passed'] is True,
            'SAVED_SUCCESS_AND_REAL_EXIT')
    supervision = receipt['supervision']
    require(supervision['passed'] is True and supervision['scientific_exit_code'] == 0
            and supervision['complete_tree_quiescent'] is True and supervision['scientific_seconds'] <= 60
            and receipt['complete_tree_quiescent'] is True and manifest['complete_tree_quiescent'] is True,
            'ECHILD_AND_ORIGINAL_TREE_BUDGET')
    require(receipt['source_before'] == receipt['source_after'] == run['source_originals']
            and receipt['transport_before'] == receipt['transport_after'] == run['transport_files'], 'BEFORE_AFTER_IDENTITIES')
    manifest_rows = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in manifest['files_excluding_self']}
    require(manifest_rows == {k: v for k, v in before.items() if k != 'ARTIFACT_MANIFEST.json'}
            and len(manifest['files_excluding_self']) == 113, 'MANIFEST_113_EXACT')
    science = {k.removeprefix('science/'): v for k, v in before.items() if k.startswith('science/')}
    terminal_rows = {r['path']: {k: r[k] for k in ('bytes', 'sha256')} for r in gate['files_before_this_record']}
    require(terminal_rows == {k: v for k, v in science.items() if k != 'TERMINAL_GATE.json'}
            and len(gate['files_before_this_record']) == 109, 'TERMINAL_109_EXACT')
    for filename, count in [('CASE_SEAL.json', 79), ('REFERENCE_SEAL.json', 25)]:
        rows = decoded(A / 'science' / filename)['files']
        require(len(rows) == len({r['path'] for r in rows}) == count, 'PHASE_SEAL_COUNT')
        for row in rows:
            require(science[row['path']] == {k: row[k] for k in ('bytes', 'sha256')}, 'PHASE_SEAL_EXACT_BYTES')
    require(q['candidate_calls_attempted'] == 26 and q['reference_calls_attempted'] == 8
            and len(q['candidate_cases']) == 26 and len(q['reference_cases']) == 8
            and all(v is True for v in q['gates'].values()), 'ACTUAL_26_8_GATES')
    require([r['id'] for r in q['candidate_cases']] == run['positive_ids'] + [r[0] for r in run['negative_specs']]
            and [r['id'] for r in q['reference_cases']] == run['positive_ids'], 'ORIGINAL_LITERAL_CASE_IDS')
    require(all(r['passed'] is True for r in q['candidate_cases'] + q['reference_cases']), 'ORIGINAL_CASE_PASS')
    host = {name: pin(raw(H / name)) for name in ('HOST_STDOUT.log', 'HOST_STDERR.log')}
    host_bytes = sum(r['bytes'] for r in host.values())
    require(host_bytes <= 131072, 'ACTUAL_HOST_BYTES')
    stdout = json.loads(raw(H / 'HOST_STDOUT.log'))
    require(stdout['passed_before_final_exit'] is True and stdout['complete_tree_quiescent'] is True
            and stdout['scientific_process_created'] is True and stdout['elapsed_seconds'] < 82, 'HOST_TERMINAL_ORIGINAL')
    for field, filename in [('run_receipt', 'RUN_RECEIPT.json'), ('artifact_manifest', 'ARTIFACT_MANIFEST.json')]:
        require(all(stdout[field][k] == before[filename][k] for k in ('bytes', 'sha256')), 'HOST_ORIGINAL_PIN')
    static = {}
    for key, root in [('source_originals', Path(run['source_root'])), ('transport_files', T)]:
        for name, expected in run[key].items():
            body = raw(root / name)
            require(pin(body) == expected, 'CURRENT_SOURCE_IDENTITY')
            static[str(root / name)] = pin(body)
    for row in run['support_files'] + run['prerequisite_files']:
        body = raw(Path(row['path']))
        require(pin(body) == {k: row[k] for k in ('bytes', 'sha256')}, 'CURRENT_SUPPORT_IDENTITY')
        static[row['path']] = pin(body)
    static[str(T / 'LOCAL_RUN_V1.json')] = pin(run_raw)
    auth = raw(T / 'LOCAL_EXECUTION_AUTHORIZATION_V1.json')
    static[str(T / 'LOCAL_EXECUTION_AUTHORIZATION_V1.json')] = pin(auth)
    require(json.loads(auth)['run'] == pin(run_raw), 'AUTH_RUN_PIN')
    static_bytes, actual_bytes = sum(r['bytes'] for r in static.values()), sum(r['bytes'] for r in before.values())
    require(static_bytes <= 2097152 and static_bytes == receipt['admission']['inclusive_static_source_bytes'], 'ACTUAL_STATIC_BYTES')
    require(actual_bytes == manifest['bytes_including_self'] and len(before) == manifest['files_including_self'], 'INCLUSIVE_MANIFEST')
    require(actual_bytes <= 31326208 and actual_bytes + host_bytes + static_bytes <= 33554432
            and len(before) + len(host) <= 128, 'WHOLE_CAPACITY')
    require(scan(A) == before, 'READ_ONLY_BEFORE_AFTER')
    output = Path(args.output)
    output.mkdir(mode=0o700, exist_ok=False)
    report = {'schema': 'hepta.joint26.local-actual-readback.v1', 'passed': True, 'request_id': run['request_id'],
              'tool_terminal': {'path': args.terminal_json, **pin(terminal_raw)}, 'actual_originals': before,
              'host_streams': host, 'static_inputs': static, 'actual_bytes': actual_bytes, 'host_bytes': host_bytes,
              'static_bytes': static_bytes, 'whole_bytes': actual_bytes + host_bytes + static_bytes,
              'new_output_files': len(before) + len(host), 'candidate_calls': 26, 'reference_calls': 8,
              'positive_cases': 8, 'rejections': 18, 'candidate_work_attempts': q['candidate_work_attempts'],
              'reference_arithmetic_steps': q['reference_arithmetic_steps'], 'case_gates': q['gates'],
              'supervision': supervision, 'environment': receipt['environment'],
              'qualification': science['QUALIFICATION.json'], 'terminal_gate': science['TERMINAL_GATE.json'],
              'read_only': True, 'candidate_or_reference_imports': 0, 'new_scientific_calls': 0,
              'originals_before_after_equal': True, 'full_host_cost': q['full_host_cost'],
              'physical_calibration': q['physical_calibration'], 'execution_authority': q['execution_authority']}
    data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    (output / 'ACTUAL_READBACK_V1.json').open('xb').write(data)
    print(json.dumps({'passed': True, 'report': str(output / 'ACTUAL_READBACK_V1.json'), **pin(data),
                      'actual_bytes': actual_bytes, 'host_bytes': host_bytes, 'static_bytes': static_bytes,
                      'candidate_work_attempts': q['candidate_work_attempts'],
                      'reference_arithmetic_steps': q['reference_arithmetic_steps']}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
