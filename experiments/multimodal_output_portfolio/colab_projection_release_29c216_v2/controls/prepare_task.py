"""Prepare one exact account-scoped request, without provider/ledger calls.

Inputs are real observed payload pins, or a real forward archive and real NDU
cotangent. This does not invent those inputs or authorize a scientific launch.
The returned argv use only the actual account launcher's supported flags.
"""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys

from propose_release_map import canonical, identity, need, parse, whole, write

ROOT = Path(__file__).resolve().parents[1]
PROFILE = 'private-owned-projection-cpu2340-as16g-art128m-v1'
DISPATCHER = '/home/qian-qi/.hepta-colab-releases/artifact-observation-dispatch-v336r1/release_dispatcher.py'


def load_protocol():
    manifest = parse(whole(ROOT / 'metadata/RELEASE_MANIFEST.json', 1 << 20))
    path = ROOT / 'release/colab_private_owned_projection.py'
    whole(path, 2 << 20, manifest['files'][path.name])
    spec = importlib.util.spec_from_file_location('reviewed_projection_input_protocol', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(binding, output):
    need(type(binding) is dict and set(binding) == {'schema', 'task_id', 'stage',
         'account', 'account_identity_sha256', 'license_name', 'execution_authorized',
         'reviewed_release_map', 'inputs'}
         and binding['schema'] == 'ndu.projection-task-data.v1'
         and binding['account'] == 'qiqian'
         and type(binding['execution_authorized']) is bool,
         'Complete independent root task/data declaration')
    task = binding['task_id']
    need(type(task) is str and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', task)
         and type(binding['account_identity_sha256']) is str
         and re.fullmatch('[0-9a-f]{64}', binding['account_identity_sha256'])
         and type(binding['license_name']) is str
         and re.fullmatch('[A-Za-z0-9_.-]{1,80}', binding['license_name']),
         'Fixed task identity and actual account commitment, no credential content')
    map_pin = binding['reviewed_release_map']
    need(set(map_pin) == {'path', 'bytes', 'sha256'}, 'Exact root-reviewed map proposal or installed original')
    map_raw = whole(Path(map_pin['path']), 2 << 20, {k: map_pin[k] for k in ('bytes', 'sha256')})
    route = parse(map_raw)['original_routing']
    need(route['job_registry']['current'] == 'owned-projection-29c21622-v2',
         'The explicit new release is selected by the reviewed map')
    release = route['job_registry']['releases'][route['job_registry']['current']]
    manifest = parse(whole(ROOT / 'metadata/RELEASE_MANIFEST.json', 1 << 20))
    need(release['files'] == {k: v['sha256'] for k, v in manifest['files'].items()},
         'Reviewed map source closure must be the exact new release')
    need(route['control']['base_job_release'] == route['job_registry']['current'],
         'Matching new formal manage closure')
    science = whole(ROOT / 'SCIENCE_ENTRY.py', 262144)
    source_pin = identity(whole(ROOT / 'science/SOURCE_MANIFEST.json', 1 << 20))
    protocol = load_protocol()
    need(sha256(science).hexdigest() == protocol.SCIENCE_SOURCE_SHA256, 'Fixed scientific code hash')
    stage = binding['stage']
    need(stage in ('forward', 'replay'), 'Only two separately counted actual stages')
    env = '/content/hepta_owned_projection_v1/' + sha256(task.encode()).hexdigest()
    request = {'schema': 'ndu.encoder-projection-owned-request.v1', 'task_id': task,
        'asset_root': env + '/model', 'expected_python_executable': env + '/venv/bin/python',
        'stage': stage, 'execution_authorized': binding['execution_authorized'],
        'profile': PROFILE, 'source_manifest_sha256': source_pin['sha256']}
    inputs = binding['inputs']
    staged = []
    if stage == 'forward':
        need(set(inputs) == {'packet_identity', 'observed'} and len(inputs['observed']) == 4,
             'One original packet and four actual observed payloads')
        request.update(packet_identity=inputs['packet_identity'], observed=[])
        for mode, row in enumerate(inputs['observed']):
            need(set(row) == {'mode', 'file'} and type(row['mode']) is int and row['mode'] == mode,
                 'Frozen four-mode order')
            item = row['file']
            need(set(item) == {'path', 'bytes', 'sha256'}, 'Actual observed source pin')
            raw = whole(Path(item['path']), 32768, {k: item[k] for k in ('bytes', 'sha256')})
            name = 'OBSERVED_%d.bin' % mode
            staged.append((name, raw))
            request['observed'].append({'mode': mode, **identity(raw)})
    else:
        need(set(inputs) == {'forward_archive', 'forward_report', 'forward_journal', 'cotangent'},
             'Full prior stage archive/report/journal and actual new NDU seed')
        for field, name, cap in (('forward_archive', 'FORWARD_ARCHIVE.zip', 96 << 20),
                                 ('cotangent', 'COTANGENT_TICKET.json', 1 << 20)):
            item = inputs[field]
            need(set(item) == {'path', 'bytes', 'sha256'}, 'Actual complete prior/seed pin')
            raw = whole(Path(item['path']), cap, {k: item[k] for k in ('bytes', 'sha256')})
            staged.append((name, raw)); request[field] = identity(raw)
        request.update(forward_report=inputs['forward_report'], forward_journal=inputs['forward_journal'])
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'ROOT_TASK_DATA.original.json', canonical(binding))
    staged.insert(0, ('PROJECTION_REQUEST.json', canonical(request)))
    files = []
    for name, raw in staged:
        path = output / name
        write(path, raw)
        files.append({'name': name, 'path': str(path), **identity(raw)})
    private_manifest = {'schema': 'hepta-private-input-manifest-v1', 'owning_task': task,
        'is_private': True, 'license_name': binding['license_name'],
        'total_bytes': sum(x['bytes'] for x in files), 'files': files}
    manifest_raw = canonical(private_manifest)
    manifest_path = output / 'PRIVATE_INPUT_MANIFEST.json'
    write(manifest_path, manifest_raw)
    # This explicit intent is new task metadata, not a fabricated old router job.
    intent = {'schema': 'ndu.projection-direct-account-intent.v1', 'task_id': task,
        'account': 'qiqian', 'account_identity_sha256': binding['account_identity_sha256'],
        'stage': stage, 'profile': PROFILE, 'reviewed_release_map': identity(map_raw),
        'source_manifest': source_pin, 'science': identity(science),
        'private_input_manifest': identity(manifest_raw), 'no_automatic_retry': True}
    task_binding = {'task_id': task, 'intent_sha256': sha256(canonical(intent)).hexdigest(),
                    'account_identity_sha256': binding['account_identity_sha256']}
    declaration, bundle = protocol.snapshot(manifest_path, sha256(manifest_raw).hexdigest(), task_binding)
    write(output / 'INTENT.json', canonical(intent))
    write(output / 'PRIVATE_INPUT_CONTEXT.json', canonical(declaration))
    write(output / 'SCIENCE_ENTRY.py', science)
    key = 'hc-' + sha256(task.encode()).hexdigest()[:40]
    # Formal CLI executes in a fresh process; it verifies the registered map,
    # immutable profile and original account ledger itself on every command.
    prefix = [release['python'], DISPATCHER, 'qiqian']
    artifacts = [protocol.ATTESTATION, protocol.RESOURCE_ATTESTATION,
                 *protocol.PREPARATION_ARTIFACTS,
                 stage + '_once_v1.original.zip', stage + '_once_v1.RECEIPT.json']
    submit = prefix + ['--provision-key', key, 'run', 'submit', '--key', task + '-science',
        '--code-file', str(output / 'SCIENCE_ENTRY.py'), '--wall-seconds', '2340',
        '--private-input-manifest', str(manifest_path),
        '--private-input-context', str(output / 'PRIVATE_INPUT_CONTEXT.json')]
    for name in artifacts:
        submit += ['--artifact', name]
    plan = {'schema': 'ndu.projection-formal-account-plan.v1', 'task_id': task,
        'provision_key': key, 'profile': PROFILE, 'science_authorized': binding['execution_authorized'],
        'create': prefix + ['manage', 'create', '--key', key, '--resource-profile', PROFILE,
                           '--kind', 'cpu', '--accelerator', 'NONE', '--shape', 'standard'],
        'bind': prefix + ['--provision-key', key, 'manage', 'bind', '--key', key],
        'submit': submit,
        'later_run_prefix': prefix + ['--provision-key', key, 'run', 'run', '--job-id'],
        'later_status_prefix': prefix + ['--provision-key', key, 'run', 'status', '--job-id'],
        'later_read_prefix': prefix + ['--provision-key', key, 'run', 'read', '--job-id'],
        'later_fetch_prefix': prefix + ['--provision-key', key, 'run', 'fetch', '--job-id'],
        'required_artifacts': artifacts, 'input_bundle': identity(bundle),
        'per_run_observation_seconds': 2760, 'normal_outer_seconds': 2880,
        'provider_calls_performed_by_planner': 0, 'scientific_code_executed_by_planner': False,
        'new_protocol_imports_for_pure_snapshot': 1,
        'actual_job_id': None, 'actual_profile': None, 'actual_normal': None,
        'actual_map_registration_verified_here': False,
        'complete_actual_admission': False,
        'unknown_start_rule': 'Reconcile the same formal key/job; never assume no execution or retry automatically.'}
    write(output / 'PLAN.json', canonical(plan))
    return {'plan': identity(canonical(plan)), 'task_id': task, 'provision_key': key,
            'provider_calls': 0, 'science_started': False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--binding', required=True); p.add_argument('--binding-sha256', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args(); os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_FSIZE, (100 << 20, 100 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, 180)
    raw = whole(Path(args.binding), 1 << 20)
    need(sha256(raw).hexdigest() == args.binding_sha256, 'Complete actual root task declaration')
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve() == output.parent, 'New owned task directory')
    print(canonical(prepare(parse(raw), output)).decode(), flush=True)
    os._exit(0)


if __name__ == '__main__':
    main()
