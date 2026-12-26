"""Verify the generated transport entry without executing the frozen experiment."""
import argparse
import ast
import base64
import copy
import json
import lzma
from pathlib import Path
import subprocess
import sys

import transport_decode as decoder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--built', required=True, type=Path)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--entry', required=True, type=Path)
    args = parser.parse_args()
    root = args.built.resolve()
    source_path = root / 'direct_transport_task.py'
    source = source_path.read_bytes()
    build = json.loads((root / 'build_report.json').read_bytes())
    decoder.transport_checked(source, build['generated_entry_bytes'], build['generated_entry_sha256'], 'generated source')
    decoder.transport_require(len(source) <= 262144, 'source size')
    constants = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.startswith('TRANSPORT_'):
                constants[name] = ast.literal_eval(node.value)
    packed = base64.b85decode(constants['TRANSPORT_MODEL_B85'])
    decoder.transport_require(packed == (root / 'model.json.xz').read_bytes(), 'embedded packed equality')
    params = [constants[name] for name in ('TRANSPORT_PACKED_SHA', 'TRANSPORT_MODEL_SIZE',
              'TRANSPORT_MODEL_SHA', 'TRANSPORT_BUNDLE_SHA', 'TRANSPORT_ENTRY_SHA')]
    bundle, entry, identities = decoder.transport_restore(packed, *params)
    decoder.transport_require(bundle == args.bundle.read_bytes(), 'independent full ZIP byte equality')
    decoder.transport_require(entry == args.entry.read_bytes(), 'independent full entry byte equality')

    directory = root / 'local_verify'
    directory.mkdir()
    process = subprocess.run([sys.executable, '-B', str(source_path), '--transport-verify-only'],
                             cwd=directory, capture_output=True, text=True, timeout=30)
    decoder.transport_require(process.returncode == 0, 'standalone verification failed: ' + process.stderr)
    receipt = json.loads((directory / 'transport_receipt.json').read_bytes())
    decoder.transport_require(receipt['verification_only'] and receipt['reconstruction_complete']
                              and not receipt['original_executed'] and not receipt['original_completed'],
                              'verification execution status')
    decoder.transport_require(receipt['bundle_sha256'] == params[3] and receipt['entry_sha256'] == params[4],
                              'standalone original identities')
    decoder.transport_require(receipt['checked_members'] == 45, 'standalone checked member count')
    decoder.transport_require(not (directory / 'direct_execution.json').exists()
                              and not (directory / 'direct_artifacts.zip').exists(), 'experiment output unexpectedly present')

    model = json.loads(lzma.decompress(packed))
    failures = []

    def rejects(name, operation, message_fragment):
        try:
            operation()
        except ValueError as error:
            decoder.transport_require(message_fragment in str(error), name + ': unexpected error ' + str(error))
            failures.append(dict(name=name, rejected=True, error=str(error)))
        else:
            raise ValueError(name + ': corruption accepted')

    def restore_model(changed):
        raw = json.dumps(changed, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
        changed_packed = lzma.compress(raw, preset=0)
        return decoder.transport_restore(changed_packed, decoder.transport_sha(changed_packed),
            len(raw), decoder.transport_sha(raw), params[3], params[4])

    broken = bytes([packed[0] ^ 1]) + packed[1:]
    rejects('packed_byte_flip', lambda: decoder.transport_restore(broken, *params), 'packed model sha256')

    changed = copy.deepcopy(model)
    first = next(p for p in changed['bundle']['parts'] if p['kind'] == 'member')
    raw = base64.b64decode(first['plain']['base64'])
    first['plain']['base64'] = base64.b64encode(bytes([raw[0] ^ 1]) + raw[1:]).decode()
    rejects('member_plain_byte_flip', lambda: restore_model(changed), ': plain: sha256')

    original_deflate = decoder.transport_deflate
    def incompatible_deflate(raw, level):
        encoded = original_deflate(raw, level)
        return bytes([encoded[0] ^ 1]) + encoded[1:]
    decoder.transport_deflate = incompatible_deflate
    try:
        rejects('incompatible_zlib_stream', lambda: decoder.transport_restore(packed, *params), ': stored: sha256')
    finally:
        decoder.transport_deflate = original_deflate

    changed = copy.deepcopy(model)
    tail = changed['bundle']['parts'][-1]
    raw = base64.b64decode(tail['base64'])
    tail['base64'] = base64.b64encode(raw[:-1] + bytes([raw[-1] ^ 1])).decode()
    rejects('literal_directory_byte_flip', lambda: restore_model(changed), 'bundle: complete zip: sha256')

    changed = copy.deepcopy(model)
    raw = base64.b64decode(changed['entry']['after_payload'])
    changed['entry']['after_payload'] = base64.b64encode(bytes([raw[0] ^ 1]) + raw[1:]).decode()
    rejects('original_entry_byte_flip', lambda: restore_model(changed), 'pinned original entry: sha256')

    report = dict(schema='hepta.r17.lossless-transport-validation.v1', passed=True,
        original_zip_byte_equality=True, original_entry_byte_equality=True,
        generated_source_bytes=len(source), generated_source_sha256=decoder.transport_sha(source),
        checked_members=identities['checked_members'], standalone_exit_code=process.returncode,
        standalone_receipt_sha256=decoder.transport_sha((directory / 'transport_receipt.json').read_bytes()),
        standalone_reconstruction_cpu_seconds=receipt['reconstruction_cpu_seconds'],
        standalone_reconstruction_wall_seconds=receipt['reconstruction_wall_seconds'],
        standalone_outer_wall_seconds=receipt['outer_wall_seconds'], corruption_checks=failures,
        experiment_executed=False, remote_task_started=False)
    with (root / 'validation_report.json').open('x') as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
