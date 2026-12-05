"""Read-only export of the already selected joint91 inputs; no model calls."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import resource
import struct
import sys
import tarfile
import time

SOURCE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts')
NATIVE = Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-native-20261205-v1')
CANDIDATE = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2/output/01.CANDIDATE_MODEL.json')
PINS = {
    'trained.json': (SOURCE / 'TRAINED_MODEL.json', '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'),
    'candidate.json': (CANDIDATE, '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'),
    'environment.json': (SOURCE / 'ENVIRONMENT_REFERENCE.json', '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'),
    'prior_native_RESULT.json': (NATIVE / 'output/RESULT.json', '71fa3d4f2cf6638cdf159a0f0c9ade65f633e760d1ce024b593e9ea0d285f9c9'),
    'prior_native_PLAN.json': (NATIVE / 'PLAN.json', '9767a349e4d69deda5201c03e1d743f5aceadb08035ac5c98b3ec44fe06fd277'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def read(path, expected):
    before = path.stat()
    assert path.is_file() and not path.is_symlink() and before.st_nlink == 1
    raw = path.read_bytes()
    after = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    assert identity(before) == identity(after) and sha(raw) == expected, str(path)
    return raw


def words(raw):
    n = json.loads(raw)['network']
    x = [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']
    assert len(x) == 4324
    return [struct.pack('<d', x) for x in x]


def main():
    started = time.monotonic()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700, exist_ok=False)
    raw = {name: read(path, pin) for name, (path, pin) in PINS.items()}
    result = json.loads(raw['prior_native_RESULT.json'])
    assert result['native_quality_qualified'] and result['joint_finite_TRAIN_reference_qualified']
    assert len(result['worlds']) == 64 and [w['ordinal'] for w in result['worlds']] == list(range(64))
    for w in result['worlds']:
        name = 'world_%02d.json' % w['ordinal']
        path = SOURCE / ('TRAIN64_PUBLIC/train_fit53_%04d_PUBLIC.json' % w['ordinal'])
        PINS[name] = path, w['public_sha256']
        raw[name] = read(path, w['public_sha256'])
    old, new = words(raw['trained.json']), words(raw['candidate.json'])
    allow = set(range(4128, 4272)) | {4320, 4321, 4322}
    changes = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
    assert len(changes) == 91 and all(i in allow for i in changes)
    patch = {'original_sha256': sha(raw['trained.json']), 'candidate_sha256': sha(raw['candidate.json']),
             'word_count': 4324, 'allowed_word_count': 147, 'protected_words': 4177,
             'changes': [{'index': i, 'old_f64le': old[i].hex(), 'new_f64le': new[i].hex()} for i in changes]}
    raw['JOINT91_PATCH.json'] = encoded(patch)
    manifest = {name: {'bytes': len(data), 'sha256': sha(data),
                      **({'source_path': str(PINS[name][0])} if name in PINS else {})}
                for name, data in sorted(raw.items())}
    raw['INPUT_MANIFEST.json'] = encoded(manifest)
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode='w') as tar:
        for name, data in sorted(raw.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(data), 0o600, 0
            tar.addfile(item, io.BytesIO(data))
    compressed = gzip.compress(archive.getvalue(), mtime=0)
    assert len(compressed) < 1024 * 1024
    (root / 'INPUTS.tar.gz').write_bytes(compressed)
    for name, (path, pin) in PINS.items():
        assert read(path, pin) == raw[name]
    report = {'status': 'PASS', 'input_manifest_sha256': sha(raw['INPUT_MANIFEST.json']),
              'files': len(raw), 'bytes': len(compressed), 'sha256': sha(compressed),
              'path': str(root / 'INPUTS.tar.gz'), 'read_only_inputs_unchanged': True,
              'model_calls': 0, 'optimizer_calls': 0, 'entropy_draws': 0,
              'wall_seconds': time.monotonic() - started}
    (root / 'RESULT.json').write_bytes(encoded(report))
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
