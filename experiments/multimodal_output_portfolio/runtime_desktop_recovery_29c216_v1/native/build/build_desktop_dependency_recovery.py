"""Fetch only locked dependencies, then build the unchanged numeric worker offline."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import time
import zipfile

BASE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-numeric-desktop-build-29c21622-v1')
OUT = BASE / 'dependency_recovery_v1'
SOURCE = BASE / 'build_seed'
START = time.monotonic()


def pin(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': h.hexdigest()}


def save(name, obj):
    with (OUT / name).open('x') as f:
        json.dump(obj, f, sort_keys=True, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def check_source(packet):
    result = {}
    assert len(packet['files']) == 42
    for name, expected in packet['files'].items():
        p = SOURCE / name
        assert p.is_file() and not p.is_symlink()
        actual = pin(p)
        assert actual['bytes'] == expected['bytes']
        assert actual['sha256'] == expected['sha256']
        result[name] = actual
    return result


def command(label, argv, env, timeout):
    save(label + '.request.json', {'argv': argv, 'cwd': str(SOURCE), 'timeout_seconds': timeout})
    with (OUT / (label + '.stdout.original')).open('xb') as stdout, (OUT / (label + '.stderr.original')).open('xb') as stderr:
        r = subprocess.run(argv, cwd=SOURCE, env=env, timeout=timeout,
                           stdout=stdout, stderr=stderr, check=False)
    return {'exit_code': r.returncode,
            'stdout': pin(OUT / (label + '.stdout.original')),
            'stderr': pin(OUT / (label + '.stderr.original'))}


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('Recovery wall bound')))
    signal.alarm(660)
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
    assert not OUT.exists() and BASE.is_dir()
    assert shutil.disk_usage(BASE).free >= 2 << 30
    packet = json.loads((BASE / 'SOURCE_PACKET.original.json').read_bytes())
    assert packet['source_commit'] == 'e584a13eac097739b6e08d1156dee29faae09161'
    archive = base64.b64decode(packet['archive_base64'], validate=True)
    assert hashlib.sha256(archive).hexdigest() == 'fa80fd2d1a806b39a57565e2063d635a74f7ed43436c3cf6977d1e20c0425583'
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert len(z.namelist()) == 42 and set(z.namelist()) == set(packet['files'])
        for name in z.namelist():
            raw = z.read(name)
            assert len(raw) == packet['files'][name]['bytes']
            assert hashlib.sha256(raw).hexdigest() == packet['files'][name]['sha256']
    prior = json.loads((BASE / 'RESULT.original.json').read_bytes())
    assert prior['build']['exit_code'] == 101 and prior['passed'] is False
    assert pin(BASE / 'build.stderr.original')['sha256'] == '1dcbf78fa1ff3b008837b70d1251d89232ba8de0eef8a669bf98308dff2969bd'
    before = check_source(packet)
    OUT.mkdir(mode=0o700)
    save('SOURCE_BEFORE.json', before)
    result = {'schema': 'ndu.numeric-worker.locked-dependency-recovery.v1',
              'passed': False, 'source_files': 42,
              'prior_offline_failure_preserved': True,
              'old_binary_identity_claimed': False,
              'math_model_target_calls': 0, 'functional_verification_pending': True,
              'dependency_versions_changed': False}
    env = os.environ.copy()
    for key in ('RUSTFLAGS', 'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'CARGO_ENCODED_RUSTFLAGS', 'CARGO_NET_OFFLINE'):
        env.pop(key, None)
    env['PATH'] = '/home/qian-qi/.cargo/bin:' + env.get('PATH', '/usr/bin:/bin')
    env['CARGO_NET_RETRY'] = '0'
    env['CARGO_HTTP_TIMEOUT'] = '30'
    cargo = '/home/qian-qi/.cargo/bin/cargo'
    result['fetch'] = command('fetch', [cargo, 'fetch', '--locked'], env, 240)
    if result['fetch']['exit_code'] == 0:
        env['CARGO_NET_OFFLINE'] = 'true'
        result['build'] = command('build', [cargo, 'build', '--release', '--locked', '--offline',
                                 '--bin', 'ndu-finite-law-numeric', '--target-dir', str(BASE / 'target')], env, 360)
        binary = BASE / 'target/release/ndu-finite-law-numeric'
        if result['build']['exit_code'] == 0:
            assert binary.is_file() and not binary.is_symlink()
            with binary.open('rb') as f:
                header = f.read(64)
            assert header[:6] == b'\x7fELF\x02\x01'
            result['binary'] = pin(binary)
            result['elf64_little_endian'] = True
            result['passed'] = True
    after = check_source(packet)
    assert after == before
    save('SOURCE_AFTER.json', after)
    result['wall_seconds'] = time.monotonic() - START
    save('RESULT.original.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
