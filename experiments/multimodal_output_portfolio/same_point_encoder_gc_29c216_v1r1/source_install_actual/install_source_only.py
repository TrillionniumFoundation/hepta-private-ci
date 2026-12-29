"""Install the fixed V1R1 source archive; parse code without importing it."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1')
ARCHIVE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-gc-original-inputs-29c21622-v1/SOURCE.same-point-v1r1.original.zip')
ARCHIVE_PIN = {'bytes': 3747525, 'sha256': 'cd99097dc19826c4a367c41e6190eba324b5faa730299719ba9aa86bdd878a5c'}
MANIFEST_PIN = {'bytes': 108193, 'sha256': '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'}
START = time.monotonic()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check():
    if time.monotonic() - START >= 60:
        raise TimeoutError('Source-only work limit')


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def read(path, cap):
    assert path.is_absolute() and path.resolve(strict=True) == path
    with path.open('rb') as f:
        a = os.fstat(f.fileno())
        assert stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    assert token(a) == token(b) and len(raw) == a.st_size
    return raw


def write(path, raw):
    check()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    assert path.parent.resolve(strict=True) == path.parent
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert read(path, len(raw)) == raw


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
    signal.alarm(70)
    assert not ROOT.exists() and ROOT.parent.resolve(strict=True) == ROOT.parent
    archive = read(ARCHIVE, 4 << 20)
    assert pin(archive) == ARCHIVE_PIN
    payloads = {}
    parsed = []
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        entries = z.infolist()
        names = [x.filename for x in entries]
        assert len(names) == len(set(names)) == 505 and z.testzip() is None
        total = 0
        for entry in entries:
            check()
            rel = Path(entry.filename)
            assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix() == entry.filename
            assert not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16)
            assert 0 <= entry.file_size <= 16 << 20
            total += entry.file_size
            assert total <= 16 << 20
            payloads[entry.filename] = z.read(entry.filename)
        assert total == 7941431
        mf_raw = payloads['SOURCE_MANIFEST.json']
        assert pin(mf_raw) == MANIFEST_PIN
        mf = json.loads(mf_raw)
        assert len(mf['files']) == 504
        assert set(names) == set(mf['files']) | {'SOURCE_MANIFEST.json'}
        for name, raw in payloads.items():
            if name in mf['files']:
                assert pin(raw) == mf['files'][name]
            if name.endswith('.py'):
                tree = ast.parse(raw, filename=name)
                compile(tree, name, 'exec', dont_inherit=True)
                parsed.append(name)
        assert len(parsed) == 251
    ROOT.mkdir(mode=0o700)
    source = ROOT / 'source_package'
    source.mkdir(mode=0o700)
    for name, raw in payloads.items():
        write(source / name, raw)
    assert {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()} == set(payloads)
    result = {'schema': 'ndu.encoder-GC.source-only-install.v1', 'passed': True,
        'archive': {'path': str(ARCHIVE), **ARCHIVE_PIN},
        'source_root': str(source), 'source_manifest': MANIFEST_PIN,
        'source_members': 505, 'payload_members': 504, 'source_bytes': 7941431,
        'ast_only': len(parsed), 'candidate_imports': 0, 'candidate_calls': 0,
        'native_calls': 0, 'model_calls': 0, 'target_body_reads': 0,
        'binding_or_execution_authorization_created': False,
        'elapsed_seconds': time.monotonic() - START}
    write(ROOT / 'SOURCE_INSTALL.original.json', json_bytes(result))
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
