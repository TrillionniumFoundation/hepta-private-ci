"""Copy only original train32 words for a separately reviewed joint upper bound.

This preparer performs byte/hash/schema checks only. It imports no model library,
evaluates no neuron, changes no checkpoint and reads no historical480 tensors.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import stat
import struct
import sys
import time
import zipfile


ROOT = Path('/tmp/wsp0b80-pocket-tail-552-v1/inputs/phasea')
ORIGINAL = ROOT / 'frozen_prelaunch/prior_R7_complete/original_inputs/inputs'
COMPLETED = ROOT / 'completed_event/actual_output/worker'
CAPTURE_SHA = '275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180'
HEAD_SHA = '1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac'
WORKER_SHA = 'a849f3fd7384e5d9880592a37f295391f0081356f77ae462e38a805d6d08926f'
BUDGET_SHA = 'ce8b8148bcf66153e24dd474967c1958b1a17735564e310bfc84e107460c3a57'
NOOP_SHA = 'eb06d6f229d4d2821faa7701bcaffa155f5bb3eabaf07116b11e3e59da2c914f'
LATEST_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
PARENT_SHA = '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
BASE_ID = '24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            assert key not in result, 'DUPLICATE_KEY'
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def read_pin(path, expected, size=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= 4 * 1024 ** 2
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read(4 * 1024 ** 2 + 1)
        after = os.fstat(fd)
        assert all(getattr(before, key) == getattr(after, key) for key in
                   ('st_ino', 'st_dev', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
    finally:
        os.close(fd)
    assert len(raw) == before.st_size and sha(raw) == expected
    if size is not None:
        assert len(raw) == size
    return raw


def finite_words(raw, count):
    assert len(raw) == 4 * count
    assert all(((word >> 23) & 255) != 255 for (word,) in struct.iter_unpack('<I', raw))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--source-sha', required=True)
    args = parser.parse_args()
    assert sha(Path(__file__).read_bytes()) == args.source_sha
    out = Path(args.out)
    out.mkdir(mode=0o700, exist_ok=False)
    records = []
    started = time.monotonic()

    def write(name, raw):
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        assert target.read_bytes() == raw
        record = {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}
        records.append(record)
        return record

    capture_root = ORIGINAL / 'original72_capture'
    capture_raw = read_pin(capture_root / 'MANIFEST.json', CAPTURE_SHA)
    capture = unique(capture_raw)
    assert capture['schema'] == 'wsp.laya.fixed72.activation_capture.v1'
    assert capture['status'] == 'CAPTURE_COMPLETE_NOT_REPAIR'
    assert capture['complete_row_receipts'] == 72
    capture_records = {record['name']: record for record in capture['records']}
    assert len(capture_records) == len(capture['records']) == 937
    write('provenance/CAPTURE72_MANIFEST.original.json', capture_raw)

    def capture_read(name):
        assert Path(name).name == name and name not in ('', '.', '..')
        record = capture_records[name]
        return read_pin(capture_root / name, record['sha256'], record['bytes'])

    started_raw = capture_read('STARTED.json')
    write('provenance/CAPTURE72_STARTED.original.json', started_raw)
    binding = unique(started_raw)['binding']
    assert binding['adapter_sha256'] == LATEST_SHA and binding['base_id'] == BASE_ID
    rows, packed = [], {'X': [], 'H': [], 'PRICE_logits': []}
    for index in range(32):
        receipt_raw = capture_read(f'{index:03d}_receipt.json')
        receipt = unique(receipt_raw)
        assert receipt['index'] == index and receipt['kind'] == 'PRICE'
        assert type(receipt['target_class']) is int and 0 <= receipt['target_class'] < 7
        for key in ('kind', 'row_id', 'input_id'):
            assert receipt[key] == binding['ordered_rows'][index][key]
        assert capture_read(receipt['tensors']['input_marker_mask']['name']) == b'\x01' * 7
        assert capture_read(receipt['tensors']['input_qtype']['name']) == struct.pack('<q', 0)
        row = {'index': index, 'kind': 'PRICE', 'row_id': receipt['row_id'],
               'input_id': receipt['input_id'], 'target_class': receipt['target_class'],
               'legal_options': list(range(7)), 'receipt_sha256': sha(receipt_raw)}
        for short, source, shape, count in (
            ('X', 'scorer1_input', [1, 7, 768], 7 * 768),
            ('H', 'scorer3_input', [1, 7, 768], 7 * 768),
            ('PRICE_logits', 'price_logits', [1, 7], 7)):
            tensor = receipt['tensors'][source]
            assert tensor['shape'] == shape and tensor['dtype'] == 'torch.float32'
            assert tensor['byte_order'] == 'little' and tensor['bytes'] == 4 * count
            raw = capture_read(tensor['name'])
            assert sha(raw) == tensor['sha256']
            finite_words(raw, count)
            packed[short].append(raw)
            row[short] = {'sha256': sha(raw), 'offset': index * 4 * count, 'bytes': 4 * count}
        write(f'receipts/{index:03d}_receipt.json', receipt_raw)
        rows.append(row)
    for key, chunks in packed.items():
        write('train32_' + key + '.f32le', b''.join(chunks))
    write('ROW_INDEX.json', jb(rows))

    head_root = ORIGINAL / 'original_full_three_layer_snapshot'
    head_raw = read_pin(head_root / 'MANIFEST.json', HEAD_SHA)
    head = unique(head_raw)
    assert head['parent_adapter_sha256'] == PARENT_SHA
    assert head['latest_adapter_sha256'] == LATEST_SHA and head['base_id'] == BASE_ID
    assert head['parent_anchor_is_actual_F32_norm_reference'] is True
    assert head['effective_BA_real_arithmetic_identity_substituted_for_words'] is False
    write('provenance/HEAD_MANIFEST.original.json', head_raw)
    tensors = {record['name']: record for record in head['tensors']}
    mapping = {'scorer.1': ('parent_scorer_1', 768 * 768),
               'scorer.3': ('parent_scorer_3', 768), 'act_head.2': ('parent_act_head_2', 2 * 256)}

    def head_read(name, count):
        record = tensors[name]
        chunks, offset = [], 0
        for part in record['parts']:
            assert part['offset'] == offset and Path(part['name']).name == part['name']
            raw = read_pin(head_root / part['name'], part['sha256'], part['bytes'])
            chunks.append(raw)
            offset += len(raw)
        raw = b''.join(chunks)
        assert sha(raw) == record['sha256'] and len(raw) == record['bytes']
        finite_words(raw, count)
        return raw

    for layer, (name, count) in mapping.items():
        assert tensors[name]['basis'] == 'ACTUAL_STORED_PARENT_EFFECTIVE_NORM_ANCHOR'
        write('parent/' + layer + '.f32le', head_read(name, count))
    write('bias_scorer.1.f32le', head_read('bias_scorer_1', 768))
    write('bias_scorer.3.f32le', head_read('bias_scorer_3', 1))

    worker_raw = read_pin(COMPLETED / 'MANIFEST.json', WORKER_SHA)
    worker = unique(worker_raw)
    worker_records = {record['path']: record for record in worker['files']}
    assert len(worker_records) == len(worker['files'])
    write('provenance/R7_WORKER_MANIFEST.original.json', worker_raw)
    for layer, (_, count) in mapping.items():
        relative = 'latest_effective/' + layer + '.f32le'
        record = worker_records[relative]
        raw = read_pin(COMPLETED / relative, record['sha256'], record['bytes'])
        finite_words(raw, count)
        write('latest/' + layer + '.f32le', raw)
    for name, path, expected in (
        ('EXACT_IDEAL_BUDGET.original.json', 'EXACT_IDEAL_BUDGET.private.json', BUDGET_SHA),
        ('NOOP_RESULT.original.json', 'arms/original_latest_noop/RESULT.json', NOOP_SHA)):
        assert worker_records[path]['sha256'] == expected
        write(name, read_pin(COMPLETED / path, expected, worker_records[path]['bytes']))

    for destination, source, expected in (
        ('model.py', 'original_deployed_class_source/model.py',
         '64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d'),
        ('resident_model.py', 'original_deployed_class_source/resident_model.py',
         '5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb'),
        ('common.py', 'original_ACT_statistic_tail_source/common.py',
         '09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f')):
        write('pinned_sources/' + destination, read_pin(ORIGINAL / source, expected))

    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    manifest = {'schema': 'hepta-pocket-original-train32-joint-bound-inputs-v1',
                'status': 'BYTE_COPY_COMPLETE_NO_NEURON_EVALUATION',
                'preparer_sha256': args.source_sha, 'files': list(records),
                'shape': [32, 7, 768], 'editable_W1_rows': [0, 1, 2, 3],
                'training_rows': 32, 'new_neuron_evaluations': 0, 'new_forward': 0,
                'new_fit': 0, 'historical480_tensor_reads': 0, 'failed552_output_reads': 0,
                'epoch': 'ORIGINAL_CAPTURE_AND_R7_STORED_EFFECTIVE_WORDS',
                'original_package_sha256': '76a94d15eafd1e9b565e2e6b1bd149253f58934046f76279257aee4937407539'}
    manifest_raw = jb(manifest)
    content_files, content_bytes = len(records), sum(record['bytes'] for record in records)
    write('INPUT_MANIFEST.json', manifest_raw)
    archive = out.parent / 'Pocket4_Original32_Joint_Bound_Inputs_0b80.private.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
        for record in records:
            zipped.write(out / record['path'], record['path'])
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        for record in records:
            raw = zipped.read(record['path'])
            assert len(raw) == record['bytes'] and sha(raw) == record['sha256']
    print(json.dumps({'status': manifest['status'], 'root': str(out),
                      'input_manifest_sha256': sha(manifest_raw), 'input_manifest_bytes': len(manifest_raw),
                      'content_files': content_files, 'content_bytes_excluding_manifest': content_bytes,
                      'archive_path': str(archive), 'archive_bytes': archive.stat().st_size,
                      'archive_sha256': sha(archive.read_bytes()),
                      'wall_seconds': time.monotonic() - started}, sort_keys=True))


if __name__ == '__main__':
    main()
