"""Create-only metadata build; AST/hash/literal reads only, zero scientific imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

ROOT = Path(__file__).resolve(strict=True).parent
WORK = ROOT.parent.parent
SOURCE = WORK / 'general_persistent/joint_mass_sensitivity_qualification_source_v1'
ACTUAL = ROOT.parent / 'execution/joint_mass26_actual_local_v1'
LAUNCH = ROOT.parent / 'joint_mass26_local_launch_record_v1'
PYTHON = Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12')
PY_SHA = 'ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796'
TIMEOUT = Path('/usr/bin/timeout')
TIMEOUT_SHA = '6ca1891dfc0b05d7680770c2884c0391b92467c7bb6500a5c84677e6481739f1'
GATES = [
    (WORK / 'root_reviews/joint26_source_v1/ROOT_INDEPENDENT_QUALIFICATION_REVIEW_V1.json',
     '406e4d3ac361f9311d83ab80bfd109e890f0da96d990b2839e37cc603a52dd39'),
    (WORK / 'root_reviews/belief28_actual_v1/ROOT_ACTUAL_READBACK_V1.json',
     'fe92a48934a09b60b96a9f7e0c1c5545cdf16fdd35ebf4da7529e91d35b54407'),
    (WORK / 'natural_persistent/belief28_local_transport_review_v1/INDEPENDENT_SOURCE_REVIEW_V1.json',
     'b433d390dbdea1c2df7d0b9813dd21516a992022c946f50b4ef98ad507a5f98a')]
GENERATED = ['SOURCE_FREEZE_V1.json', 'LOCAL_RUN_V1.json', 'LOCAL_INVOCATION_V1.json',
             'SOURCE_CANDIDATE_V1.json', 'BUILD_RECEIPT_V1.json']


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
            'git_blob_sha1': hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest(),
            'lines': len(body.splitlines())}


def read(path):
    require(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents)),
            'ABSOLUTE_NO_SYMLINK')
    require(path.is_file() and path.stat().st_size <= 16777216, 'BOUNDED_REGULAR_INPUT')
    return path.read_bytes()


def small_pin(body):
    row = identity(body)
    return {k: row[k] for k in ('bytes', 'sha256')}


def literal_constants(path, names):
    tree = ast.parse(read(path), filename=str(path))
    result = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in names:
                    result[target.id] = ast.literal_eval(node.value)
    require(set(result) == set(names), 'EXACT_LITERAL_CONSTANTS')
    return result


def put(name, data):
    raw = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    require(len(raw) <= 524288, 'BUILD_METADATA_FILE_CAP')
    with (ROOT / name).open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    require(read(ROOT / name) == raw, 'CREATE_ONLY_READBACK')
    return {'path': str(ROOT / name), **identity(raw)}


def main():
    started = time.monotonic()
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and platform.python_version() == '3.12.16',
            'BUILD_PYTHON_FLAGS_VERSION')
    original_affinity = sorted(os.sched_getaffinity(0))
    selected = original_affinity[0]
    os.sched_setaffinity(0, {selected})
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    for name in GENERATED + ['LOCAL_EXECUTION_AUTHORIZATION_V1.json']:
        require(not (ROOT / name).exists(), 'NEW_METADATA_ONLY')
    require(not ACTUAL.exists() and not LAUNCH.exists(), 'FRESH_ACTUAL_AND_HOST_LOG_ROOTS')
    require(ACTUAL.parent.is_dir(), 'EXISTING_ACTUAL_PARENT')
    contract = literal_constants(ROOT / 'local_binding.py', {'CAPS', 'REQUEST', 'ACTIVE', 'FREEZE_SHA'})
    caps, request = contract['CAPS'], contract['REQUEST']
    scientific = literal_constants(SOURCE / 'science_repo/joint_mass_qualification_v1/q_contract.py',
                                   {'POSITIVE_IDS', 'NEGATIVE_SPECS', 'TOP_FILES'})
    positives, negatives = list(scientific['POSITIVE_IDS']), list(scientific['NEGATIVE_SPECS'])
    cases = positives + [row[0] for row in negatives]
    require(len(positives) == 8 and len(negatives) == 18 and len(set(cases)) == 26, 'EXACT_CASES')
    names = list(scientific['TOP_FILES'])
    names += [f'cases/{case}/{suffix}.json' for case in cases for suffix in ('ENTERED', 'OBSERVED')]
    names += [f'reference/{case}/{suffix}.json' for case in positives for suffix in ('ENTERED', 'OBSERVED')]
    names += [f'partial/candidate_{i:02d}.json' for i in range(1, 27)]
    names += [f'partial/reference_{i:02d}.json' for i in range(1, 9)]
    normal = sorted(names)
    budget = json.loads(read(SOURCE / 'CALL_AND_ARTIFACT_BUDGET_V1.json'))
    require(normal == budget['science_output']['expected_normal_paths'] and len(set(normal)) == 110
            and budget['science_output']['failure_only_paths'] == ['FAILURE.json'], 'LITERAL_WRITER_NAMES')
    source_bodies = {}
    for path in SOURCE.rglob('*'):
        require(not path.is_symlink() and path.suffix != '.pyc', 'SOURCE_LINK_OR_BYTECODE')
        if path.is_file():
            source_bodies[path.relative_to(SOURCE).as_posix()] = read(path)
    require(len(source_bodies) == 34, 'EXACT_34_SOURCE_ORIGINALS')
    science_freeze = json.loads(source_bodies['SOURCE_FREEZE_V1.json'])
    require(identity(source_bodies['SOURCE_FREEZE_V1.json'])['sha256'] == contract['FREEZE_SHA'], 'SOURCE_FREEZE_PIN')
    require(science_freeze['schema'] == 'hepta.joint-mass-qualification-freeze.v1'
            and len(science_freeze['files']) == 26, 'EXACT_26_PAYLOADS')
    for row in science_freeze['files']:
        require(all(identity(source_bodies[row['path']])[k] == row[k]
                    for k in ('bytes', 'sha256', 'git_blob_sha1', 'lines')), 'FROZEN_PAYLOAD_EXACT')
    ast_rows = []
    payload_names = sorted(contract['ACTIVE'] | {'BUILD_RUN.py', 'PROTOCOL_V1_ZH.md', 'INHERITED_FILES_V1.json'})
    transport_bodies = {name: read(ROOT / name) for name in payload_names}
    for path, body in [(SOURCE / k, v) for k, v in source_bodies.items()] + [(ROOT / k, v) for k, v in transport_bodies.items()]:
        if path.suffix == '.py':
            tree = ast.parse(body, filename=str(path))
            imports = sorted({n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
                             | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names})
            ast_rows.append({'path': str(path), 'imports': imports, 'parsed_only': True})
    require(len(ast_rows) == 25, 'EIGHTEEN_SCIENCE_SEVEN_TRANSPORT_AST')
    inherited = json.loads(transport_bodies['INHERITED_FILES_V1.json'])
    require(identity(transport_bodies['actions_io.py'])['sha256'] ==
            'd607e13ae3231423ee744aa30e2a4276fd15d7a72881f95c6e85560736da6c1d', 'INHERITED_IO')
    require(identity(transport_bodies['completion_supervisor.py'])['sha256'] ==
            'acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048', 'INHERITED_SUPERVISOR')
    prerequisites = []
    basis_bodies = {str(SOURCE / k): v for k, v in source_bodies.items()}
    basis_bodies.update({str(ROOT / k): v for k, v in transport_bodies.items()})
    for path, sha in GATES:
        body = read(path)
        require(identity(body)['sha256'] == sha, 'PREREQUISITE_IDENTITY')
        prerequisites.append({'path': str(path), **small_pin(body)})
        basis_bodies[str(path)] = body
    gate = json.loads(basis_bodies[str(GATES[0][0])])
    require(gate['status'] == 'PASS_SOURCE_READY_FOR_CONCRETE_RUNTIME', 'ROOT_SOURCE_ACCEPTANCE')
    for path, sha in [(PYTHON, PY_SHA), (TIMEOUT, TIMEOUT_SHA)]:
        body = read(path)
        require(identity(body)['sha256'] == sha, 'EXECUTABLE_IDENTITY')
        basis_bodies[str(path)] = body
    freeze_pin = put('SOURCE_FREEZE_V1.json', {'schema': 'hepta.joint26.local-transport-source-freeze.v1',
        'status': 'SOURCE_ONLY', 'files': [{'path': name, **identity(transport_bodies[name])} for name in payload_names],
        'active_runtime_files': sorted(contract['ACTIVE']), 'inherited_originals': inherited,
        'candidate_imports': 0, 'scientific_calls': 0, 'reference_calls': 0})
    support = [{'path': str(ROOT / name), **small_pin(read(ROOT / name))}
               for name in ('BUILD_RUN.py', 'PROTOCOL_V1_ZH.md', 'INHERITED_FILES_V1.json', 'SOURCE_FREEZE_V1.json')]
    science_argv = [str(PYTHON), '-I', '-B', str(SOURCE / 'RUN_QUALIFICATION.py'), '--source-root', str(SOURCE),
                   '--source-freeze', str(SOURCE / 'SOURCE_FREEZE_V1.json'), '--source-freeze-sha256', contract['FREEZE_SHA'],
                   '--output', str(ACTUAL / 'science')]
    run = {'schema': 'hepta.joint26.local-run.v1', 'status': 'FINAL_AUTHORIZATION_REQUIRED', 'request_id': request,
        'execution_route': 'local_executor', 'maximum_scientific_executions': 1, 'actions_activation': False,
        'external_data_inputs': [], 'source_gate_status': 'ROOT_ACCEPTED', 'caps': caps,
        'source_root': str(SOURCE), 'transport_root': str(ROOT), 'actual_root': str(ACTUAL),
        'actual_parent': str(ACTUAL.parent), 'host_log_root': str(LAUNCH), 'selected_cpu': selected,
        'python_binary': {'path': str(PYTHON), **small_pin(basis_bodies[str(PYTHON)])},
        'timeout_binary': {'path': str(TIMEOUT), **small_pin(basis_bodies[str(TIMEOUT)])},
        'python_observation': {'version': platform.python_version(), 'platform': sys.platform,
                               'build_original_affinity': original_affinity, 'aggregate_cgroup_proved': False},
        'source_originals': {name: small_pin(body) for name, body in sorted(source_bodies.items())},
        'transport_files': {name: small_pin(transport_bodies[name]) for name in sorted(contract['ACTIVE'])},
        'support_files': support, 'prerequisite_files': prerequisites,
        'science_freeze': small_pin(source_bodies['SOURCE_FREEZE_V1.json']), 'science_argv': science_argv,
        'positive_ids': positives, 'negative_specs': negatives, 'normal_science_paths': normal,
        'failure_only_science_paths': ['FAILURE.json'], 'normal_actual_files': 114,
        'normal_new_files_including_host_logs': 116, 'host_text_maximum_bytes': 131072,
        'retained_actual_maximum_bytes': 31326208, 'late_failure_preserves_earlier_true_records': True,
        'success_requires_actual_exit_zero_ECHILD_complete_final_inventory_and_host_byte_readback': True,
        'old_unknown_requests_touched': False, 'git_api_calls': 0}
    run_pin = put('LOCAL_RUN_V1.json', run)
    static_bytes = (sum(len(v) for v in source_bodies.values())
                   + sum(len(transport_bodies[n]) for n in contract['ACTIVE'])
                   + sum(r['bytes'] for r in support + prerequisites) + run_pin['bytes'])
    require(static_bytes + 65536 <= caps['static_source_bytes'], 'STATIC_PLUS_MAXIMUM_AUTHORIZATION_CAP')
    invocation = put('LOCAL_INVOCATION_V1.json', {'schema': 'hepta.joint26.local-invocation.v1',
        'status': 'FINAL_AUTHORIZATION_REQUIRED', 'request_id': request, 'cwd': str(ROOT),
        'argv': [str(TIMEOUT), '--signal=KILL', '90s', str(PYTHON), '-I', '-B', str(ROOT / 'RUN_LOCAL.py'),
                 '--run', str(ROOT / 'LOCAL_RUN_V1.json'), '--run-sha256', run_pin['sha256'],
                 '--authorization', str(ROOT / 'LOCAL_EXECUTION_AUTHORIZATION_V1.json'),
                 '--authorization-sha256', '<ROOT_FINAL_AUTHORIZATION_SHA256>'],
        'environment': {'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1'},
        'stdout': str(LAUNCH / 'HOST_STDOUT.log'), 'stderr': str(LAUNCH / 'HOST_STDERR.log'),
        'host_log_root_create_only': True, 'automatic_retries': 0, 'run': run_pin,
        'authorization_must_be_separately_written_by_root': True})
    candidate = put('SOURCE_CANDIDATE_V1.json', {'schema': 'hepta.joint26.local-source-candidate.v1',
        'status': 'SOURCE_ONLY_FINAL_RUN_REVIEW_REQUIRED', 'transport_freeze': freeze_pin,
        'run': run_pin, 'invocation': invocation, 'active_runtime_paths': [str(ROOT / n) for n in sorted(contract['ACTIVE'])],
        'protocol': {'path': str(ROOT / 'PROTOCOL_V1_ZH.md'), **identity(transport_bodies['PROTOCOL_V1_ZH.md'])},
        'science_payloads': 26, 'source_originals': 34, 'AST_only': len(ast_rows),
        'candidate_imports': 0, 'candidate_calls': 0, 'reference_calls': 0,
        'static_inputs_without_final_auth_bytes': static_bytes,
        'scope': 'Exact finite synthetic joint-mass derivatives only; no physical calibration or full cost.'})
    before = {path: identity(body) for path, body in sorted(basis_bodies.items())}
    after = {path: identity(read(Path(path))) for path in before}
    require(before == after and not ACTUAL.exists() and not LAUNCH.exists(), 'BUILD_ORIGINALS_UNCHANGED_NO_ACTUAL')
    require(time.monotonic() - started < 30, 'METADATA_BUILD_DEADLINE')
    receipt = put('BUILD_RECEIPT_V1.json', {'schema': 'hepta.joint26.local-metadata-build-receipt.v1',
        'passed': True, 'before': before, 'after': after, 'AST_only': ast_rows, 'literal_names_match': True,
        'candidate_imports': 0, 'candidate_calls': 0, 'reference_calls': 0, 'provider_calls': 0,
        'actual_directory_created': False, 'host_log_root_created': False, 'run': run_pin, 'candidate': candidate,
        'generated_before_receipt': [freeze_pin, run_pin, invocation, candidate],
        'static_source_bytes_plus_max_auth': static_bytes + 65536,
        'elapsed_before_receipt_seconds': time.monotonic() - started})
    print(json.dumps({'passed': True, 'run': run_pin, 'freeze': freeze_pin, 'candidate': candidate,
                      'invocation': invocation, 'build_receipt': receipt, 'science_calls': 0}, sort_keys=True), flush=True)
    require(time.monotonic() - started < 30, 'METADATA_BUILD_FINAL_DEADLINE')


if __name__ == '__main__':
    main()
