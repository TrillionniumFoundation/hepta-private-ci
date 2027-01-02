#!/usr/bin/env python3
"""Freeze real signed035 refs, replay its proof, and create two fresh HOST controllers."""
import argparse
import ast
import hashlib
import json
import os
import re
import stat
import sys
import types
from pathlib import Path

TASK = Path('/home/qq/hepta-razr-7981e29f-controller035-r1')
PRODUCT_ROOT = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
SOURCE = Path(__file__).resolve().parent
INPUT_SCHEMA = 'hepta.035.actual-signed-controller-preparation-input.v1'
REQUEST_KEYS = {'build_result', 'sign_result', 'signing_input', 'signed_apk'}


def need(ok, message):
    if not ok:
        raise RuntimeError('PREPARE035_' + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def read(path, maximum=8 * 1024 * 1024):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and 0 < before.st_size <= maximum, 'regular bounded file')
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, key) == getattr(after, key) for key in
             ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'stable input')
    return raw


def ref(path):
    raw = read(path)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def read_ref(row, maximum=8 * 1024 * 1024):
    need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
         and type(row['bytes']) is int and row['bytes'] > 0
         and type(row['sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['sha256']), 'complete positive reference')
    raw = read(row['path'], maximum)
    need(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'pinned original')
    return raw


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path) == raw, 'output readback')
    return ref(path)


def module(raw, path, name):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def constant(text, name, value):
    nodes = [node for node in ast.parse(text).body if isinstance(node, ast.Assign)
             and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
             and node.targets[0].id == name]
    need(len(nodes) == 1 and isinstance(nodes[0].value, ast.Constant)
         and nodes[0].value.value is None, 'one unbound template constant ' + name)
    old = ast.get_source_segment(text, nodes[0])
    need(text.count(old) == 1, 'unique template constant')
    return text.replace(old, name + ' = ' + repr(value), 1)


def prepare(value, input_ref):
    need(type(value) is dict and set(value) == {'schema', 'actual035', 'out'}
         and value['schema'] == INPUT_SCHEMA, 'closed preparation input')
    request = value['actual035']
    need(type(request) is dict and set(request) == REQUEST_KEYS, 'four actual refs')
    names = {'build_result': 'BUILD-RESULT.json', 'sign_result': 'RESULT.json',
             'signing_input': 'SIGNING-INPUT.json', 'signed_apk': 'hepta-local-0.568766035.0-hcsn-local-bg.apk'}
    for key, row in request.items():
        path = Path(row['path'])
        need(path.is_relative_to(PRODUCT_ROOT) and path.name == names[key], 'actual035 product path ' + key)
    observed = {key: read_ref(row, 512 * 1024 * 1024 if key == 'signed_apk' else 8 * 1024 * 1024)
                for key, row in request.items()}
    build = json.loads(observed['build_result'])
    signed = json.loads(observed['sign_result'])
    config = json.loads(observed['signing_input'])
    need(signed['passed'] is True and signed['signed'] is True and signed['signer_invocations'] == 1
         and signed['actual_signed_apk'] == request['signed_apk']
         and signed['input_sha256'] == request['signing_input']['sha256'], 'actual completed signature required')
    verification = config['evidence']['functional_verification']
    qualified = json.loads(read_ref(verification))
    need(qualified['passed'] is True and qualified['build_result'] == request['build_result'], 'same real qualified build')
    sources = {'contract': {k: build['input_contract'][k] for k in ('path', 'bytes', 'sha256')},
               'packager': {k: build['builder'][k] for k in ('path', 'bytes', 'sha256')},
               'verifier': qualified['verifier'], 'signer': config['evidence']['signer_source']}
    source_names = {'contract': 'product035_contract.py', 'packager': 'package035.py',
                    'verifier': 'verify_package035.py', 'signer': 'sign_hcsn_candidate035.py'}
    for key, row in sources.items():
        need(Path(row['path']).name == source_names[key] and Path(row['path']).is_relative_to(PRODUCT_ROOT), 'actual source path')
        read_ref(row)
    completions = {'build_complete': ref(Path(request['build_result']['path']).parent / 'BUILD-COMPLETE.json'),
                   'verification_complete': ref(Path(verification['path']).parent / 'VERIFICATION-COMPLETE.json')}
    output = Path(value['out'])
    need(output.parent == TASK and re.fullmatch('prepared-r[1-9][0-9]*', output.name)
         and output.resolve() == output and not output.exists() and output.parent.is_dir(), 'fresh isolated output')
    gate_template = read(SOURCE / 'controller_factory_functional_gate035_template.py')
    projection_template = read(SOURCE / 'proof_projection035_template.py')
    migration_raw = read(SOURCE / 'migrate_business_routes035.py')
    text = gate_template.decode()
    for name, data in {'EXPECTED': request, 'VERIFICATION': verification,
                       'SOURCES': sources, 'COMPLETIONS': completions}.items():
        text = constant(text, name, data)
    compile(text, '<frozen-gate035>', 'exec')
    output.mkdir(mode=0o700)
    intent = {'schema': 'hepta.035.controller-preparation-intent.v1', 'input': input_ref,
              'actual035': request, 'phone_operations': 0, 'automatic_retry': False}
    put(output / 'INTENT.json', encoded(intent))
    gate_path = output / 'source/controller_factory_functional_gate035.py'
    gate_ref = put(gate_path, text.encode())
    projection = constant(projection_template.decode(), 'GATE', gate_ref).encode()
    projection_path = output / 'source/proof_projection035.py'
    projection_ref = put(projection_path, projection)
    projector = module(projection, projection_path, 'actual035_frozen_projection')
    proof = projector.verify_actual035(copy_request(request))
    proof_ref = put(output / 'ACTUAL035-PACKAGE-PROOF.json', encoded(proof))
    migrator = module(migration_raw, SOURCE / 'migrate_business_routes035.py', 'actual035_route_migration')
    routes = migrator.prepare_routes(proof, proof_ref, output / 'business')
    for key, raw in observed.items():
        need(read_ref(request[key], 512 * 1024 * 1024) == raw, 'actual inputs changed')
    for path, raw in ((SOURCE / 'controller_factory_functional_gate035_template.py', gate_template),
                      (SOURCE / 'proof_projection035_template.py', projection_template),
                      (SOURCE / 'migrate_business_routes035.py', migration_raw)):
        need(read(path) == raw, 'source changed')
    result = {'schema': 'hepta.035.actual-signed-business-controller-preparation.v1', 'passed': True,
        'input': input_ref, 'source': ref(Path(__file__).resolve()), 'actual035': request,
        'gate': gate_ref, 'projection': projection_ref, 'proof': proof_ref, 'routes': routes,
        'phone_operations': 0, 'controller_executed': False, 'new_signer_invocations': 0,
        'new_semantic_inspector_invocations': 0, 'private_key_or_credential_files_read': False,
        'current_phone_idle_verified': False, 'business_success_claimed': False,
        'automatic_retry': False, 'old_sessions_copied': False}
    result_ref = put(output / 'RESULT.json', encoded(result))
    put(output / 'COMPLETE.json', encoded({'schema': result['schema'] + '.complete', 'passed': True,
                                         'result': result_ref, 'phone_operations': 0, 'controller_executed': False}))
    return result


def copy_request(value):
    return json.loads(json.dumps(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--input-sha256', required=True)
    args = parser.parse_args()
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode and not sys.flags.optimize, 'python3 -I -B')
    raw = read(args.input)
    need(re.fullmatch('[0-9a-f]{64}', args.input_sha256) and sha(raw) == args.input_sha256, 'reviewed actual input')
    result = prepare(json.loads(raw), ref(args.input))
    print(json.dumps({key: result[key] for key in ('schema', 'passed', 'routes', 'phone_operations', 'controller_executed')}))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'passed': False, 'error_type': type(error).__name__, 'error': str(error),
                          'phone_operations': 0, 'automatic_retry': False}))
        raise SystemExit(2)
