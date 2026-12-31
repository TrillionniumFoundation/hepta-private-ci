"""Metadata-only exact portable packer. It never imports scientific modules."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import time
import zlib

ACTIVE = ('RUN_TASK.py', 'transport_driver.py', 'transport_binding.py', 'science_child.py',
          'result_checks.py', 'archive_io.py', 'actions_io.py', 'completion_supervisor.py')
EXPECTED_FREEZE = 'f74e7bb770dad9449aa268675b3bc66315d01eb820b5369344542a745846b46d'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def body(path, expected=None):
    if path.is_symlink() or not path.is_file():
        raise ValueError('REGULAR_SOURCE_REQUIRED')
    raw = path.read_bytes()
    if len(raw) > 2097152:
        raise ValueError('INPUT_FILE_CAP')
    if expected is not None and any(pin(raw)[k] != expected[k] for k in ('bytes', 'sha256')):
        raise ValueError('EXACT_INPUT:' + str(path))
    return raw


def dump(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       indent=2) + '\n').encode('ascii')


def literals(raw, names):
    tree = ast.parse(raw)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in names:
                found[name] = ast.literal_eval(node.value)
    if set(found) != set(names):
        raise ValueError('REQUIRED_LITERAL_NAMES')
    return found


def validate_prerequisite_names(binding_raw, names):
    # Bind this metadata regression to the runtime's actual rejection predicate.
    tree = ast.parse(binding_raw)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name == 'load_binding']
    if len(functions) != 1:
        raise ValueError('BINDING_LOAD_FUNCTION')
    calls = [n for n in ast.walk(functions[0])
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == 'require' and len(n.args) == 2
             and isinstance(n.args[1], ast.Constant)
             and n.args[1].value == 'PREREQUISITE_NAME']
    expected = ast.parse("'/' not in name and name.endswith('.json')", mode='eval').body
    if len(calls) != 1 or ast.dump(calls[0].args[0]) != ast.dump(expected):
        raise ValueError('EXACT_RUNTIME_PREREQUISITE_PREDICATE')
    for name in names:
        if type(name) is not str or '/' in name or not name.endswith('.json'):
            raise ValueError('PREREQUISITE_NAME')
    return {'runtime_predicate_ast_exact': True, 'accepted_names': sorted(names)}


def main():
    started = time.monotonic()
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--config-sha256', required=True)
    ap.add_argument('--transport-freeze-sha256', required=True)
    a = ap.parse_args()
    here = Path(__file__).resolve(strict=True).parent
    config_path = Path(a.config).resolve(strict=True)
    config_raw = body(config_path)
    if pin(config_raw)['sha256'] != a.config_sha256:
        raise ValueError('CONFIG_SHA')
    cfg = json.loads(config_raw)
    if cfg['schema'] != 'hepta.dyadic32.metadata-build-config.v1':
        raise ValueError('BUILD_CONFIG_SCHEMA')
    freeze_path = here / 'TRANSPORT_SOURCE_FREEZE_V1.json'
    freeze_raw = body(freeze_path)
    if pin(freeze_raw)['sha256'] != a.transport_freeze_sha256:
        raise ValueError('TRANSPORT_FREEZE_SHA')
    freeze = json.loads(freeze_raw)
    before = {str(config_path): pin(config_raw), str(freeze_path): pin(freeze_raw)}
    transport = {}
    for row in freeze['files']:
        path = here / row['path']
        raw = body(path, row)
        transport[row['path']] = raw
        before[str(path)] = pin(raw)
        if path.suffix == '.py':
            ast.parse(raw, filename=str(path))
    if not set(ACTIVE).issubset(transport):
        raise ValueError('ACTIVE_TRANSPORT_COMPLETE')
    caps = literals(transport['transport_binding.py'], {'CAPS'})['CAPS']
    source = Path(cfg['source_root']).resolve(strict=True)
    originals = {}
    for path in sorted(source.rglob('*')):
        if path.is_symlink():
            raise ValueError('SOURCE_SYMLINK')
        if path.is_file():
            raw = body(path)
            originals[path.relative_to(source).as_posix()] = raw
            before[str(path)] = pin(raw)
            if path.suffix == '.py':
                ast.parse(raw, filename=str(path))
    if len(originals) != 67 or pin(originals['SOURCE_FREEZE_V2.json'])['sha256'] != EXPECTED_FREEZE:
        raise ValueError('EXACT_67_ORIGINALS')
    science = json.loads(originals['SOURCE_FREEZE_V2.json'])
    if len(science['payload']) != 63:
        raise ValueError('SIXTY_THREE_SCIENCE_PAYLOADS')
    for row in science['payload']:
        raw = originals[row['relative_path']]
        actual = {**pin(raw), 'lines': len(raw.splitlines()), 'git_blob_sha1': hashlib.sha1(
            b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}
        if any(actual[k] != row[k] for k in ('bytes', 'sha256', 'lines')):
            raise ValueError('ORIGINAL_SCIENCE_IDENTITY')
    if science['schema'] != 'hepta.dyadic.qualification-source-freeze.v2':
        raise ValueError('ORIGINAL_SCIENCE_SCHEMA')
    required_source = {row['relative_path'] for row in science['payload']}
    required_source |= {'SOURCE_FREEZE_V2.json', 'SOURCE_LOCATIONS_V2.json',
                        'SOURCE_CANDIDATE_V2.json', 'AUTHOR_READBACK_V2.json'}
    if required_source != set(originals):
        raise ValueError('ORIGINAL_SOURCE_EXACT_SET')
    contract = originals['science_repo/dyadic_endpoint_qualification_v2/q_contract.py']
    values = literals(contract, {'POSITIVE_IDS', 'REJECTION_CODES', 'CONTROL_NAMES'})
    positive = list(values['POSITIVE_IDS'])
    negative = [list(row) for row in values['REJECTION_CODES']]
    cases = positive + [row[0] for row in negative]
    file_caps = {name: 65536 for name in values['CONTROL_NAMES']}
    for case in cases:
        file_caps['inputs/' + case + '.bin'] = 65536
        file_caps['candidate/' + case + '.json'] = 65536
    file_caps['inputs/P07_full_source_bit_width.bin'] = 262144
    file_caps['inputs/R13_source_bit_overflow.bin'] = 131072
    file_caps['inputs/R14_opaque_evidence_capacity.bin'] = 1114112
    for case in positive:
        file_caps['candidate/' + case + '.result.bin'] = 2097152
        for field in ('source', 'evidence'):
            file_caps['candidate/' + case + '.' + field + '.wire'] = 524287
        file_caps['postseal/' + case + '.backend.json'] = 32768
        file_caps['postseal/' + case + '.checks.json'] = 131072
    normal = set(file_caps)
    file_caps.update({'candidate/UNEXPECTED_RETURN.bin': 2097152,
                      'candidate/UNEXPECTED_SOURCE.wire': 524287,
                      'candidate/UNEXPECTED_EVIDENCE.wire': 524287, 'FAILURE.json': 65536})
    if len(normal) != 104 or len(positive) != 8 or len(negative) != 16 or len(file_caps) != 108:
        raise ValueError('EXACT_LITERAL_ARTIFACT_AND_CASE_COUNTS')
    budget = json.loads(originals['OUTPUT_LIMITS_V2.json'])
    if (budget['normal_names'] != sorted(normal)
            or {r['path']: r['maximum_bytes'] for r in budget['file_caps']} != file_caps
            or budget['sum_of_all_file_caps'] != sum(file_caps.values())
            or sum(file_caps.values()) != 35192814
            or budget['total_science_bytes_cap'] != 41943040):
        raise ValueError('INDEPENDENT_BUDGET_LITERAL_CROSSCHECK')
    work = json.loads(originals['FIXED_WORK_AND_INPUTS_V2.json'])
    if (work['planned']['candidate_calls'] != 24
            or work['planned']['original_validate_calls_after_seal'] != 8
            or work['planned']['original_work_finish_calls'] != 8
            or work['planned']['directional_moments_calls'] != 0
            or work['upper_bounds']['phase_seconds'] != 180):
        raise ValueError('FIXED_WORK_CROSSCHECK')
    entry_tree = ast.parse(originals['science_repo/dyadic_endpoint_qualification_v2/q_entry.py'])
    flags = {node.args[0].value for node in ast.walk(entry_tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == 'add_argument' and node.args
             and isinstance(node.args[0], ast.Constant)}
    if flags != {'--source-root', '--source-freeze', '--source-freeze-sha256', '--output'}:
        raise ValueError('EXACT_SCIENCE_CLI_ARGUMENTS')
    try:
        validate_prerequisite_names(transport['transport_binding.py'], ['Q_ENTRY_REVISION_V2.patch'])
    except ValueError as error:
        if str(error) != 'PREREQUISITE_NAME':
            raise
    else:
        raise ValueError('NON_JSON_PREREQUISITE_REGRESSION_NOT_REJECTED')
    validate_prerequisite_names(transport['transport_binding.py'], cfg['prerequisites'])
    prerequisites = {}
    for name, row in cfg['prerequisites'].items():
        path = Path(row['path']).resolve(strict=True)
        raw = body(path, row)
        prerequisites[name] = raw
        before[str(path)] = pin(raw)
    prerequisites['TRANSPORT_SOURCE_FREEZE_V1.json'] = freeze_raw
    prerequisite_admission = validate_prerequisite_names(
        transport['transport_binding.py'], prerequisites)
    prerequisite_admission['historical_non_json_prerequisite_rejected'] = True
    env = json.loads(prerequisites['TRAINABLE42_ENVIRONMENT.json'])
    expected_python = {'path': '/usr/bin/python3.12', 'bytes': 8014048,
                       'sha256': '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'}
    if env['python312_candidates'] != [expected_python] or env['candidate_calls'] != 0:
        raise ValueError('OBSERVED_PYTHON_3_12_BINDING')
    run = {'schema': 'hepta.dyadic32.portable-run.v1', 'request_id': 'ndu-dyadic32-ca8ebade3ce1-v1',
           'execution_route': 'hepta_colab_public', 'python_binary': expected_python,
           'selected_cpu': 0, 'caps': caps, 'maximum_scientific_executions': 1,
           'automatic_retries': 0, 'external_data_inputs': [],
           'science_freeze': pin(originals['SOURCE_FREEZE_V2.json']),
           'source_originals': {name: pin(raw) for name, raw in originals.items()},
           'transport_files': {name: pin(transport[name]) for name in ACTIVE},
           'transport_support_files': {name: pin(raw) for name, raw in transport.items() if name not in ACTIVE},
           'prerequisites': {name: pin(raw) for name, raw in prerequisites.items()},
           'static_extra_reserves': {'packet_bytes': 1048576, 'public_source_bytes': 262144},
           'normal_science_paths': sorted(normal), 'failure_science_paths': sorted(set(file_caps) - normal),
           'science_file_caps': file_caps,
           'positive_ids': positive, 'negative_specs': negative,
           'candidate_calls': 24, 'backend_validate_calls': 8, 'work_finish_calls': 8,
           'directional_moments_calls': 0,
           'science_argv_template': ['{PYTHON}', '-B', '-I', '{SOURCE}/qualify_dyadic.py',
                '--source-root', '{SOURCE}', '--source-freeze', '{SOURCE}/SOURCE_FREEZE_V2.json',
                '--source-freeze-sha256', EXPECTED_FREEZE, '--output', '{OUTPUT}'],
           'artifact_names': ['DYADIC32_EVIDENCE_00.zip', 'DYADIC32_EVIDENCE_01.zip',
                              'DYADIC32_DELIVERY.json'],
           'formal_provider_profile': 'public-ml-600s-work1g-art32m-v1',
           'source_gate': 'DYADIC_SOURCE_ACCEPTED_TRANSPORT_PENDING_FINAL_RUN_GATE',
           'execution_authorization': 'SOURCE_ONLY concrete Dyadic transport. No candidate or backend has executed; final ROOT RUN authorization and normal current provider admission are required.',
           'aggregate_cgroup_memory_claim': None}
    if {part for part in run['science_argv_template'] if part.startswith('--')} != flags:
        raise ValueError('RUN_FLAGS_EXACT_ENTRY_CLI')
    if len(set(payload_name for payload_name in run['source_originals'])) != 67:
        raise ValueError('RUN_SOURCE_COUNT')
    run_raw = dump(run)
    payloads = {'science_source/' + name: raw for name, raw in originals.items()}
    payloads.update({'transport/' + name: raw for name, raw in transport.items()})
    payloads.update({'prerequisites/' + name: raw for name, raw in prerequisites.items()})
    payloads['RUN_FREEZE_V1.json'] = run_raw
    packet = {'schema': 'hepta.dyadic32.public-source-packet.v2', 'files': [
        {'path': name, **pin(raw), 'text': raw.decode('utf-8')}
        for name, raw in sorted(payloads.items())]}
    packet_raw = dump(packet)
    public = transport['PUBLIC_ENTRY.py.in'].decode('utf-8')
    for key, value in {'__PACKET_SHA256__': pin(packet_raw)['sha256'],
                       '__RUN_SHA256__': pin(run_raw)['sha256'],
                       '__PACKET_BASE64_ZLIB__': base64.b64encode(zlib.compress(packet_raw, 9)).decode('ascii')}.items():
        if public.count(key) != 1:
            raise ValueError('ONE_TEMPLATE_MARKER')
        public = public.replace(key, value)
    public_raw = public.encode('utf-8')
    ast.parse(public_raw, filename='source.py')
    static_bytes = sum(len(raw) for raw in payloads.values())
    if (len(public_raw) > 262144 or len(packet_raw) > 1048576 or static_bytes > 786432
            or static_bytes + 1048576 + 262144 > caps['static_bytes']):
        raise ValueError('EXACT_SOURCE_PACKET_STATIC_CAPACITY')
    out = Path(cfg['bundle_root'])
    out.mkdir(mode=0o700, exist_ok=False)
    outputs = {'source.py': public_raw, 'PACKET.json': packet_raw, 'RUN_FREEZE_V1.json': run_raw}
    outputs['PREREQUISITE_ACCEPTANCE_V1.json'] = dump(prerequisite_admission)
    base_args = {'host': 'rog', 'executable': '/home/qian-qi/.local/bin/hepta-compute',
                 'cwd': '/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229',
                 'cpu_quota_percent': 100, 'memory_max_bytes': 536870912, 'nice': 10}
    plan = {**base_args, 'args': ['plan', '--provider', 'colab', '--account', cfg['account'],
             '--accelerator', 'cpu', '--timeout', '300', '--request-id', run['request_id'],
             '--source', cfg['remote_public_source'], '--colab-resource-profile', run['formal_provider_profile'],
             '--artifact', run['artifact_names'][0], '--artifact', run['artifact_names'][1],
             '--artifact', run['artifact_names'][2], '--json'],
            'idempotency_key': 'ndu-dyadic32-plan-ca8ebade3ce1-v1', 'timeout_seconds': 180}
    execute = {**base_args, 'args': ['execute', '--request-id', run['request_id']],
               'idempotency_key': 'ndu-dyadic32-execute-ca8ebade3ce1-v1', 'timeout_seconds': 600}
    collect = {**base_args, 'args': ['collect', '--request-id', run['request_id'], '--max-bytes',
                                   str(caps['collect_with_platform_logs_bytes'])],
               'idempotency_key': 'ndu-dyadic32-collect-ca8ebade3ce1-v1', 'timeout_seconds': 300}
    outputs.update({'PLAN_INVOCATION_V1.json': dump(plan), 'EXECUTE_INVOCATION_V1.json': dump(execute),
                    'COLLECT_INVOCATION_V1.json': dump(collect)})
    for name, raw in outputs.items():
        with (out / name).open('xb') as stream:
            stream.write(raw)
        if (out / name).read_bytes() != raw:
            raise ValueError('BUILD_OUTPUT_READBACK')
    after = {name: pin(body(Path(name))) for name in before}
    if before != after:
        raise ValueError('BUILD_ORIGINAL_INPUT_CHANGED')
    receipt = {'schema': 'hepta.dyadic32.source-only-build.v1', 'passed': True,
               'inputs_before': before, 'inputs_after': after, 'all_originals_unchanged': True,
               'source_payloads': 63, 'source_originals': 67, 'packet_members': len(payloads),
               'source_python': pin(public_raw), 'packet': pin(packet_raw), 'run': pin(run_raw),
               'static_payload_bytes': static_bytes, 'static_bound_with_reserves': static_bytes + 1310720,
               'outputs': {name: pin(raw) for name, raw in outputs.items()},
               'metadata_ast_only': True, 'candidate_calls': 0, 'backend_validate_calls': 0,
               'provider_calls': 0, 'prerequisite_admission': prerequisite_admission,
               'elapsed_seconds': time.monotonic() - started}
    (out / 'BUILD_RECEIPT_V1.json').write_bytes(dump(receipt))
    print(json.dumps({k: receipt[k] for k in ('passed', 'source_python', 'packet', 'run',
                                           'packet_members', 'static_bound_with_reserves', 'candidate_calls')}, sort_keys=True))


if __name__ == '__main__':
    main()
