"""Stage SHA-bound source/input packet and compile a read-only exact-core reader."""
import base64
import gzip
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

TASK = pathlib.Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    expected = json.load(sys.stdin)
    packet_bytes = (TASK / 'source-packet.json.gz').read_bytes()
    assert sha(packet_bytes) == expected['packet_sha256']
    packet = json.loads(gzip.decompress(packet_bytes))
    os.umask(0o077)
    assert TASK.is_dir()
    stage = TASK / 'reader-stage'
    stage.mkdir(mode=0o700, exist_ok=False)
    for name, entry in packet['files'].items():
        path = pathlib.PurePosixPath(name)
        assert not path.is_absolute() and '..' not in path.parts
        raw = entry['text'].encode() if 'text' in entry else base64.b64decode(entry['base64'])
        assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256']
        p = stage / name
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        p.write_bytes(raw)
    (stage / 'PACKET_MANIFEST.json').write_text(json.dumps({
        k: {a: b for a, b in v.items() if a not in ('base64', 'text')} for k, v in packet['files'].items()
    }, indent=2, sort_keys=True) + '\n')
    available = int(next(s.split()[1] for s in pathlib.Path('/proc/meminfo').read_text().splitlines()
                         if s.startswith('MemAvailable:'))) * 1024
    assert available >= 1024 * 1024 * 1024, f'less than 1 GiB available: {available}'
    compiler = subprocess.run(['/home/qian-qi/.cargo/bin/rustc', '+1.95.0', '-vV'],
        check=True, capture_output=True, text=True).stdout
    env = os.environ.copy()
    env['CARGO_BUILD_JOBS'] = '1'
    env['TMPDIR'] = str(stage / 'tmp')
    pathlib.Path(env['TMPDIR']).mkdir(mode=0o700)
    start = time.perf_counter()
    cargo = ['/home/qian-qi/.cargo/bin/cargo', '+1.95.0']
    lock = subprocess.run(cargo + ['generate-lockfile', '--offline'], cwd=stage / 'reader',
        env=env, capture_output=True, timeout=60)
    (stage / 'lock.stdout').write_bytes(lock.stdout)
    (stage / 'lock.stderr').write_bytes(lock.stderr)
    lock.check_returncode()
    build = subprocess.run(cargo + ['build', '--release', '--locked', '--offline', '-j', '1'],
        cwd=stage / 'reader', env=env, capture_output=True, timeout=240)
    (stage / 'build.stdout').write_bytes(build.stdout)
    (stage / 'build.stderr').write_bytes(build.stderr)
    result = {'schema':'hepta.fit53-b49-native-reader-build.v1',
        'compiler':compiler, 'exit_code':build.returncode,
        'elapsed_seconds':time.perf_counter() - start,
        'available_memory_before_bytes':available,
        'model_evaluations':0, 'original_ci_runtime_unchanged':True,
        'cargo_lock_sha256':sha((stage / 'reader/Cargo.lock').read_bytes()),
        'source_identity_sha256':sha((stage / 'reader/src/SOURCE_IDENTITY.json').read_bytes()),
        'packet_manifest_sha256':sha((stage / 'PACKET_MANIFEST.json').read_bytes())}
    if build.returncode == 0:
        binary = stage / 'reader/target/release/fit53-b49-native-reader'
        result['binary_sha256'] = sha(binary.read_bytes())
        result['binary_bytes'] = binary.stat().st_size
        result['binary_path'] = str(binary)
    (stage / 'BUILD_RESULT.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2, sort_keys=True))
    build.check_returncode()

if __name__ == '__main__':
    main()
