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
EXPECTED_FREEZE = '23e83461c2407b96d4dff2776bf039ba1a5c6b2b0fd77fcc6094ca1335277265'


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


def validate_patch_envelope(prerequisites):
    raw = prerequisites['Q_ENTRY_REVISION_V2_PATCH_ENVELOPE.json']
    value = json.loads(raw)
    expected = {'bytes': 1910,
                'sha256': 'db985253b30e46402e9d6f554d8dd588b4efb37bd06c9dfe658e265a337373c3'}
    if (set(value) != {'schema', 'original_name', 'encoding', 'original', 'text'}
            or value['schema'] != 'hepta.uniformization41.patch-envelope.v1'
            or value['original_name'] != 'Q_ENTRY_REVISION_V2.patch'
            or value['encoding'] != 'utf-8' or value['original'] != expected
            or type(value['text']) is not str
            or pin(value['text'].encode('utf-8')) != expected):
        raise ValueError('PATCH_ENVELOPE_ORIGINAL_BYTES')
    return {'envelope': pin(raw), 'decoded_original': expected, 'decoded_equal_original': True}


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
    if cfg['schema'] != 'hepta.uniformization41.metadata-build-config.v1':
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
    source = here / 'source_originals'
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
    if len(originals) != 50 or pin(originals['SOURCE_FREEZE_V1.json'])['sha256'] != EXPECTED_FREEZE:
        raise ValueError('EXACT_50_ORIGINALS')
    science = json.loads(originals['SOURCE_FREEZE_V1.json'])
    if len(science['payload']) != 46:
        raise ValueError('FORTY_SIX_SCIENCE_PAYLOADS')
    for row in science['payload']:
        raw = originals[row['relative_path']]
        actual = {**pin(raw), 'lines': len(raw.splitlines()), 'git_blob_sha1': hashlib.sha1(
            b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}
        if any(actual[k] != row[k] for k in actual):
            raise ValueError('ORIGINAL_SCIENCE_IDENTITY')
    contract = originals['science_repo/uniformization_qualification_v1/q_contract.py']
    values = literals(contract, {'POSITIVE_IDS', 'REJECTION_CODES', 'CONTROL_NAMES'})
    positive = list(values['POSITIVE_IDS'])
    negative = [list(row) for row in values['REJECTION_CODES']]
    cases = positive + [row[0] for row in negative]
    normal = set(values['CONTROL_NAMES'])
    normal |= {'candidate/' + case + '.json' for case in cases}
    normal |= {'reference/' + case + '.json' for case in positive}
    normal |= {'comparison/' + case + '.json' for case in positive}
    if len(normal) != 66 or len(positive) != 9 or len(negative) != 23:
        raise ValueError('EXACT_LITERAL_ARTIFACT_AND_CASE_COUNTS')
    budget = json.loads(originals['CALL_AND_ARTIFACT_BUDGET_V1.json'])
    if (budget['positive_ids'] != positive
            or [[r['case_id'], r['expected_code']] for r in budget['rejections']] != negative
            or budget['normal_names'] != sorted(normal)):
        raise ValueError('INDEPENDENT_BUDGET_LITERAL_CROSSCHECK')
    entry_tree = ast.parse(originals['science_repo/uniformization_qualification_v1/q_entry.py'])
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
        raise ValueError('V2_REAL_FAILURE_REGRESSION_NOT_REJECTED')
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
    prerequisite_admission['old_v2_patch_name_rejected'] = True
    prerequisite_admission['patch_envelope'] = validate_patch_envelope(prerequisites)
    env = json.loads(prerequisites['TRAINABLE42_ENVIRONMENT.json'])
    expected_python = {'path': '/usr/bin/python3.12', 'bytes': 8014048,
                       'sha256': '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'}
    if env['python312_candidates'] != [expected_python] or env['candidate_calls'] != 0:
        raise ValueError('OBSERVED_PYTHON_3_12_BINDING')
    run = {'schema': 'hepta.uniformization41.portable-run.v1', 'request_id': 'ndu-uniformization41-ca8ebade3ce1-v3',
           'execution_route': 'hepta_colab_public', 'python_binary': expected_python,
           'selected_cpu': 0, 'caps': caps, 'maximum_scientific_executions': 1,
           'automatic_retries': 0, 'external_data_inputs': [],
           'science_freeze': pin(originals['SOURCE_FREEZE_V1.json']),
           'source_originals': {name: pin(raw) for name, raw in originals.items()},
           'transport_files': {name: pin(transport[name]) for name in ACTIVE},
           'transport_support_files': {name: pin(raw) for name, raw in transport.items() if name not in ACTIVE},
           'prerequisites': {name: pin(raw) for name, raw in prerequisites.items()},
           'static_extra_reserves': {'packet_bytes': 1048576, 'public_source_bytes': 262144},
           'normal_science_paths': sorted(normal), 'failure_science_paths': ['FAILURE.json'],
           'positive_ids': positive, 'negative_specs': negative,
           'reference_operations_per_positive': budget['reference_operations_per_positive'],
           'candidate_calls': 32, 'reference_calls': 9,
           'science_argv_template': ['{PYTHON}', '-B', '-I', '{SOURCE}/RUN_QUALIFICATION.py',
                '--source-root', '{SOURCE}', '--source-freeze', '{SOURCE}/SOURCE_FREEZE_V1.json',
                '--source-freeze-sha256', EXPECTED_FREEZE, '--output', '{OUTPUT}'],
           'artifact_names': ['UNIFORMIZATION41_EVIDENCE_00.zip', 'UNIFORMIZATION41_EVIDENCE_01.zip',
                              'UNIFORMIZATION41_DELIVERY.json'],
           'formal_provider_profile': 'public-ml-600s-work1g-art32m-v1',
           'source_gate': 'V3_PREREQUISITE_REPAIR_SOURCE_ONLY_PENDING_FINAL_RUN_GATE',
           'execution_authorization': 'V3 transport-only JSON envelope repair; original V2 failed before scientific launch. Cross-version science cap remains one; a separate ROOT final RUN gate is required.',
           'aggregate_cgroup_memory_claim': None}
    run_raw = dump(run)
    payloads = {'science_source/' + name: raw for name, raw in originals.items()}
    payloads.update({'transport/' + name: raw for name, raw in transport.items()})
    payloads.update({'prerequisites/' + name: raw for name, raw in prerequisites.items()})
    payloads['RUN_FREEZE_V1.json'] = run_raw
    packet = {'schema': 'hepta.uniformization41.public-source-packet.v2', 'files': [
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
    outputs['PREREQUISITE_ACCEPTANCE_V3.json'] = dump(prerequisite_admission)
    base_args = {'host': 'rog', 'executable': '/home/qian-qi/.local/bin/hepta-compute',
                 'cwd': '/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229',
                 'cpu_quota_percent': 100, 'memory_max_bytes': 536870912, 'nice': 10}
    plan = {**base_args, 'args': ['plan', '--provider', 'colab', '--account', cfg['account'],
             '--accelerator', 'cpu', '--timeout', '300', '--request-id', run['request_id'],
             '--source', cfg['remote_public_source'], '--colab-resource-profile', run['formal_provider_profile'],
             '--artifact', run['artifact_names'][0], '--artifact', run['artifact_names'][1],
             '--artifact', run['artifact_names'][2], '--json'],
            'idempotency_key': 'ndu-uniformization41-plan-ca8ebade3ce1-v3', 'timeout_seconds': 180}
    execute = {**base_args, 'args': ['execute', '--request-id', run['request_id']],
               'idempotency_key': 'ndu-uniformization41-execute-ca8ebade3ce1-v3', 'timeout_seconds': 600}
    collect = {**base_args, 'args': ['collect', '--request-id', run['request_id'], '--max-bytes',
                                   str(caps['collect_with_platform_logs_bytes'])],
               'idempotency_key': 'ndu-uniformization41-collect-ca8ebade3ce1-v3', 'timeout_seconds': 300}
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
    receipt = {'schema': 'hepta.uniformization41.source-only-build.v1', 'passed': True,
               'inputs_before': before, 'inputs_after': after, 'all_originals_unchanged': True,
               'source_payloads': 46, 'source_originals': 50, 'packet_members': len(payloads),
               'source_python': pin(public_raw), 'packet': pin(packet_raw), 'run': pin(run_raw),
               'static_payload_bytes': static_bytes, 'static_bound_with_reserves': static_bytes + 1310720,
               'outputs': {name: pin(raw) for name, raw in outputs.items()},
               'metadata_ast_only': True, 'candidate_calls': 0, 'reference_calls': 0,
               'provider_calls': 0, 'prerequisite_admission': prerequisite_admission,
               'elapsed_seconds': time.monotonic() - started}
    (out / 'BUILD_RECEIPT_V1.json').write_bytes(dump(receipt))
    print(json.dumps({k: receipt[k] for k in ('passed', 'source_python', 'packet', 'run',
                                           'packet_members', 'static_bound_with_reserves', 'candidate_calls')}, sort_keys=True))


if __name__ == '__main__':
    main()
