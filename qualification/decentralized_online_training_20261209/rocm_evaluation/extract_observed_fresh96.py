"""Derive exact stored arrays from the single observed 80-task run; no model/native imports."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import zipfile

MANIFEST_SHA = '3839560c4f900dee63c60acd485723aecaa6b55ebcb4dcfa26a9d4c40baecb17'
EVALUATION_SHA = 'f811ba554403b03b89c0f4ff23cb2fac4f5d6aea227fc8cb4d1fb53f20e3c87a'
CACHE_MANIFEST_SHA = 'c8f911c9628a457fe01780dcfd3b941ab0431d2a23d0f6edba507400dd42dce8'
ARMS = ('pure_KL', 'minnorm_numeric', 'minnorm_95_pureKL_05', 'margin_preservation')
PANELS = ('fresh_rewrites', 'fresh_neighbors', 'fresh_neutral')


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_exact(path, expected_sha, expected_size=None):
    path = Path(path).absolute()
    need(path.parent.resolve(strict=True) == path.parent, 'Canonical input parent')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Regular single-link input')
        need(0 <= before.st_size <= 32 * 1024 * 1024, 'Bounded original input')
        if expected_size is not None:
            need(before.st_size == expected_size, 'Original input size')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        after = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')
        need(all(getattr(before, x) == getattr(after, x) for x in fields), 'Input unchanged during read')
        need(len(raw) == before.st_size and digest(raw) == expected_sha, 'Exact original input bytes')
        current = path.stat(follow_symlinks=False)
        need(all(getattr(before, x) == getattr(current, x) for x in fields), 'Input path unchanged during read')
        return raw
    finally:
        os.close(fd)


def write_new(path, raw):
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--science', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-sha256', required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    source_raw = read_exact(Path(__file__), args.source_sha256)
    science = args.science.absolute()
    need(science.resolve(strict=True) == science, 'Original canonical science root')
    output = args.out.absolute()
    need(output.parent.resolve(strict=True) == output.parent and not output.exists(), 'New private output only')
    need(output != science and science not in output.parents, 'Derived output outside original science')
    output.mkdir(mode=0o700)
    inventory_raw = read_exact(args.inventory, MANIFEST_SHA)
    inventory = json.loads(inventory_raw)
    need(inventory['complete_inventory'] is True and len(inventory['files']) == 1343, 'Original complete inventory')
    files = {row['path']: row for row in inventory['files']}
    need(len(files) == 1343, 'Unique original inventory paths')
    used = {}

    def original(relative, expected=None):
        relative_path = Path(relative)
        need(not relative_path.is_absolute() and '..' not in relative_path.parts
             and '\\' not in relative and str(relative_path) == relative, 'Canonical original relative path')
        row = files[relative]
        if expected is not None:
            need(row['sha256'] == expected, 'Cross-manifest original input binding')
        raw = read_exact(science / relative, row['sha256'], row['bytes'])
        used[relative] = row
        return raw

    evaluation = json.loads(original('EVALUATION_RESULT.json', EVALUATION_SHA))
    cache_raw = original('PARENT_CACHE_MANIFEST.json', CACHE_MANIFEST_SHA)
    cache = json.loads(cache_raw)
    records = {row['key']: row for row in cache['records']}
    need(len(records) == len(cache['records']) == 831 and cache['completed'] == 831, 'All original parent records')
    keys = [key for panel in PANELS for key in evaluation['panels'][panel]['parent_context_keys']]
    need(len(keys) == len(set(keys)) == 96, 'Exactly the 96 original fresh panel contexts')
    need(all(len(evaluation['panels'][p]['parent_context_keys']) == 32 for p in PANELS), 'Original panel extents')
    need(all(tuple(evaluation['panels'][p]['arms']) == ARMS for p in PANELS), 'All four original arms and order')
    # This process imports only NumPy, never the model, runner, evaluator or native bridge.
    import numpy as np

    def array_file(relative, expected=None):
        raw = original(relative, expected)
        with np.load(io.BytesIO(raw), allow_pickle=False) as values:
            return {name: values[name].copy(order='C') for name in values.files}

    hidden, shifts, argmax, rows, batches = [], [], [], [], {}
    for i, key in enumerate(keys):
        row = records[key]
        need(row['index'] >= 0 and cache['records'][row['index']] == row, 'Original parent index')
        parent = array_file(row['path'], row['sha256'])
        need(set(parent) == {'ids', 'logits', 'hidden'}, 'Original parent NPZ members')
        ids, z, h = parent['ids'], parent['logits'], parent['hidden']
        need(ids.dtype.str == '<i8' and ids.ndim == 1 and ids.tolist() == row['ids'], 'Original exact token prefix')
        need(digest(json.dumps(row['ids'], separators=(',', ':')).encode()) == key, 'Original context key')
        need(z.dtype.str == '<f4' and z.shape == (50304,) and np.isfinite(z).all(), 'Original finite FP32 logits')
        need(h.dtype.str == '<f4' and h.shape == (512,) and np.isfinite(h).all(), 'Original finite FP32 hidden')
        need(int(np.argmax(z)) == row['parent_argmax'], 'Stored parent argmax equals original logits')
        b, j = row['native_batch'], row['native_row']
        need(type(b) is int and type(j) is int and 0 <= b < len(cache['batches']), 'Original native index')
        batch = cache['batches'][b]
        need(0 <= j < len(batch['keys']) and batch['keys'][j] == key, 'Original native row context key')
        if b not in batches:
            values = array_file(batch['path'], batch['sha256'])
            need(set(values) == {'group_shifts'}, 'Original native NPZ member')
            values = values['group_shifts']
            need(values.dtype.str == '<f8' and values.shape == (len(batch['keys']), 4, 10)
                 and np.isfinite(values).all(), 'Original finite FP64 four-arm shifts')
            batches[b] = values
        s = batches[b][j].copy(order='C')
        hidden.append(h)
        shifts.append(s)
        argmax.append(row['parent_argmax'])
        rows.append({'derived_row': i, 'panel': PANELS[i // 32], 'panel_row': i % 32,
            'context_key': key, 'ids': row['ids'], 'parent_record_index': row['index'],
            'parent_path': row['path'], 'parent_sha256': row['sha256'],
            'parent_argmax': row['parent_argmax'], 'hidden_f32_c_bytes_sha256': digest(h.tobytes(order='C')),
            'native_batch_index': b, 'native_batch_path': batch['path'], 'native_batch_sha256': batch['sha256'],
            'native_batch_row': j, 'native_event_indices': batch['native_event_indices'],
            'four_arm_shifts_f64_c_bytes_sha256': digest(s.tobytes(order='C'))})
    h = np.stack(hidden)
    s = np.stack(shifts)
    a = np.asarray(argmax, dtype='<i8')
    for p, panel in enumerate(PANELS):
        for arm_index, arm in enumerate(ARMS):
            reference = evaluation['panels'][panel]['arms'][arm]['arrays']
            need(reference['path'] == panel + '__' + arm + '.npz', 'Original panel array basename')
            saved = array_file('panels/' + reference['path'], reference['sha256'])
            need(saved['shifts'].dtype.str == '<f8' and saved['shifts'].shape == (32, 10)
                 and saved['shifts'].tobytes(order='C') == s[p*32:(p+1)*32, arm_index].tobytes(order='C'),
                 'Stored panel shifts exactly equal original native batch rows')
            need(saved['parent_argmax'].dtype.str == '<i8' and saved['parent_argmax'].shape == (32,)
                 and saved['parent_argmax'].tobytes(order='C') == a[p*32:(p+1)*32].tobytes(order='C'),
                 'Stored panel parent argmax equals original parent logits')
    payload = io.BytesIO()
    np.savez(payload, hidden=h, group_shifts=s, parent_argmax=a, context_keys=np.asarray(keys, dtype='S64'))
    payload = payload.getvalue()
    write_new(output / 'FRESH96_DERIVED.npz', payload)
    write_new(output / 'ORIGINAL_PARENT_CACHE_MANIFEST.json', cache_raw)
    # Re-read every source we actually used after extraction; no source was opened for writing.
    for relative, row in used.items():
        read_exact(science / relative, row['sha256'], row['bytes'])
    read_exact(args.inventory, MANIFEST_SHA)
    read_exact(Path(__file__), args.source_sha256)
    record = {'schema': 'hepta-observed-fresh96-exact-derived-arrays-v1',
        'original_science_job_id': '1a25aa35996-e37d-22b90', 'original_science_directory': str(science),
        'original_inventory_sha256': MANIFEST_SHA, 'original_evaluation_sha256': EVALUATION_SHA,
        'original_parent_cache_manifest_sha256': CACHE_MANIFEST_SHA, 'extractor_sha256': digest(source_raw),
        'panels': list(PANELS), 'arms': list(ARMS), 'contexts': 96, 'rows': rows,
        'sources_checked_before_and_after': list(used.values()),
        'arrays': {name: {'dtype': value.dtype.str, 'shape': list(value.shape),
            'c_bytes_sha256': digest(value.tobytes(order='C'))} for name, value in
            [('hidden', h), ('group_shifts', s), ('parent_argmax', a), ('context_keys', np.asarray(keys, dtype='S64'))]},
        'derived_npz': {'path': 'FRESH96_DERIVED.npz', 'bytes': len(payload), 'sha256': digest(payload)},
        'python': sys.version, 'numpy': np.__version__, 'all_input_bytes_verified': True,
        'model_forward_calls': 0, 'native_calls': 0, 'optimizer_calls': 0,
        'full_original_archive_custody_claimed': False, 'holdout_already_observed': True,
        'elapsed_seconds': time.perf_counter() - started}
    write_new(output / 'DERIVED_MANIFEST.json', encoded(record))
    archive = output / 'FRESH96_DERIVED_EVIDENCE.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for name in ('FRESH96_DERIVED.npz', 'ORIGINAL_PARENT_CACHE_MANIFEST.json', 'DERIVED_MANIFEST.json'):
            bundle.write(output / name, name)
    with archive.open('rb') as stream:
        archive_raw = stream.read()
    result = {'schema': record['schema'], 'complete': True, 'contexts': 96, 'source_files': len(used),
        'model_forward_calls': 0, 'native_calls': 0, 'optimizer_calls': 0, 'extractor_sha256': digest(source_raw),
        'archive': {'path': str(archive), 'bytes': len(archive_raw), 'sha256': digest(archive_raw)},
        'manifest_sha256': digest((output / 'DERIVED_MANIFEST.json').read_bytes()),
        'derived_npz_sha256': digest(payload), 'elapsed_seconds': time.perf_counter() - started}
    write_new(output / 'EXTRACTION_RESULT.json', encoded(result))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
