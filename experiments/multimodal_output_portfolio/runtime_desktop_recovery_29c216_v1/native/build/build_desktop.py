"""Create-only, offline build of the existing frozen numeric worker source."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-numeric-desktop-build-29c21622-v1')
START = time.monotonic()
EXPECTED_ZIP = 'fa80fd2d1a806b39a57565e2063d635a74f7ed43436c3cf6977d1e20c0425583'


def pin(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': h.hexdigest()}


def write(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('Build wall bound')))
    signal.alarm(210)
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))
    packet_raw = sys.stdin.buffer.read((1 << 20) + 1)
    assert len(packet_raw) <= 1 << 20
    packet = json.loads(packet_raw)
    archive = base64.b64decode(packet['archive_base64'], validate=True)
    assert len(archive) == 98283 and hashlib.sha256(archive).hexdigest() == EXPECTED_ZIP
    assert len(packet['files']) == 42
    assert not ROOT.exists()
    assert ROOT.parent.is_dir() and shutil.disk_usage(ROOT.parent).free >= 2 << 30
    ROOT.mkdir(mode=0o700)
    with (ROOT / 'SOURCE_PACKET.original.json').open('xb') as f:
        f.write(packet_raw)
    with (ROOT / 'BUILD_SEED.original.zip').open('xb') as f:
        f.write(archive)
    source = ROOT / 'build_seed'
    source.mkdir()
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert len(z.namelist()) == len(set(z.namelist())) == 42
        assert set(z.namelist()) == set(packet['files']) and z.testzip() is None
        for info in z.infolist():
            name = info.filename
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            kind = (info.external_attr >> 16) & 0o170000
            assert not info.is_dir() and kind in (0, stat.S_IFREG)
            raw = z.read(name)
            expected = packet['files'][name]
            assert len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256']
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as f:
                f.write(raw)
    paths = ['/home/qian-qi/.cargo/bin/cargo', '/usr/bin/cargo']
    cargo = next((p for p in paths if Path(p).is_file()), None)
    result = {'schema': 'ndu.original-numeric-worker.desktop-build.v1',
              'source_archive_sha256': EXPECTED_ZIP, 'source_files': 42,
              'math_model_target_calls': 0, 'network_allowed': False,
              'old_binary_identity_claimed': False, 'passed': False,
              'cargo': cargo, 'created_root': str(ROOT)}
    if cargo is None:
        result['failure'] = 'No existing Cargo at the two inspected executable paths'
        write(ROOT / 'RESULT.original.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
        return 2
    env = os.environ.copy()
    for key in ('RUSTFLAGS', 'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'CARGO_ENCODED_RUSTFLAGS'):
        env.pop(key, None)
    env['CARGO_NET_OFFLINE'] = 'true'
    cargo_dir = str(Path(cargo).parent)
    env['PATH'] = cargo_dir + os.pathsep + env.get('PATH', '/usr/bin:/bin')
    for label, command in (
        ('cargo_version', [cargo, '--version', '--verbose']),
        ('rustc_version', [str(Path(cargo).with_name('rustc')), '--version', '--verbose'])):
        with (ROOT / (label + '.stdout.original')).open('xb') as stdout, (ROOT / (label + '.stderr.original')).open('xb') as stderr:
            completed = subprocess.run(command, cwd=source, env=env, stdout=stdout, stderr=stderr,
                                       timeout=10, check=False)
        result[label] = {'exit_code': completed.returncode,
                         'stdout': pin(ROOT / (label + '.stdout.original')),
                         'stderr': pin(ROOT / (label + '.stderr.original'))}
        if completed.returncode:
            result['failure'] = label
            write(ROOT / 'RESULT.original.json', result)
            print(json.dumps(result, sort_keys=True), flush=True)
            return 2
    command = [cargo, 'build', '--release', '--locked', '--offline', '--bin',
               'ndu-finite-law-numeric', '--target-dir', str(ROOT / 'target')]
    write(ROOT / 'BUILD_REQUEST.original.json', {'argv': command, 'cwd': str(source),
          'timeout_seconds': 180, 'network': False, 'tests_executed': False})
    with (ROOT / 'build.stdout.original').open('xb') as stdout, (ROOT / 'build.stderr.original').open('xb') as stderr:
        completed = subprocess.run(command, cwd=source, env=env, stdout=stdout, stderr=stderr,
                                   timeout=180, check=False)
    result['build'] = {'exit_code': completed.returncode,
                      'stdout': pin(ROOT / 'build.stdout.original'),
                      'stderr': pin(ROOT / 'build.stderr.original')}
    for name, expected in packet['files'].items():
        actual = pin(source / name)
        assert actual['bytes'] == expected['bytes'] and actual['sha256'] == expected['sha256']
    binary = ROOT / 'target/release/ndu-finite-law-numeric'
    if completed.returncode == 0 and binary.is_file():
        result['binary'] = pin(binary)
        with binary.open('rb') as f:
            header = f.read(64)
        assert header[:4] == b'\x7fELF' and header[4:6] == bytes((2, 1))
        result['elf64_little_endian'] = True
        result['passed'] = True
    result['wall_seconds'] = time.monotonic() - START
    result['functional_numeric_verification_pending'] = True
    write(ROOT / 'RESULT.original.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
