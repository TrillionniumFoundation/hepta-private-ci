"""Check compact transport without invoking the original entry or its 12 runs."""
import argparse
import ast
import base64
import copy
import json
import lzma
from pathlib import Path
import subprocess
import sys
import tempfile

import transport_decode as decoder
from build_transport import check_frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--built', required=True, type=Path)
    args = parser.parse_args()
    check_frozen()
    root = args.built.resolve()
    source_path = root / 'gate_compact_task.py'
    source = source_path.read_bytes()
    build = json.loads((root / 'build_report.json').read_bytes())
    decoder.transport_checked(source, build['generated_entry_bytes'], build['generated_entry_sha256'],
                              'generated source')
    decoder.transport_require(len(source) <= 262144, 'source size')
    constants = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id.startswith('TRANSPORT_'):
                constants[node.targets[0].id] = ast.literal_eval(node.value)
    packed = base64.b85decode(constants['TRANSPORT_MODEL_B85'])
    decoder.transport_require(packed == (root / 'model.json.xz').read_bytes(), 'embedded model equality')
    params = [constants[name] for name in ('TRANSPORT_PACKED_SHA', 'TRANSPORT_MODEL_SIZE',
              'TRANSPORT_MODEL_SHA', 'TRANSPORT_PACK_SHA', 'TRANSPORT_HEADER_SHA',
              'TRANSPORT_COMPRESSED_SHA', 'TRANSPORT_ENTRY_SHA')]
    pack, entry, identities = decoder.transport_restore(packed, *params)
    inputs = Path(__file__).resolve().parent.parent / 'r18_gate_performance' / 'transport_inputs'
    decoder.transport_require(pack == (inputs / 'original_input.pack').read_bytes(), 'full original pack equality')
    decoder.transport_require(entry == (inputs / 'oversize_entry.data').read_bytes(), 'full original entry equality')

    directory = root / 'local_verify'
    directory.mkdir()
    process = subprocess.run([sys.executable, '-B', str(source_path), '--compact-verify-only'],
                             cwd=directory, capture_output=True, text=True, timeout=30)
    decoder.transport_require(process.returncode == 0, 'standalone verification failed: ' + process.stderr)
    receipt_raw = (directory / 'gate_compact_transport.json').read_bytes()
    receipt = json.loads(receipt_raw)
    decoder.transport_require(receipt['compact_verification_only'] and receipt['reconstruction_complete']
                              and not receipt['original_executed'] and not receipt['original_completed']
                              and not receipt['original_benchmark_requested'], 'verification execution status')
    decoder.transport_require(receipt['pack_sha256'] == params[3]
                              and receipt['original_entry_sha256'] == params[6], 'standalone original identities')
    decoder.transport_require(receipt['checked_pack_members'] == 32 and receipt['npz_members'] == 3
                              and receipt['checked_zip_members'] == identities['checked_zip_members'],
                              'standalone member counts')
    decoder.transport_require(sorted(p.name for p in directory.iterdir()) == ['gate_compact_transport.json'],
                              'unexpected original experiment output')
    for name, content in [('stdout.txt', process.stdout), ('stderr.txt', process.stderr)]:
        with (directory / name).open('x') as stream:
            stream.write(content)

    model = json.loads(lzma.decompress(packed))
    failures = []

    def rejects(name, operation, fragment):
        try:
            operation()
        except ValueError as error:
            decoder.transport_require(fragment in str(error), name + ': unexpected error ' + str(error))
            failures.append(dict(name=name, rejected=True, error=str(error)))
        else:
            raise ValueError(name + ': corruption accepted')

    def restore_model(changed):
        raw = json.dumps(changed, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
        changed_packed = lzma.compress(raw, preset=0)
        return decoder.transport_restore(changed_packed, decoder.transport_sha(changed_packed),
            len(raw), decoder.transport_sha(raw), *params[3:])

    def flip_b64(text, last=False):
        raw = base64.b64decode(text)
        decoder.transport_require(bool(raw), 'nonempty corruption fixture')
        pos = len(raw)-1 if last else 0
        return base64.b64encode(raw[:pos]+bytes([raw[pos] ^ 1])+raw[pos+1:]).decode()

    broken = bytes([packed[0] ^ 1]) + packed[1:]
    rejects('packed_model_byte_flip', lambda: decoder.transport_restore(broken, *params), 'packed model sha256')
    changed = copy.deepcopy(model)
    npz = next(row['node'] for row in changed['pack']['files'] if row['path'].endswith('.npz'))
    member = next(part for part in npz['parts'] if part['kind'] == 'member')
    member['plain']['base64'] = flip_b64(member['plain']['base64'])
    rejects('npz_plain_byte_flip', lambda: restore_model(changed), ': plain: sha256')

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
    npz = next(row['node'] for row in changed['pack']['files'] if row['path'].endswith('.npz'))
    npz['parts'][-1]['base64'] = flip_b64(npz['parts'][-1]['base64'], last=True)
    rejects('zip_directory_literal_flip', lambda: restore_model(changed), ': complete zip: sha256')

    changed = copy.deepcopy(model)
    prefix = base64.b64decode(changed['pack']['prefix'])
    changed['pack']['prefix'] = base64.b64encode(prefix[:8]+bytes([prefix[8] ^ 1])+prefix[9:]).decode()
    rejects('pack_header_literal_flip', lambda: restore_model(changed), 'pinned header sha256')

    changed = copy.deepcopy(model)
    plain = next(row['node'] for row in changed['pack']['files'] if not row['path'].endswith('.npz'))
    plain['base64'] = flip_b64(plain['base64'])
    rejects('non_npz_member_literal_flip', lambda: restore_model(changed), ': plain: sha256')

    original_lzma = decoder.transport_original_lzma
    def incompatible_lzma(raw):
        encoded = original_lzma(raw)
        return bytes([encoded[0] ^ 1]) + encoded[1:]
    decoder.transport_original_lzma = incompatible_lzma
    try:
        rejects('incompatible_original_lzma_stream', lambda: decoder.transport_restore(packed, *params),
                'pinned original compressed sha256')
    finally:
        decoder.transport_original_lzma = original_lzma

    changed = copy.deepcopy(model)
    changed['entry']['after_payload'] = flip_b64(changed['entry']['after_payload'])
    rejects('original_entry_suffix_flip', lambda: restore_model(changed), 'pinned original entry: sha256')

    bad_source = source.replace(constants['TRANSPORT_MODEL_B85'].encode(), base64.b85encode(broken), 1)
    decoder.transport_require(bad_source != source, 'actual source corruption')
    with tempfile.TemporaryDirectory(prefix='r18-transport-refusal-') as temp:
        bad_root = Path(temp)
        bad_path = bad_root / 'broken_task.py'
        bad_path.write_bytes(bad_source)
        negative = subprocess.run([sys.executable, '-B', str(bad_path), '--compact-verify-only'],
                                  cwd=bad_root, capture_output=True, text=True, timeout=30)
        failure_raw = (bad_root / 'gate_compact_transport.json').read_bytes()
        failure = json.loads(failure_raw)
        decoder.transport_require(negative.returncode != 0 and not failure['original_executed']
                                  and not failure['reconstruction_complete']
                                  and failure.get('error') == 'packed model sha256', 'actual refusal receipt')
        decoder.transport_require(sorted(p.name for p in bad_root.iterdir())
                                  == ['broken_task.py', 'gate_compact_transport.json'], 'refusal output extent')
    with (root / 'refusal_receipt.json').open('xb') as stream:
        stream.write(failure_raw)
    failures.append(dict(name='actual_corrupt_source_refusal_receipt', rejected=True,
                         exit_code=negative.returncode, source_sha256=decoder.transport_sha(bad_source),
                         receipt_sha256=decoder.transport_sha(failure_raw), original_executed=False))
    report = dict(
        schema='hepta.r18.gate-compact-transport-validation.v1', passed=True,
        full_original_pack_byte_equality=True, full_original_entry_byte_equality=True,
        generated_source_bytes=len(source), generated_source_sha256=decoder.transport_sha(source),
        checked_pack_members=identities['checked_pack_members'], npz_members=identities['npz_members'],
        checked_zip_members=identities['checked_zip_members'], standalone_exit_code=process.returncode,
        standalone_receipt_sha256=decoder.transport_sha(receipt_raw),
        standalone_reconstruction_cpu_seconds=receipt['reconstruction_cpu_seconds'],
        standalone_reconstruction_wall_seconds=receipt['reconstruction_wall_seconds'],
        standalone_outer_wall_seconds=receipt['outer_wall_seconds'],
        original_entry_executed=False, original_experiment_outputs_present=False,
        corruption_checks=failures, actual_cross_version_environment_tested=False,
        corruption_scope='Inner-layer tests recompute outer model hashes to exercise independently pinned inner checks; '
                         'simulated stream mismatches are not actual cross-version runs.',
        experiment_executed=False, remote_task_started=False)
    with (root / 'validation_report.json').open('x') as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
