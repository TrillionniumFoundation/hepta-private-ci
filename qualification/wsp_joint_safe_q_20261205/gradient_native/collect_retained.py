"""Read-only manifest and exact gradient-candidate archive; no model calls."""
import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import tarfile
import time

ROOTS = {
    'training': Path('/home/qian-qi/.local/state/wsp-joint-q-gradient-20261205-v1'),
    'native': Path('/home/qian-qi/.local/state/wsp-joint-q-gradient-native-20261205-v1'),
}
PINS = {
    'training/PLAN.json': '6e31f7b2aa36e02c98893f3c68d295b85759769981f49821bed9f390cb3797cd',
    'training/output/RESULT.json': 'f31f748896541e178b1d499ffa7acf9b7a94cae73bbc516473b6609e47a7f58e',
    'native/RUN_PLAN.json': '7c2e66b3532729eec7b3e9bc6ee9828b68af0354ae1d2d03f03d14d91e22ce95',
    'native/RUN_RESULT.json': '7d0982966f42a72972a5239afc112953ecc073e9277d2ff34bac0d3395499c5d',
    'native/fista/output/RESULT.json': '6c576a67b84736de912ababc9e94db1cb600a9140156b36df7811c8efdfe3095',
    'native/adam/output/RESULT.json': 'f653dc49cd12299e834e510c483f9bae858d0ba3143427f86baff1764765a208',
}
CANDIDATE_PINS = {
    'fista': '4584516e655303176879468087ac95fbbec44d55b75b7aa9d0531072494f9d22',
    'adam': '26e2791f23b52f4fb781100a352af6886183c449df9f31b802889568379fc4a8',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def identity(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def inventory():
    result = {}
    for name, root in ROOTS.items():
        for path in sorted(root.rglob('*')):
            info = path.lstat()
            assert not stat.S_ISLNK(info.st_mode)
            if stat.S_ISDIR(info.st_mode):
                continue
            assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            result[name + '/' + str(path.relative_to(root))] = (path, identity(info))
    return result


def words(model):
    network = model['network']
    values = [v for row in network['w1'] for v in row] + network['b1']
    values += [v for row in network['w2'] for v in row] + network['b2']
    assert len(values) == 4324
    return [struct.pack('<d', value) for value in values]


def main():
    start = time.monotonic()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (45, 55))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    output = Path(sys.argv[1])
    output.mkdir(mode=0o700, exist_ok=False)
    before = inventory()
    manifest = {}
    for name, (path, stamp) in before.items():
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for raw in iter(lambda: stream.read(1024**2), b''):
                digest.update(raw)
        assert identity(path.stat()) == stamp
        manifest[name] = {'path': str(path), 'bytes': stamp[2], 'sha256': digest.hexdigest(), 'stat_identity': list(stamp)}
    for name, expected in PINS.items():
        assert manifest[name]['sha256'] == expected
    baseline = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3/artifacts/TRAINED_MODEL.json')
    base_raw = baseline.read_bytes()
    assert sha(base_raw) == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
    base = json.loads(base_raw)
    old = words(base)
    members = {}
    records = []
    for method, expected in CANDIDATE_PINS.items():
        path = ROOTS['training'] / 'output' / method / 'CANDIDATE.json'
        raw = path.read_bytes()
        assert sha(raw) == expected
        model = json.loads(raw)
        current = words(model)
        changes = [i for i in range(4324) if current[i] != old[i]]
        assert len(changes) == 147 and set(changes) == set(range(4128, 4272)) | {4320, 4321, 4322}
        patch = {
            'original_sha256': sha(base_raw), 'method': method,
            'candidate': {'path': str(path), 'bytes': len(raw), 'sha256': expected},
            'words': 4324, 'allowed_words': 147, 'protected_words': 4177,
            'changes': [{'index': i, 'old_f64le': old[i].hex(), 'new_f64le': current[i].hex()} for i in changes],
        }
        rebuilt = copy.deepcopy(base)
        for change in patch['changes']:
            i = change['index']
            value = struct.unpack('<d', bytes.fromhex(change['new_f64le']))[0]
            if i < 4320:
                rebuilt['network']['w2'][(i - 4128) // 48][(i - 4128) % 48] = value
            else:
                rebuilt['network']['b2'][i - 4320] = value
        assert encode(rebuilt) == raw
        members[method + '/PATCH.json'] = encode(patch)
        failure = ROOTS['training'] / 'output' / method / 'EXACT_VIOLATIONS.json'
        members[method + '/EXACT_VIOLATIONS.json'] = failure.read_bytes()
        assert sha(members[method + '/EXACT_VIOLATIONS.json']) == manifest['training/output/' + method + '/EXACT_VIOLATIONS.json']['sha256']
        records.append({'method': method, 'candidate_sha256': expected, 'candidate_bytes': len(raw), 'changed_words': len(changes), 'full_model_exact_reconstruction': True})
    assert inventory() == before and sha(baseline.read_bytes()) == sha(base_raw)
    manifest_raw = encode({'scopes': {k: str(v) for k, v in ROOTS.items()}, 'files': manifest, 'files_unchanged_after_collection': True})
    members['MODEL_RECONSTRUCTION_RECEIPT.json'] = encode({'original_sha256': sha(base_raw), 'candidates': records})
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode='w') as archive:
        for name, raw in sorted(members.items()):
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(raw), 0o600, 0
            archive.addfile(entry, io.BytesIO(raw))
    compressed = gzip.compress(payload.getvalue(), mtime=0)
    (output / 'RAW_EVIDENCE_MANIFEST.json').write_bytes(manifest_raw)
    (output / 'PATCHES.tar.gz').write_bytes(compressed)
    result = {'status': 'PASS', 'new_model_calls': 0, 'new_optimizer_calls': 0, 'new_draws': 0,
              'original_scopes_unchanged': True, 'raw_files': len(manifest), 'raw_bytes': sum(item['bytes'] for item in manifest.values()),
              'manifest_bytes': len(manifest_raw), 'manifest_sha256': sha(manifest_raw),
              'archive_bytes': len(compressed), 'archive_sha256': sha(compressed), 'archive_members': len(members),
              'exact_reconstructed_candidates': 2, 'wall_seconds': time.monotonic() - start}
    (output / 'RESULT.json').write_bytes(encode(result))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
