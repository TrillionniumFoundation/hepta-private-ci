"""One strict metadata-only revision; never regenerate requests or run physics."""
import argparse
import json
from pathlib import Path
import re
import shutil
import traceback
from tree400_io import (check_manifest, checked_package, confined, identity,
                       manifest, source_identity, write_json)

HERE = Path(__file__).resolve().parent
STUDY = 'experiments/multimodal_output_portfolio/native_bounded_tree400_20261225/'
PROBE = 'codex-rs/hepta-neuron/examples/hcsn_qvi_tree400_probe.rs'
ADDITION = b'#![recursion_limit = "256"]\n\n'


def verify_delta(old_source, expected_new):
    contract = json.loads((HERE/'COMPILE_REVISION_V1.json').read_bytes())
    old_raw = (old_source/STUDY/'SOURCE_MANIFEST.json').read_bytes()
    if identity(old_raw)['sha256'] != contract['old_source_manifest_sha256']:
        raise ValueError('The original complete source identity differs')
    new = source_identity()
    if new != expected_new:
        raise ValueError('The newly published complete source differs')
    old_rows = json.loads(old_raw)['repository_files']
    new_rows = json.loads((HERE/'SOURCE_MANIFEST.json').read_bytes())['repository_files']
    additions = {STUDY+'rebind_compile_revision.py', STUDY+'COMPILE_REVISION_V1.json'}
    if set(new_rows) != set(old_rows) | additions:
        raise ValueError('This revision contains undeclared source additions/removals')
    repository = HERE.parents[2]
    for name, expected in old_rows.items():
        before = confined(old_source, name).read_bytes()
        after = confined(repository, name).read_bytes()
        if identity(before) != expected:
            raise ValueError('An original source member changed: '+name)
        if after != (ADDITION+before if name == PROBE else before):
            raise ValueError('Only the exact probe recursion attribute may change: '+name)
    return contract, old_raw, new


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    result = {'schema': 'hepta.tree400.compile-rebind.v1', 'status': 'running',
              'scientific_imports': 0, 'prepare_calls': 0, 'forward_calls': 0,
              'compiler_calls': 0, 'old_matrix_reruns': 0}
    try:
        contract, old_source_raw, new = verify_delta(args.old_source, args.source_manifest_sha256)
        if not re.fullmatch('[0-9a-f]{40}', args.source_commit):
            raise ValueError('The complete new publication commit is required')
        check_manifest(args.old_package)
        old_payload = (args.old_package/'PAYLOAD.json').read_bytes()
        old_manifest = (args.old_package/'FILE_MANIFEST.json').read_bytes()
        failure = args.failure_stderr.read_bytes()
        if (identity(old_payload) != contract['old_payload']
                or identity(old_manifest) != contract['old_package_manifest']
                or identity(failure) != contract['first_compile_stderr']
                or (args.old_package/'SOURCE_MANIFEST.json').read_bytes() != old_source_raw):
            raise ValueError('A first prepare or compile-failure original differs')
        payload = json.loads(old_payload)
        if (payload['source_manifest_sha256'] != contract['old_source_manifest_sha256']
                or payload['source_commit'] != contract['old_source_commit']):
            raise ValueError('Original payload/source linkage differs')
        package = args.output/'payload'
        package.mkdir()
        retained = {}
        for name in json.loads(old_manifest)['files']:
            if name in ('PAYLOAD.json', 'SOURCE_MANIFEST.json'):
                continue
            source = confined(args.old_package, name)
            destination = confined(package, name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            if source.read_bytes() != destination.read_bytes():
                raise ValueError('An unchanged payload member differs')
            retained[name] = identity(destination.read_bytes())
        (package/'SOURCE_MANIFEST.json').write_bytes((HERE/'SOURCE_MANIFEST.json').read_bytes())
        payload['source_manifest_sha256'], payload['source_commit'] = new, args.source_commit
        write_json(package/'PAYLOAD.json', payload)
        original = json.loads(old_payload)
        restored = dict(payload)
        for key in ('source_manifest_sha256', 'source_commit'):
            restored[key] = original[key]
        if restored != original:
            raise ValueError('A matrix/request/model descriptor changed')
        (args.output/'PREVIOUS_PAYLOAD.original.json').write_bytes(old_payload)
        (args.output/'PREVIOUS_SOURCE_MANIFEST.original.json').write_bytes(old_source_raw)
        (args.output/'FIRST_COMPILE.stderr.original.txt').write_bytes(failure)
        write_json(package/'FILE_MANIFEST.json', manifest(package))
        new_payload = identity((package/'PAYLOAD.json').read_bytes())
        checked_package(package, new_payload['sha256'])
        result.update(status='passed', old_source_manifest_sha256=contract['old_source_manifest_sha256'],
            source_manifest_sha256=new, source_commit=args.source_commit,
            old_payload=identity(old_payload), new_payload=new_payload,
            payload_manifest=identity((package/'FILE_MANIFEST.json').read_bytes()),
            retained_members=retained, unchanged_cases=len(payload['cases']),
            changed_payload_fields=['source_manifest_sha256', 'source_commit'],
            delta='one compile-time recursion attribute; all old23 members otherwise unchanged')
    except Exception as error:
        result.update(status='failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        write_json(args.output/'REBIND_RECEIPT.json', result)
        write_json(args.output/'FILE_MANIFEST.json', manifest(args.output))
    print(json.dumps({k: v for k, v in result.items() if k != 'retained_members'}))
    if result['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('old-source', 'old-package', 'failure-stderr', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--source-commit', required=True)
    run(parser.parse_args())
