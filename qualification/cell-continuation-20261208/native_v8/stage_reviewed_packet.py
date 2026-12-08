"""Create-only transport of the already independently reviewed V8 source packet."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zlib

PACKET = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/native-v8-702-source-packet-v2.json.zlib')
OUTPUT = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-v8-702-source-preparation-20261208-v2')
SOURCE = '702ab4c48c3891a45ad4c3fbbe121ca5ee322b8f'
PACKED_SHA = '7c97bc700b490e3ccff867ddeb9cb568bceb0604dde3bcb21ca80e6cb2343f4e'
RAW_SHA = 'f94611535360f310dbcc4f14a13ef7d85b7bdb2eb945b9399c1405c8c1b32d93'
SCRIPTS = {
    'phase_io.py': '8a9299468d4e47504caa9c5b075ac4d32710928b243e4510c60a5bcc01d37667',
    'source_bazel.py': '1133015435f6d7a11efe72e019f9503780e1dde61cae6fd89646396423c7d83e',
    'catalog.py': 'a05af52fa0c08a290b970bbc2ea542bfe7cc60933abc710fabba0faaa1f7d0f7',
    'run_gate.py': '2d8c2ad8996b06bb511d0e43122a85deaa8dbe4e5d33d4fd8dfc7ef5fdfdfd14',
    'postfix.py': '15215c4fa7d4f5a4db621c0ac61457b2f8121a2c2000e2aae34d8b4fbb79aaa5',
}


def identity(fd):
    s = os.fstat(fd)
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        assert f.write(raw) == len(raw)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes() == raw


def main():
    started = time.perf_counter_ns()
    assert not os.path.lexists(OUTPUT) and OUTPUT.parent.is_dir()
    with os.fdopen(os.open(PACKET, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as f:
        before = identity(f.fileno())
        assert stat.S_ISREG(before[2]) and before[3] == 1028480
        packed = f.read(1028481)
        assert identity(f.fileno()) == before and len(packed) == 1028480
    assert hashlib.sha256(packed).hexdigest() == PACKED_SHA
    raw = zlib.decompress(packed)
    assert len(raw) == 4711274 and hashlib.sha256(raw).hexdigest() == RAW_SHA
    packet = json.loads(raw)
    assert packet['source_commit'] == SOURCE and packet['source_tree'] == 'c60303e2923159716fd41c3870f04e7dd949cc17'
    assert len(packet['files']) == 230 and sum(r['bytes'] for r in packet['files']) == 3423685
    assert {r['path']: r['sha256'] for r in packet['phase_scripts']} == SCRIPTS
    scripts = []
    for row in packet['phase_scripts']:
        body = base64.b64decode(row['data_base64'], validate=True)
        assert len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == SCRIPTS[row['path']]
        scripts.append((row['path'], body))
    OUTPUT.mkdir(mode=0o700)
    save(OUTPUT / 'source.json.zlib', packed)
    for name, body in scripts:
        save(OUTPUT / name, body)
    receipt = {'schema': 'hepta.actual-reviewed-native-v8-packet-stage.v1', 'directory': str(OUTPUT),
               'source_commit': SOURCE, 'packet_bytes': len(packed), 'packet_sha256': PACKED_SHA,
               'source_bytes': 3423685, 'source_files': 230, 'phase_scripts': SCRIPTS,
               'actual_stage_elapsed_nanos': time.perf_counter_ns() - started,
               'source_tree_mutated': False, 'old_binary_mutated': False, 'native_tests': 0,
               'model_calls': 0, 'training': 0, 'independent_science_n': 0, 'automatic_retry': False}
    encoded = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
    save(OUTPUT / 'STAGE-RETURN.json', encoded)
    fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(encoded.decode(), end='', flush=True)


if __name__ == '__main__':
    main()
