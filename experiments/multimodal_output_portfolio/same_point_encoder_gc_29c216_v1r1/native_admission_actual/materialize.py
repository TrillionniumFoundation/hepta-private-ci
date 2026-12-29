"""Materialize already independently reviewed native qualification originals."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-gc-original-inputs-29c21622-v1/native_admission_v1')
FILES = {
    'NATIVE_BUILD_AND_FAILED_PREFIXES.original.zip': (329474, 'd9156b67d1c2da55a5ff75f10e508e2d0780799132eb81c89adaade83dc33a94'),
    'NATIVE_V1R2_ACTUAL.original.zip': (141200, 'a2690f87691a865cd542394b001d1cdd0b021ff54a6c95b0183473cdf549e65d'),
    'NATIVE_PEER.original.zip': (108231, '837b413d3b532299f00c667ae5df39d25ea30ed417d09cbe57839ea7bee81f82'),
    'ROOT_READBACK.original.json': (4537, '7e3373c988d32902ee008ce4aa564d680d7a34dfe24ac73fad6bba04cf691293'),
}
BINARY = {'path': '/home/qian-qi/HeptaRuntimeTasks/ndu-numeric-desktop-build-29c21622-v1/runtime_binary/ndu-finite-law-numeric',
          'bytes': 590392, 'sha256': '9f2eaa5454f73f8e833703f341d7b01151bfbf0e801f8f9594c3562e76e9b291'}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def whole(p, cap):
    assert p.is_absolute() and p.resolve(strict=True) == p
    with p.open('rb') as f:
        a = os.fstat(f.fileno())
        assert stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    assert token(a) == token(b) and len(raw) == a.st_size
    return raw


def write(p, raw):
    assert p.parent.resolve(strict=True) == p.parent
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert whole(p, len(raw)) == raw


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    signal.alarm(50)
    raw_packet = sys.stdin.buffer.read((1 << 20) + 1)
    assert len(raw_packet) <= 1 << 20
    packet = json.loads(raw_packet)
    assert set(packet) == set(FILES)
    bodies = {}
    for name, (size, sha) in FILES.items():
        raw = base64.b64decode(packet[name], validate=True)
        assert pin(raw) == {'bytes': size, 'sha256': sha}
        if name.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                names = z.namelist()
                assert len(names) == len(set(names)) and z.testzip() is None
                assert sum(i.file_size for i in z.infolist()) <= 8 << 20
                if 'FILE_MANIFEST.json' in names:
                    mf = json.loads(z.read('FILE_MANIFEST.json'))['files']
                    assert set(names) == set(mf) | {'FILE_MANIFEST.json'}
                    assert all(pin(z.read(n)) == expected for n, expected in mf.items())
        bodies[name] = raw
    review = json.loads(bodies['ROOT_READBACK.original.json'])
    assert review['passed'] and review['independent_exact_field_count'] == 24
    assert review['normal_job'] == '1a2bc65180b-49c7-78b2' and review['normal_exit_code'] == 0
    assert review['candidate_native_reexecutions'] == 0
    assert review['commands'] == 6 and review['contexts'] == 2 and review['records'] == 49
    assert pin(whole(Path(BINARY['path']), 1 << 20)) == {k: BINARY[k] for k in ('bytes', 'sha256')}
    assert not ROOT.exists() and ROOT.parent.resolve(strict=True) == ROOT.parent
    ROOT.mkdir(mode=0o700)
    originals = []
    for name, raw in bodies.items():
        write(ROOT / name, raw)
        originals.append({'path': str(ROOT / name), **pin(raw)})
    binding = {'base_native_commit': 'b066437990dae3b4950ac2711bcf3f7ac8f54d08',
        'binary_path': BINARY['path'], 'binary_sha256': BINARY['sha256'],
        'build_source_manifest_sha256': '74d0d69f23584a41098737b72d9ef5e67fe4a6ec6f0969bdb474c31615bd4dd9',
        'profile': 'ndu.native-c0.numeric.v1'}
    admission = {'schema': 'ndu.encoder-GC.worker-admission.v1', 'actual_binding': binding,
        'binary': BINARY, 'passed': True, 'kind': 'new-build-same-wire-qualification',
        'full_originals_independently_admitted': True, 'originals': originals}
    raw = (json.dumps(admission, sort_keys=True, separators=(',', ':')) + '\n').encode()
    write(ROOT / 'NATIVE_ADMISSION.actual.json', raw)
    result = {'passed': True, 'admission': {'path': str(ROOT / 'NATIVE_ADMISSION.actual.json'), **pin(raw)},
        'original_count': len(originals), 'original_bytes': sum(x['bytes'] for x in originals),
        'native_calls': 0, 'candidate_calls': 0, 'model_calls': 0, 'target_body_reads': 0,
        'global_NDU_or_environment_or_F_admission': False}
    out = (json.dumps(result, sort_keys=True) + '\n').encode()
    write(ROOT / 'MATERIALIZATION.original.json', out)
    print(out.decode(), end='', flush=True)


if __name__ == '__main__':
    main()
