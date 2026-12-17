"""Read-only closure of three completed safe-action experiment directories."""
from datetime import datetime, timezone
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import os
import resource
import shutil
import signal
import stat
import struct
import time

from reconstruct_candidate import apply, payload

HERE = Path(__file__).resolve().parent
ROOTS = {
    'compiler': Path('/home/qian-qi/.local/state/wsp-train64-safe-action-q-20261204-v1'),
    'native': Path('/home/qian-qi/.local/state/wsp-train64-safe-action-native-20261204-v1'),
    'owner': Path('/home/qian-qi/.local/state/wsp-train64-safe-action-owner-20261204-v1'),
}
ORIGINAL = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def meta(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def read(path, keep=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode)
        digest = hashlib.sha256(); chunks = []
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            if keep:
                chunks.append(chunk)
        after = os.fstat(fd)
        assert meta(before) == meta(after) == meta(os.lstat(path)), str(path)
        return {'bytes': before.st_size, 'sha256': digest.hexdigest(), 'metadata': meta(before)}, b''.join(chunks)
    finally:
        os.close(fd)


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def main():
    start = time.monotonic(); os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (120, 122))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expired(signum, frame):
        raise TimeoutError('read-only collection limit')
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, 150)
    plan_raw = (HERE / 'PLAN.json').read_bytes(); plan = json.loads(plan_raw)
    for pin in plan['inputs'] + plan['sources']:
        actual, _ = read(pin['path'])
        assert actual['bytes'] == pin['bytes'] and actual['sha256'] == pin['sha256']
    assert shutil.disk_usage(HERE).free >= 32 * 1024**2
    out = HERE / 'output'; out.mkdir(mode=0o700, exist_ok=False)
    save(out / 'COLLECTION_STARTED.json', {'utc': datetime.now(timezone.utc).isoformat(), 'plan_sha256': sha(plan_raw)})
    records = []; total = 0; paths = {}
    for key, root in ROOTS.items():
        entries = sorted(root.rglob('*'))
        assert all(not p.is_symlink() for p in entries)
        files = [p for p in entries if not p.is_dir()]
        assert all(p.is_file() for p in files)
        paths[key] = [str(p.relative_to(root)) for p in files]
        for path in files:
            assert len(records) < 2000 and total + path.stat().st_size <= 2 * 1024**3
            info, _ = read(path); total += info['bytes']
            records.append({'root': key, 'relative_path': str(path.relative_to(root)), **info})
            assert len(records) <= 2000 and total <= 2 * 1024**3
    _, original = read(ORIGINAL, True)
    _, candidate = read(ROOTS['compiler'] / 'output/PROPOSAL_MODEL.json', True)
    _, compile_raw = read(ROOTS['compiler'] / 'output/RESULT.json', True)
    _, native_raw = read(ROOTS['native'] / 'output/RESULT.json', True)
    _, owner_raw = read(ROOTS['owner'] / 'output/RESULT.json', True)
    _, receipt_raw = read(ROOTS['owner'] / 'output/OWNER_RECEIPT.json', True)
    compiled = json.loads(compile_raw); native = json.loads(native_raw); owner = json.loads(owner_raw); receipt = json.loads(receipt_raw)
    assert compiled['eligible_for_native'] and native['native_quality_qualified'] and owner['reference_guard_qualified']
    assert receipt['restored_original_bytes'] and receipt['current_durable_completion'] and not receipt['active_model_modified']
    a, b = payload(json.loads(original)), payload(json.loads(candidate))
    allow = set(range(4128, 4272)) | {4320, 4321, 4322}
    changed = [i for i in range(4324) if a[i*8:(i+1)*8] != b[i*8:(i+1)*8]]
    assert len(changed) == 79 and changed == compiled['proposal']['changed_indices']
    assert set(changed) <= allow and len(set(range(4324)) - allow) == 4177
    delta = [Q.from_float(struct.unpack('<d', b[i*8:(i+1)*8])[0]) - Q.from_float(struct.unpack('<d', a[i*8:(i+1)*8])[0]) for i in sorted(allow)]
    changes = [{'index': i, 'expected_hex': a[i*8:(i+1)*8].hex(), 'replacement_hex': b[i*8:(i+1)*8].hex()} for i in changed]
    assert changes[:16] == receipt['derived_patch']['exact_edit_preview']
    patch = {'schema': 'hepta.fit53.safe-action.exact-parameter-patch.v1', 'word_byte_order': 'little-endian binary64',
             'original': {'bytes': len(original), 'sha256': sha(original)}, 'candidate': {'bytes': len(candidate), 'sha256': sha(candidate)},
             'tensor': 'network.f64', 'tensor_words': 4324, 'editable_words': 147, 'protected_words': 4177,
             'allowed_indices': sorted(allow), 'changed_words': len(changes), 'changes': changes,
             'delta_l1_exact': str(sum(abs(v) for v in delta)), 'delta_linf_exact': str(max(abs(v) for v in delta)),
             'delta_l2_squared_exact': str(sum(v*v for v in delta)),
             'owner_canonical_patch_sha256': receipt['derived_patch']['canonical_patch_sha256'],
             'owner_overlay_original_sha256': receipt['source_sha256'],
             'owner_overlay_candidate_sha256': receipt['candidate']['sha256'],
             'owner_overlay_restored_sha256': receipt['restoration']['sha256']}
    assert apply(original, patch) == candidate
    patch_pin = save(out / 'EXACT_PARAMETER_PATCH.json', patch)
    copied = []
    for label in ['candidate', 'restoration']:
        path = Path(receipt[label]['manifest_path'])
        assert ROOTS['owner'] in path.parents
        info, raw = read(path, True)
        target = out / (label.upper() + '_ARTIFACT_MANIFEST.json')
        with target.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        copied.append({'path': str(target), 'bytes': len(raw), 'sha256': sha(raw), 'source_path': str(path)})
    for key, root in ROOTS.items():
        assert [str(p.relative_to(root)) for p in sorted(p for p in root.rglob('*') if not p.is_dir())] == paths[key]
    for record in records:
        path = ROOTS[record['root']] / record['relative_path']
        assert meta(os.lstat(path)) == record['metadata'], str(path)
    manifest_pin = save(out / 'RAW_EVIDENCE_MANIFEST.json', {'roots': {k: str(v) for k,v in ROOTS.items()}, 'files': records, 'file_count': len(records), 'total_bytes': total})
    for pin in plan['inputs'] + plan['sources']:
        actual, _ = read(pin['path'])
        assert actual['bytes'] == pin['bytes'] and actual['sha256'] == pin['sha256']
    result = {'schema': 'hepta.fit53.safe-action.read-only-evidence-closure.v1', 'status': 'PASS',
              'plan_sha256': sha(plan_raw), 'model_calls': 0, 'optimizer_calls': 0, 'new_draws': 0,
              'model_or_active_pointer_modified': False, 'inputs_unchanged': True, 'full_directories_metadata_unchanged': True,
              'exact_candidate_reconstructed': True, 'patch': patch_pin, 'raw_manifest': manifest_pin,
              'artifact_manifests': copied, 'file_count': len(records), 'total_bytes': total,
              'finished_utc': datetime.now(timezone.utc).isoformat(), 'wall_seconds': time.monotonic() - start,
              'cpu_seconds': time.process_time(), 'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result_pin = save(out / 'RESULT.json', result)
    print(json.dumps({'status': result['status'], 'result': result_pin, 'file_count': len(records), 'total_bytes': total, 'wall_seconds': result['wall_seconds']}), flush=True)


if __name__ == '__main__':
    main()
