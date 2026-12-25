"""Copy pinned R7 words for a separately released, zero-fit W3 diagnostic.

Only stdlib byte/metadata operations are permitted here. No NumPy/Torch import,
linear algebra, model/optimizer, original or failed-552 forward is executed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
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
LATEST_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
PARENT_SHA = '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73'
BASE_ID = '24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def jb(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw):
    def pairs(xs):
        out = {}
        for k, v in xs:
            if k in out:
                raise ValueError('DUPLICATE_KEY')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def read_pin(path, expected, size=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        assert before.st_size <= 4 * 1024 ** 2
        with os.fdopen(os.dup(fd), 'rb') as f:
            raw = f.read(4 * 1024 ** 2 + 1)
        after = os.fstat(fd)
        assert all(getattr(before, k) == getattr(after, k) for k in
                   ('st_ino', 'st_dev', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
    finally:
        os.close(fd)
    assert len(raw) == before.st_size and sha(raw) == expected
    if size is not None:
        assert len(raw) == size
    return raw


def finite_f32(raw, words):
    assert len(raw) == words * 4
    assert all(math.isfinite(x[0]) for x in struct.iter_unpack('<f', raw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--source-sha', required=True)
    args = ap.parse_args()
    assert sha(Path(__file__).read_bytes()) == args.source_sha
    out = Path(args.out)
    out.mkdir(mode=0o700, exist_ok=False)
    records = []
    start = time.monotonic()

    def write(name, raw):
        p = out / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        assert p.read_bytes() == raw
        q = {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}
        records.append(q)
        return q

    capture_root = ORIGINAL / 'original72_capture'
    capture_raw = read_pin(capture_root / 'MANIFEST.json', CAPTURE_SHA)
    capture = unique(capture_raw)
    assert capture['schema'] == 'wsp.laya.fixed72.activation_capture.v1'
    assert capture['status'] == 'CAPTURE_COMPLETE_NOT_REPAIR'
    assert capture['complete_row_receipts'] == 72
    cm = {x['name']: x for x in capture['records']}
    assert len(cm) == len(capture['records']) == 937
    write('provenance/CAPTURE72_MANIFEST.original.json', capture_raw)

    def capture_read(name):
        assert Path(name).name == name and name not in ('', '.', '..')
        x = cm[name]
        return read_pin(capture_root / name, x['sha256'], x['bytes'])

    started_raw = capture_read('STARTED.json')
    write('provenance/CAPTURE72_STARTED.original.json', started_raw)
    binding = unique(started_raw)['binding']
    assert binding['adapter_sha256'] == LATEST_SHA and binding['base_id'] == BASE_ID
    rows, hidden = [], []
    for i in range(72):
        name = f'{i:03d}_receipt.json'
        rr = capture_read(name)
        row = unique(rr)
        assert row['index'] == i and row['kind'] == ('PRICE' if i < 32 else 'ACT')
        assert type(row['target_class']) is int and 0 <= row['target_class'] < 7
        for key in ('kind', 'row_id', 'input_id'):
            assert row[key] == binding['ordered_rows'][i][key]
        h = row['tensors']['scorer3_input']
        assert h['shape'] == [1, 7, 768] and h['dtype'] == 'torch.float32'
        assert h['byte_order'] == 'little' and h['bytes'] == 21504
        raw = capture_read(h['name'])
        assert sha(raw) == h['sha256']
        finite_f32(raw, 7 * 768)
        assert capture_read(row['tensors']['input_marker_mask']['name']) == b'\x01' * 7
        assert capture_read(row['tensors']['input_qtype']['name']) == struct.pack('<q', 0)
        write('receipts/' + name, rr)
        hidden.append(raw)
        rows.append({'index': i, 'kind': row['kind'], 'row_id': row['row_id'],
                     'input_id': row['input_id'], 'target_class': row['target_class'] if i < 32 else None,
                     'receipt_sha256': sha(rr), 'hidden_sha256': sha(raw),
                     'hidden_offset': i * 21504, 'hidden_bytes': 21504, 'legal_options': list(range(7))})
    hpin = write('original72_H.f32le', b''.join(hidden))
    write('ROW_INDEX.json', jb(rows))

    head_root = ORIGINAL / 'original_full_three_layer_snapshot'
    head_raw = read_pin(head_root / 'MANIFEST.json', HEAD_SHA)
    head = unique(head_raw)
    assert head['parent_adapter_sha256'] == PARENT_SHA
    assert head['latest_adapter_sha256'] == LATEST_SHA and head['base_id'] == BASE_ID
    assert head['parent_anchor_is_actual_F32_norm_reference'] is True
    assert head['effective_BA_real_arithmetic_identity_substituted_for_words'] is False
    write('provenance/HEAD_MANIFEST.original.json', head_raw)
    tensors = {x['name']: x for x in head['tensors']}
    parents = {}
    mapping = {'scorer.1': ('parent_scorer_1', 768 * 768),
               'scorer.3': ('parent_scorer_3', 768), 'act_head.2': ('parent_act_head_2', 2 * 256)}
    for layer, (name, n) in mapping.items():
        rec = tensors[name]
        assert rec['basis'] == 'ACTUAL_STORED_PARENT_EFFECTIVE_NORM_ANCHOR'
        parts, offset = [], 0
        for part in rec['parts']:
            assert part['offset'] == offset and Path(part['name']).name == part['name']
            raw = read_pin(head_root / part['name'], part['sha256'], part['bytes'])
            parts.append(raw)
            offset += len(raw)
        raw = b''.join(parts)
        assert sha(raw) == rec['sha256'] and len(raw) == rec['bytes']
        finite_f32(raw, n)
        parents[layer] = write('parent/' + layer + '.f32le', raw)

    wm_raw = read_pin(COMPLETED / 'MANIFEST.json', WORKER_SHA)
    wm_doc = unique(wm_raw)
    wm = {x['path']: x for x in wm_doc['files']}
    assert len(wm) == len(wm_doc['files'])
    write('provenance/R7_WORKER_MANIFEST.original.json', wm_raw)
    latest = {}
    for layer, (_, n) in mapping.items():
        rel = 'latest_effective/' + layer + '.f32le'
        rec = wm[rel]
        raw = read_pin(COMPLETED / rel, rec['sha256'], rec['bytes'])
        finite_f32(raw, n)
        latest[layer] = write('latest/' + layer + '.f32le', raw)
    assert latest['scorer.3']['sha256'] == wm['arms/original_latest_noop/stored_effective_row.f32le']['sha256']
    braw = read_pin(COMPLETED / 'EXACT_IDEAL_BUDGET.private.json', BUDGET_SHA)
    assert wm['EXACT_IDEAL_BUDGET.private.json']['sha256'] == BUDGET_SHA
    write('EXACT_IDEAL_BUDGET.original.json', braw)
    source_root = ROOT / 'frozen_prelaunch/prior_R7_complete/R7_current/source'
    for name, expected in (
        ('readout_math.py', '25afaea1d8f1731b1007994d2bfa742a0e9529271153d9038b0ff6ca5b7bd333'),
        ('capture_contract.py', 'f6a34eed92e9a820a45baeaa3d4124f987b46bc179986f081d770811d1477c80'),
        ('phase_a_worker.py', 'ad48989f4bdb4debd58a86bd598bbc3975dc2fb95dd8b80f3ccab8d3dcf58571')):
        write('pinned_sources/' + name, read_pin(source_root / name, expected))
    assert 'numpy' not in sys.modules and 'torch' not in sys.modules
    manifest = {'schema': 'hepta-pocket-pairwise-original-inputs-v1',
                'status': 'BYTE_COPY_COMPLETE_NO_LINEAR_ALGEBRA',
                'preparer_sha256': args.source_sha, 'files': list(records),
                'shape': [72, 7, 768], 'training_rows': 32, 'protection_rows': 40,
                'parent': parents, 'latest': latest, 'hidden': hpin,
                'epoch': 'ORIGINAL_CAPTURE_AND_R7_STORED_EFFECTIVE_WORDS',
                'failed552_output_files_opened': 0, 'historical480_output_files_opened': 0,
                'new_forward': 0, 'new_fit': 0, 'linear_algebra_calls': 0,
                'original_package_sha256': '76a94d15eafd1e9b565e2e6b1bd149253f58934046f76279257aee4937407539'}
    manifest_raw = jb(manifest)
    write('INPUT_MANIFEST.json', manifest_raw)
    archive = out.parent / 'Pocket4_Original72_Pairwise_Inputs_0b80.private.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rec in records:
            z.write(out / rec['path'], rec['path'])
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for rec in records:
            raw = z.read(rec['path'])
            assert len(raw) == rec['bytes'] and sha(raw) == rec['sha256']
    print(json.dumps({'status': manifest['status'], 'root': str(out),
                      'input_manifest_sha256': sha(manifest_raw), 'content_files': len(records),
                      'archive_path': str(archive), 'archive_bytes': archive.stat().st_size,
                      'archive_sha256': sha(archive.read_bytes()), 'wall_seconds': time.monotonic() - start}))


if __name__ == '__main__':
    main()
