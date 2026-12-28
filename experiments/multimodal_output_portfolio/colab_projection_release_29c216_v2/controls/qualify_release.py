"""Once bounded synthetic protocol qualification. No SDK/model/network imports.

Fourteen fixed fixture groups. Every group request and full return/exception is
durable before an assertion. This is not a model, data or cloud qualification.
Author permission covers AST/compile only; root decides its one actual launch.
"""
import argparse
import ast
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import zipfile

from propose_release_map import ROOT, canonical, identity, need, parse, whole, write

START = time.monotonic()
WORK, TOTAL = 30, 40
CLOSING = False
DEADLINE = START + WORK
CASES = ('old_profile_contracts', 'new_profile_contract', 'forward_inputs', 'replay_inputs',
         'old_profile_new_private_reject', 'new_profile_old_private_reject', 'bool_bytes_reject',
         'oversize_observed_reject', 'wrong_fixed_code_reject', 'changed_process_limits_reject',
         'missing_artifact_reject', 'extra_input_reject', 'bounded_phase_observation',
         'unchanged_old_protocol_and_runner')


class WorkExpired(BaseException):
    pass


def check():
    if time.monotonic() >= DEADLINE:
        alarm()


def alarm(*_):
    global CLOSING, DEADLINE
    if CLOSING or time.monotonic() >= START + TOTAL:
        os._exit(124)
    CLOSING = True; DEADLINE = min(START + TOTAL, time.monotonic() + 10)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    raise WorkExpired('Fixed pure protocol work deadline')


def module(name, manifest):
    path = ROOT / 'release' / (name + '.py')
    whole(path, 2 << 20, manifest['files'][path.name])
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def public_fixtures(protocol):
    def declaration(stage):
        names = sorted(protocol.OWNED_INPUT_NAMES if stage == 'forward' else protocol.REPLAY_INPUT_NAMES)
        sizes = {name: (96 << 20 if name == 'FORWARD_ARCHIVE.zip' else 1) for name in names}
        return {'schema': 'hepta-private-input-manifest-v1', 'owning_task': 'synthetic-projection',
            'is_private': True, 'license_name': 'synthetic', 'total_bytes': sum(sizes.values()),
            'files': [{'name': name, 'path': '/synthetic/' + name,
                       'bytes': sizes[name], 'sha256': '0' * 64} for name in names]}
    def payload(stage):
        declared, files = protocol.declaration(canonical(declaration(stage)), 'synthetic-projection')
        artifacts = [protocol.ATTESTATION, protocol.RESOURCE_ATTESTATION, *protocol.PREPARATION_ARTIFACTS,
                     stage + '_once_v1.original.zip', stage + '_once_v1.RECEIPT.json']
        return {'job_id': '00000000-0000-4000-8000-000000000000', 'payload_sha256': '0' * 64,
            'endpoint': 'synthetic-endpoint', 'kernel_id': 'synthetic-kernel', 'session_id': 'synthetic-session',
            'remote_dir': '/content/hepta_jobs/synthetic-projection',
            'wall_seconds': protocol.TASK_WALL_SECONDS, 'code_sha256': protocol.SCIENCE_SOURCE_SHA256,
            'artifacts': artifacts, 'private_inputs': {'schema': protocol.SCHEMA,
                'router_binding': {'task_id': 'synthetic-projection', 'intent_sha256': '0' * 64,
                                   'account_identity_sha256': '0' * 64},
                'manifest_sha256': sha256(canonical(declared)).hexdigest(), 'files': files,
                'total_bytes': declared['total_bytes'], 'archive': {'bytes': 1, 'sha256': '0' * 64},
                'process_profile': deepcopy(protocol.PROCESS_PROFILE),
                'protocol_sha256': sha256((ROOT / 'release/colab_private_owned_projection.py').read_bytes()).hexdigest(),
                'preparation': deepcopy(protocol.PREPARATION_CONTRACT)}}
    return declaration, payload


def run_cases(out, manifest):
    protocol = module('colab_private_owned_projection', manifest)
    resources = module('resource_profiles', manifest)
    phases = module('stage_phase_receipts', manifest)
    declaration, payload = public_fixtures(protocol)
    class Profile:
        def __init__(self, contract):
            self.resource_contract = contract
            for k in resources.FIELDS:
                setattr(self, k, contract['limits'][k])
    calls = []
    def invoke(label, request, operation, expected_error=None):
        check(); sequence = len(calls) + 1
        need(label == CASES[sequence - 1], 'Fixed finite fixture order')
        write(out / ('%02d.request.json' % sequence), canonical({'label': label, 'request': request}))
        try:
            value = operation()
            returned = {'type': 'return', 'value': value}
        except Exception as exc:
            returned = {'type': 'exception', 'class': type(exc).__name__, 'message': str(exc)}
        write(out / ('%02d.return.json' % sequence), canonical(returned))
        passed = returned['type'] == ('exception' if expected_error else 'return')
        if expected_error:
            passed = passed and returned.get('class') == expected_error
        calls.append({'label': label, 'passed': passed, 'saved_return': identity(canonical(returned))})
        need(passed, 'Retained fixture result did not match its predeclared class: ' + label)
    old_names = resources.NAMES[:-1]
    expected_old = {'legacy-600s-32m-v1': (600, 32 << 20, 8 << 20),
        'research-3600s-128m-v1': (3600, 128 << 20, 8 << 20),
        'public-ml-600s-work1g-art32m-v1': (600, 32 << 20, 8 << 20),
        'private-ml-cpu600-as16g-art96m-v1': (600, 96 << 20, 8 << 20),
        'private-owned-encoder-cpu1560-as16g-art96m-v1': (1560, 96 << 20, 2 << 20)}
    def old_contracts():
        result = {name: resources.contract(name) for name in old_names}
        need(set(result) == set(expected_old), 'All five old profiles retained')
        need(all(tuple(result[n]['limits'][k] for k in resources.FIELDS) == v
                 for n, v in expected_old.items()), 'Original old resource limits')
        return result
    invoke(CASES[0], expected_old, old_contracts)
    def new_contract():
        value = resources.contract(resources.PRIVATE_OWNED_PROJECTION)
        need(value['limits'] == {'max_wall_seconds': 2340, 'max_artifact_bytes': 128 << 20,
             'max_output_bytes': 2 << 20, 'max_work_file_bytes': 96 << 20}, 'Exact new closed profile')
        return resources.owned_projection_contract(value)
    invoke(CASES[1], {'new_profile': resources.PRIVATE_OWNED_PROJECTION}, new_contract)
    for stage, label in (('forward', CASES[2]), ('replay', CASES[3])):
        data = declaration(stage)
        invoke(label, data, lambda data=data: protocol.declaration(canonical(data), 'synthetic-projection'))
    old = Profile(resources.contract(resources.PRIVATE_OWNED_ENCODER))
    new = Profile(resources.contract(resources.PRIVATE_OWNED_PROJECTION))
    invoke(CASES[4], {'profile': old.resource_contract, 'schema': protocol.SCHEMA},
           lambda: resources.require_private_profile(old, {'schema': protocol.SCHEMA}), 'ResourceProfileError')
    invoke(CASES[5], {'profile': new.resource_contract, 'schema': resources.PRIVATE_OWNED_ENCODER_SCHEMA},
           lambda: resources.require_private_profile(new, {'schema': resources.PRIVATE_OWNED_ENCODER_SCHEMA}), 'ResourceProfileError')
    wrong = declaration('forward'); wrong['files'][0]['bytes'] = True
    invoke(CASES[6], wrong, lambda: protocol.declaration(canonical(wrong), 'synthetic-projection'), 'PrivateInputError')
    wrong = declaration('forward'); next(r for r in wrong['files'] if r['name'] == 'OBSERVED_0.bin')['bytes'] = 32769
    wrong['total_bytes'] = sum(r['bytes'] for r in wrong['files'])
    invoke(CASES[7], wrong, lambda: protocol.declaration(canonical(wrong), 'synthetic-projection'), 'PrivateInputError')
    wrong = payload('forward'); wrong['code_sha256'] = '0' * 64
    invoke(CASES[8], wrong, lambda: protocol.contract(wrong), 'PrivateInputError')
    wrong = payload('forward'); wrong['private_inputs']['process_profile']['wall_seconds'] += 1
    invoke(CASES[9], wrong, lambda: protocol.contract(wrong), 'PrivateInputError')
    wrong = payload('forward'); wrong['artifacts'].remove('forward_once_v1.original.zip')
    invoke(CASES[10], wrong, lambda: protocol.contract(wrong), 'PrivateInputError')
    wrong = declaration('replay'); wrong['files'].append({'name': 'ARBITRARY.py', 'path': '/synthetic/ARBITRARY.py',
                                                        'bytes': 1, 'sha256': '0' * 64})
    wrong['total_bytes'] += 1
    invoke(CASES[11], wrong, lambda: protocol.declaration(canonical(wrong), 'synthetic-projection'), 'PrivateInputError')
    def limits():
        value = {'new': phases.observation_limits({'private_protocol_sha256': manifest['files']['colab_private_owned_projection.py']['sha256']}),
                 'old': phases.observation_limits({'private_protocol_sha256': '0' * 64})}
        need(value == {'new': (2 << 20, 1024), 'old': (256 << 10, 128)}, 'Scoped finite observation limits')
        return value
    invoke(CASES[12], {'phase_capture_is_not_scientific_success': True}, limits)
    def old_exact():
        old_source = whole(ROOT / 'parent_release/colab_private_owned_encoder.py', 2 << 20)
        new_source = whole(ROOT / 'release/colab_private_owned_encoder.py', 2 << 20)
        need(old_source == new_source, 'Old protocol and hashlock byte-identical')
        def fn(path):
            tree = ast.parse(whole(path, 2 << 20))
            node = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == '_hepta_owned_main')
            return ast.dump(node, include_attributes=False)
        need(fn(ROOT / 'parent_release/remote_runner.py') == fn(ROOT / 'release/remote_runner.py'),
             'Old parent/child ownership and resource branch AST unchanged')
        return {'old_protocol': identity(old_source), 'old_owned_main_ast_equal': True}
    invoke(CASES[13], {'old_science_body_executed': False}, old_exact)
    need(len(calls) == 14, 'Exact fixed fixture frontier')
    return calls


def main():
    global CLOSING, DEADLINE
    p = argparse.ArgumentParser(); p.add_argument('--output', required=True)
    args = p.parse_args(); os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    out = Path(args.output)
    need(out.is_absolute() and out.parent.resolve() == out.parent, 'New local fixture namespace')
    out.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'ndu.projection-protocol-qualification.v1', 'passed': False,
              'declared_cases': CASES, 'model_calls': 0, 'provider_calls': 0,
              'scientific_code_imports': 0, 'fixture_control_modules_imported': 3}
    status = 1
    try:
        raw = whole(ROOT / 'metadata/RELEASE_MANIFEST.json', 1 << 20)
        manifest = parse(raw)
        before = {n: identity(whole(ROOT / 'release' / n, 2 << 20, pin))
                  for n, pin in manifest['files'].items()}
        write(out / 'SOURCE_BEFORE.json', canonical(before))
        result['cases'] = run_cases(out, manifest)
        after = {n: identity(whole(ROOT / 'release' / n, 2 << 20, pin))
                 for n, pin in manifest['files'].items()}
        need(after == before, 'All released source unchanged')
        write(out / 'SOURCE_AFTER.json', canonical(after))
        result.update(passed=True, groups=14, expected_rejections=8, source_manifest=identity(raw))
        status = 0
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    if not CLOSING:
        CLOSING = True; DEADLINE = min(START + TOTAL, time.monotonic() + 10)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, DEADLINE - time.monotonic()))
    check(); write(out / 'RESULT.json', canonical(result))
    paths = sorted(p for p in out.iterdir() if p.is_file())
    rows = {p.name: identity(whole(p, 2 << 20)) for p in paths}
    write(out / 'FILE_MANIFEST.json', canonical({'files': rows}))
    target = out.with_name(out.name + '.original.zip')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_STORED) as archive:
        for path in paths + [out / 'FILE_MANIFEST.json']:
            check(); archive.write(path, path.name)
            need(target.stat().st_size <= 8 << 20, 'Hard metadata artifact cap')
    check()
    archive_pin = identity(whole(target, 8 << 20))
    with zipfile.ZipFile(target) as archive:
        need(set(archive.namelist()) == set(rows) | {'FILE_MANIFEST.json'}
             and len(archive.infolist()) == len(rows) + 1
             and archive.read('FILE_MANIFEST.json') == canonical({'files': rows}),
             'All and only full original artifact members')
        for name, pin in rows.items():
            check(); need(identity(archive.read(name)) == pin, 'Whole ZIP CRC/SHA/EOF')
    with target.open('rb') as file:
        os.fsync(file.fileno())
    write(out.with_name(out.name + '.RECEIPT.json'), canonical({'exit_code': status,
        'passed': result['passed'], 'archive': archive_pin, 'groups': len(result.get('cases', []))}))
    check(); print(json.dumps({'passed': result['passed'], 'archive': archive_pin}, sort_keys=True), flush=True)
    check(); os._exit(status)


if __name__ == '__main__':
    main()
