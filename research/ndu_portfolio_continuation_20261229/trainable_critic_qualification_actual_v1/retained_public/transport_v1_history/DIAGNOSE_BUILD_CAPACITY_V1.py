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
EXPECTED_FREEZE = 'e223c2aafdb38e30a75eff0ba113ad7402476c697ce8f1feff2d0a5de3d600ee'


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
    if cfg['schema'] != 'hepta.trainable42.metadata-build-config.v1':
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
    if len(originals) != 49 or pin(originals['SOURCE_FREEZE_V1.json'])['sha256'] != EXPECTED_FREEZE:
        raise ValueError('EXACT_49_ORIGINALS')
    science = json.loads(originals['SOURCE_FREEZE_V1.json'])
    if len(science['files']) != 45:
        raise ValueError('FORTY_FIVE_SCIENCE_PAYLOADS')
    for row in science['files']:
        raw = originals[row['path']]
        actual = {**pin(raw), 'lines': len(raw.splitlines()), 'git_blob_sha1': hashlib.sha1(
            b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}
        if any(actual[k] != row[k] for k in actual):
            raise ValueError('ORIGINAL_SCIENCE_IDENTITY')
    contract = originals['science_repo/trainable_critic_qualification_v1/q_contract.py']
    values = literals(contract, {'POSITIVE_IDS', 'NEGATIVE_SPECS', 'TOP_FILES'})
    positive = list(values['POSITIVE_IDS'])
    negative = [list(row) for row in values['NEGATIVE_SPECS']]
    cases = positive + [row[0] for row in negative]
    normal = set(values['TOP_FILES'])
    normal |= {'cases/' + case + '/' + part + '.json' for case in cases for part in ('ENTERED', 'OBSERVED')}
    normal |= {'partial/candidate_' + format(i, '02d') + '.json' for i in range(1, 33)}
    normal |= {'reference/' + case + '/' + part + '.json' for case in positive for part in ('ENTERED', 'OBSERVED')}
    normal |= {'partial/reference_' + format(i, '02d') + '.json' for i in range(1, 11)}
    if len(normal) != 134 or len(positive) != 10 or len(negative) != 22:
        raise ValueError('EXACT_LITERAL_ARTIFACT_AND_CASE_COUNTS')
    budget = json.loads(originals['CALL_AND_ARTIFACT_BUDGET_V1.json'])
    if ([r['id'] for r in budget['fixed_positive_calls']] != positive
            or [[r['id'], r['expected_code']] for r in budget['fixed_rejections']] != negative):
        raise ValueError('INDEPENDENT_BUDGET_LITERAL_CROSSCHECK')
    entry_tree = ast.parse(originals['science_repo/trainable_critic_qualification_v1/qualify.py'])
    flags = {node.args[0].value for node in ast.walk(entry_tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == 'add_argument' and node.args
             and isinstance(node.args[0], ast.Constant)}
    if flags != {'--source-root', '--source-freeze', '--source-freeze-sha256', '--output'}:
        raise ValueError('EXACT_SCIENCE_CLI_ARGUMENTS')
    prerequisites = {}
    for name, row in cfg['prerequisites'].items():
        path = Path(row['path']).resolve(strict=True)
        raw = body(path, row)
        prerequisites[name] = raw
        before[str(path)] = pin(raw)
    prerequisites['TRANSPORT_SOURCE_FREEZE_V1.json'] = freeze_raw
    env = json.loads(prerequisites['TRAINABLE42_ENVIRONMENT.json'])
    expected_python = {'path': '/usr/bin/python3.12', 'bytes': 8014048,
                       'sha256': '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'}
    if env['python312_candidates'] != [expected_python] or env['candidate_calls'] != 0:
        raise ValueError('OBSERVED_PYTHON_3_12_BINDING')
    run = {'schema': 'hepta.trainable42.portable-run.v1', 'request_id': 'ndu-trainable42-ca8ebade3ce1-v1',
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
           'science_argv_template': ['{PYTHON}', '-B', '-I', '{SOURCE}/RUN_QUALIFICATION.py',
                '--source-root', '{SOURCE}', '--source-freeze', '{SOURCE}/SOURCE_FREEZE_V1.json',
                '--source-freeze-sha256', EXPECTED_FREEZE, '--output', '{OUTPUT}'],
           'artifact_names': ['TRAINABLE42_EVIDENCE_00.zip', 'TRAINABLE42_EVIDENCE_01.zip',
                              'TRAINABLE42_DELIVERY.json'],
           'formal_provider_profile': 'public-ml-600s-work1g-art32m-v1',
           'source_gate': 'ROOT_ACCEPTED_SOURCE_ONLY_BEFORE_THIS_RUN',
           'execution_authorization': 'Explicit ROOT authorization: exact preflight then this new fixed42-call task once.',
           'aggregate_cgroup_memory_claim': None}
    run_raw = dump(run)
    payloads = {'science_source/' + name: raw for name, raw in originals.items()}
    payloads.update({'transport/' + name: raw for name, raw in transport.items()})
    payloads.update({'prerequisites/' + name: raw for name, raw in prerequisites.items()})
    payloads['RUN_FREEZE_V1.json'] = run_raw
    packet = {'schema': 'hepta.trainable42.public-source-packet.v1', 'files': [
        {'path': name, **pin(raw), 'base64': base64.b64encode(raw).decode('ascii')}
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
        raise ValueError(json.dumps({'code':'EXACT_SOURCE_PACKET_STATIC_CAPACITY','public_source_bytes':len(public_raw),'packet_bytes':len(packet_raw),'payload_bytes':static_bytes,'static_with_reserves':static_bytes+1310720,'packet_members':len(payloads)},sort_keys=True))
    out = Path(cfg['bundle_root'])
    out.mkdir(mode=0o700, exist_ok=False)
    outputs = {'source.py': public_raw, 'PACKET.json': packet_raw, 'RUN_FREEZE_V1.json': run_raw}
    base_args = {'host': 'rog', 'executable': '/home/qian-qi/.local/bin/hepta-compute',
                 'cwd': '/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229',
                 'cpu_quota_percent': 100, 'memory_max_bytes': 536870912, 'nice': 10}
    plan = {**base_args, 'args': ['plan', '--provider', 'colab', '--account', 'qiqian',
             '--accelerator', 'cpu', '--timeout', '300', '--request-id', run['request_id'],
             '--source', cfg['remote_public_source'], '--colab-resource-profile', run['formal_provider_profile'],
             '--artifact', run['artifact_names'][0], '--artifact', run['artifact_names'][1],
             '--artifact', run['artifact_names'][2], '--json'],
            'idempotency_key': 'ndu-trainable42-plan-ca8ebade3ce1-v1', 'timeout_seconds': 180}
    execute = {**base_args, 'args': ['execute', '--request-id', run['request_id']],
               'idempotency_key': 'ndu-trainable42-execute-ca8ebade3ce1-v1', 'timeout_seconds': 600}
    collect = {**base_args, 'args': ['collect', '--request-id', run['request_id'], '--max-bytes',
                                   str(caps['collect_with_platform_logs_bytes'])],
               'idempotency_key': 'ndu-trainable42-collect-ca8ebade3ce1-v1', 'timeout_seconds': 300}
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
    receipt = {'schema': 'hepta.trainable42.source-only-build.v1', 'passed': True,
               'inputs_before': before, 'inputs_after': after, 'all_originals_unchanged': True,
               'source_payloads': 45, 'source_originals': 49, 'packet_members': len(payloads),
               'source_python': pin(public_raw), 'packet': pin(packet_raw), 'run': pin(run_raw),
               'static_payload_bytes': static_bytes, 'static_bound_with_reserves': static_bytes + 1310720,
               'outputs': {name: pin(raw) for name, raw in outputs.items()},
               'metadata_ast_only': True, 'candidate_calls': 0, 'reference_calls': 0,
               'provider_calls': 0, 'elapsed_seconds': time.monotonic() - started}
    (out / 'BUILD_RECEIPT_V1.json').write_bytes(dump(receipt))
    print(json.dumps({k: receipt[k] for k in ('passed', 'source_python', 'packet', 'run',
                                           'packet_members', 'static_bound_with_reserves', 'candidate_calls')}, sort_keys=True))


if __name__ == '__main__':
    main()
