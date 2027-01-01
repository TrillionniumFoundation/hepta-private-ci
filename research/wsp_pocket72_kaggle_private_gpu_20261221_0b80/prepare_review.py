"""Local byte packaging only: never imports target modules or calls a provider."""
import argparse
import ast
import base64
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
OLD = WORKSPACE / 'pocket72_cloud_science_preparation_v1/frozen_science_v1'
OLD_PROTOCOL = '642b603a36cf39aa1f46819dff4264a328d8799c4c3cc5a15af613bd21558ecf'
EVENT = 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'
STAGE = Path('/home/qian-qi') / EVENT
REMOTE_RELEASE = Path('/home/qian-qi/.hepta-kaggle-adoption-releases/pocket72-kaggle-private-gpu-v1')
OLD_MAP = WORKSPACE / 'pocket72_private_gpu_contract_v1/install_bundle/objects/73ca5ecb3f5b640e0cc29762f4bfb901a3c0dd514e8c3be138f4550c670fd558'
FRAMEWORK = ('kaggle_resources', 'kaggle_contract', 'kaggle_io', 'kaggle_controller',
             'kaggle_result', 'kaggle_child', 'kaggle_science_entry')
HOST = ('host_entry', 'kaggle_collection', 'kaggle_contract', 'kaggle_io', 'kaggle_result', 'kaggle_resources')


def need(ok, code):
    if not ok: raise ValueError(code)


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def jb(value): return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    need(path.read_bytes() == raw, 'PACKAGING_READBACK')


def expression(node):
    # GPU_PROFILE contains only literal collections and nonnegative bit shifts.
    if isinstance(node, ast.Constant): return node.value
    if isinstance(node, ast.Dict): return {expression(k): expression(v) for k, v in zip(node.keys, node.values)}
    if isinstance(node, (ast.List, ast.Tuple)): return [expression(v) for v in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.LShift):
        left, right = expression(node.left), expression(node.right)
        need(type(left) is int and type(right) is int and 0 <= left <= 1 << 20 and 0 <= right <= 40, 'LITERAL_SHIFT')
        return left << right
    raise ValueError('NONLITERAL_PROFILE')


def source(name):
    raw = (HERE / (name + '.DRAFT.py')).read_bytes()
    need(0 < len(raw) <= 65536, 'DRAFT_SOURCE_CAP'); ast.parse(raw)
    return raw


def stored_zip(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, raw in sorted(files.items()):
            item = zipfile.ZipInfo(name, date_time=(2026, 12, 22, 0, 0, 0))
            item.create_system = 3; item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, raw)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--status', choices=('DRAFT_NOT_AUTHORIZED', 'FROZEN_APPROVED_ONCE'), required=True)
    parser.add_argument('--output-name', required=True)
    args = parser.parse_args(); os.umask(0o077)
    need(Path(args.output_name).name == args.output_name and args.output_name not in ('', '.', '..'), 'OUTPUT_NAME')
    out = HERE / args.output_name; out.mkdir(mode=0o700, exist_ok=False)
    old_raw = (OLD / 'SCIENCE_PROTOCOL.json').read_bytes()
    need(pin(old_raw)['sha256'] == OLD_PROTOCOL, 'OLD_SCIENCE_PROTOCOL_PIN')
    protocol = json.loads(old_raw)
    resource_raw = source('kaggle_resources')
    assignment = [n.value for n in ast.parse(resource_raw).body
                  if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'GPU_PROFILE' for t in n.targets)]
    need(len(assignment) == 1, 'UNIQUE_LITERAL_PROFILE'); profile = expression(assignment[0])
    protocol.update(schema='hepta-pocket72-kaggle-private-t4-scientific-protocol-v1', event=EVENT,
                    status=args.status, private_gpu_profile=profile['name'])
    protocol['resources'].update(formal_child_wall_seconds=160, instance_RAM_max_bytes=32 << 30,
        parent_CPU_soft_hard_seconds_after_Popen=[10, 11], parent_AS_bytes_after_Popen=256 << 20,
        provider_timeout_seconds=180, supervisor_attempt_watchdog_seconds=170,
        final_cleanup_publication_watchdog_seconds=180, original_instance_cap_bytes=16 << 30,
        original_Colab_contract_unchanged=True, full_published_artifact_bytes_max=3 << 20)
    del protocol['qualification']['required_formal_resources_and_owned_release']
    protocol['qualification']['required_native_private_binding_resource_and_terminal_batch_collection'] = True
    protocol['platform_scope'] = {'provider': 'kaggle', 'account': 'qiqian', 'source_profile': profile,
        'prior_Colab_keyring_failure_remains': True, 'old_UNKNOWN_or_rejected_event_reused': False,
        'original_scientific_source_pack_unchanged': True, 'native_Kaggle_private_dataset_not_public_profile': True,
        'fresh_plan_required': True, 'current_auth_quota_price_or_lease_observed_in_preparation': False,
        'sampled_group_RSS_not_hard_limit': True, 'provider_possible_second_GPU_not_used_or_assumed_free': True,
        'parent_limits_after_Popen_to_preserve_child_VA_and_CPU': True,
        'Kaggle_has_no_Colab_release_RPC': True, 'automatic_dataset_or_kernel_delete': False}
    protocol_raw = jb(protocol); protocol_pin = pin(protocol_raw)
    write(out / 'inputs/SCIENCE_PROTOCOL.json', protocol_raw)
    files = []
    for name, expected in sorted(protocol['private_files'].items()):
        raw = (OLD / name).read_bytes(); need(pin(raw) == expected, 'UNCHANGED_SIX_PRIVATE_INPUTS')
        write(out / 'inputs' / name, raw); files.append({'name': name, **expected})
    files.append({'name': 'SCIENCE_PROTOCOL.json', **protocol_pin}); files.sort(key=lambda x: x['name'])
    need(len(files) == 7 and sum(x['bytes'] for x in files) <= 1 << 20, 'SEVEN_PRIVATE_FILES_1M')
    framework = {name + '.py': source(name) for name in FRAMEWORK}
    entry = framework['kaggle_science_entry.py'].decode()
    need(entry.count("'DRAFT_NOT_RUNNABLE'") == 1, 'ENTRY_PLACEHOLDER')
    framework['kaggle_science_entry.py'] = entry.replace("'DRAFT_NOT_RUNNABLE'", repr(protocol_pin['sha256'])).encode()
    framework_pins = {name: pin(raw) for name, raw in sorted(framework.items())}
    archive = stored_zip(framework); archive_pin = pin(archive)
    need(len(archive) <= 256 << 10, 'FRAMEWORK_ZIP_CAP')
    cloud_spec = {'event': EVENT, 'profile': profile, 'protocol_pin': protocol_pin, 'framework_files': framework_pins}
    template = (HERE / 'cloud_bootstrap.TEMPLATE.py').read_text()
    task = template.replace('__EMBEDDED_SPEC__', repr(cloud_spec))
    task = task.replace('__EMBEDDED_FRAMEWORK_B64__', repr(base64.b64encode(archive).decode()))
    task = task.replace('__EMBEDDED_FRAMEWORK_PIN__', repr(archive_pin)).encode()
    need(len(task) <= 256 << 10, 'KAGGLE_TASK_256K'); ast.parse(task)
    write(out / 'stage/kaggle_task.py', task); write(out / 'framework.zip', archive)
    for name, raw in framework.items(): write(out / 'framework' / name, raw)
    manifest = {'schema': 'hepta-private-input-manifest-v1', 'is_private': True,
        'license_name': 'LicenseRef-Hepta-private-research', 'owning_task': EVENT,
        'files': [{'path': str(STAGE / 'inputs' / row['name']), **row} for row in files],
        'total_bytes': sum(x['bytes'] for x in files)}
    manifest_raw = jb(manifest); write(out / 'stage/PRIVATE_INPUT_MANIFEST.json', manifest_raw)
    intent = {'source_sha256': pin(task)['sha256'], 'timeout': 180, 'accelerator': 'T4',
        'requested_provider': 'kaggle', 'requested_account': 'qiqian',
        'artifacts': ['KAGGLE_ATTEMPT.json', 'hepta-input-attestation.json'],
        'kaggle_internet': True, 'kaggle_private': True,
        'private_input_manifest_sha256': pin(manifest_raw)['sha256'],
        'private_input_files': files, 'private_input_total_bytes': manifest['total_bytes']}
    canonical = json.dumps(intent, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    audit = json.loads((WORKSPACE / 'pocket72_cloud_science_preparation_v1/kaggle_source_audit_v1/AUDITED_SOURCE_PINS.json').read_bytes())
    backend = [{'path': row['remote_path'], 'bytes': row['bytes'], 'sha256': row['sha256']}
               for row in audit['files'] if 'remote_path' in row]
    need(len(backend) == 8, 'FIXED_EIGHT_BACKEND_SOURCES')
    release_spec = {**cloud_spec, 'science_status': args.status, 'requested_provider': 'kaggle', 'requested_account': 'qiqian',
        'source_pin': pin(task), 'manifest_pin': pin(manifest_raw), 'private_files': files,
        'framework_archive': archive_pin, 'intent': intent, 'intent_sha256': pin(canonical)['sha256'],
        'audited_backend_files': backend}
    host_files = {name + '.py': source(name) for name in HOST}
    host_files['RELEASE_SPEC.json'] = jb(release_spec)
    runtime_map = {'schema': 'hepta-kaggle-adoption-runtime-files-v1',
                   'files': {name: pin(raw)['sha256'] for name, raw in sorted(host_files.items())}}
    map_raw = jb(runtime_map); old_map_raw = OLD_MAP.read_bytes()
    need(pin(old_map_raw)['sha256'] == OLD_MAP.name, 'OLD_MAP_UNCHANGED')
    bootstrap = (HERE / 'host_bootstrap.TEMPLATE.py').read_text()
    bootstrap = bootstrap.replace('__NEW_MAP_SHA__', repr(pin(map_raw)['sha256']))
    bootstrap = bootstrap.replace('__OLD_NAMES__', repr(sorted(json.loads(old_map_raw)['files'])))
    bootstrap = bootstrap.replace('__NEW_NAMES__', repr(sorted(host_files))).encode(); ast.parse(bootstrap)
    host_files.update({'runtime-files.json': map_raw, 'bootstrap_fixed.py': bootstrap})
    for name, raw in host_files.items(): write(out / 'release' / name, raw)
    write(out / 'PROTOCOL_DIFF.txt', ''.join(difflib.unified_diff(old_raw.decode().splitlines(True),
        protocol_raw.decode().splitlines(True), fromfile='previous_Colab_protocol', tofile='new_Kaggle_protocol')).encode())
    write(out / 'SCIENCE_ENTRY_DIFF.txt', ''.join(difflib.unified_diff((OLD / 'cloud_entry.py').read_text().splitlines(True),
        framework['kaggle_science_entry.py'].decode().splitlines(True), fromfile='previous_platform_entry', tofile='new_Kaggle_entry')).encode())
    plan_argv = ['/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python', '-I', '-B',
        str(REMOTE_RELEASE / 'bootstrap_fixed.py'), 'compute', 'plan', '--request-id', EVENT,
        '--source', str(STAGE / 'kaggle_task.py'), '--provider', 'kaggle', '--account', 'qiqian',
        '--accelerator', 'T4', '--timeout', '180', '--artifact', 'KAGGLE_ATTEMPT.json', '--internet',
        '--private-input-manifest', str(STAGE / 'PRIVATE_INPUT_MANIFEST.json')]
    write(out / 'PLAN_REQUEST_DRAFT.json', jb({'source_only_not_dispatched': True, 'argv': plan_argv,
        'expected_intent': intent, 'expected_intent_sha256': release_spec['intent_sha256'],
        'effects_during_plan': 'normal own OAuth refresh may occur; no dataset upload, allocation or kernel submit'}))
    index = {'schema': 'hepta-kaggle-sixff-preparation-v1', 'status': args.status, 'event': EVENT,
        'preparation_only': True, 'target_imports': 0, 'provider_or_auth_calls': 0, 'GPU_or_model_calls': 0,
        'old_protocol_sha256': OLD_PROTOCOL, 'protocol': protocol_pin, 'source': pin(task), 'framework': archive_pin,
        'private_total_bytes': manifest['total_bytes'], 'formal_plan_must_validate_complete_wrapper_2MiB': True,
        'file_pins': {str(p.relative_to(out)): pin(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}}
    write(out / 'PREPARATION_INDEX.json', jb(index))
    for directory in sorted([p for p in out.rglob('*') if p.is_dir()] + [out], reverse=True):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    print(json.dumps({'prepared': str(out), 'protocol': protocol_pin, 'source': pin(task),
                      'target_imports': 0, 'provider_calls': 0}, sort_keys=True))


if __name__ == '__main__': main()
