"""Frozen private-input launcher. Placeholders are bound before dispatch."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import zipfile

REQUEST_ID = 'wsp25-7b12-known-law-hard-budget-upper-v1'
ARCHIVE_SHA256 = '1fe17738b7800b0934ae58b4d6af21f11b3f3e16c6d6eb41b547d4d27db711cd'
ARCHIVE_BYTES = 1036704
MANIFEST_SHA256 = '93c0d030abba35574659e77c3c82897c8c031e65220c7866b00dbf1c5ab69153'
ARTIFACTS = ['ETA_PART%02d.json' % i for i in range(16)] + [
    'DUALS.private.bin', 'QUALIFICATION.json', 'RESULT.json', 'SUMMARY.json']


def sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def write(path, document, exclusive=False):
    raw = (json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if len(raw) > 262144: raise ValueError('LAUNCHER_METADATA_SIZE')
    if exclusive:
        with path.open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
    else:
        pending = path.with_name(path.name+'.launcher-pending')
        with pending.open('wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(pending, path)
    sync(path.parent)


def limit_signal(number, frame):
    raise TimeoutError('LAUNCHER_FROZEN_LIMIT_%d' % number)


def unpack(root):
    source = root.parent / 'inputs' / 'LP_INPUTS.private.zip'
    info = source.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != ARCHIVE_BYTES:
        raise ValueError('PRIVATE_INPUT_FILE_CONTRACT')
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA256: raise ValueError('PRIVATE_ARCHIVE_PIN')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if len({x.filename for x in members}) != len(members): raise ValueError('DUPLICATE_ZIP_MEMBER')
        meta_raw = archive.read('MANIFEST.json')
        if len(meta_raw) > 65536 or hashlib.sha256(meta_raw).hexdigest() != MANIFEST_SHA256:
            raise ValueError('MANIFEST_PIN')
        manifest = json.loads(meta_raw)
        expected = manifest['files']
        if len(expected) != 27 or set(expected)|{'MANIFEST.json'} != {x.filename for x in members}:
            raise ValueError('EXACT_ARCHIVE_MEMBER_SET')
        if sum(x.file_size for x in members) > 4*1024**2: raise ValueError('EXTRACTION_TOTAL_LIMIT')
        target = root / 'private_inputs'
        target.mkdir(mode=0o700, exist_ok=False)
        for folder in ('code', 'inputs'): (target/folder).mkdir(mode=0o700)
        for name in sorted(expected):
            path = Path(name)
            if len(path.parts) != 2 or path.parts[0] not in ('code', 'inputs') or '..' in path.parts:
                raise ValueError('ARCHIVE_PATH')
            entry = archive.getinfo(name)
            if entry.file_size > 4*1024**2 or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('MEMBER_KIND_OR_SIZE')
            body = archive.read(name); pin = expected[name]
            if len(body) != pin['bytes'] or hashlib.sha256(body).hexdigest() != pin['sha256']:
                raise ValueError('ARCHIVE_MEMBER_PIN')
            output = target/path
            fd = os.open(output, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(body);stream.flush();os.fsync(stream.fileno())
        for folder in ('code', 'inputs'): sync(target/folder)
        sync(target);sync(root)
    return target


def main():
    root = Path.cwd()
    began_cpu, began_wall = time.process_time(), time.perf_counter()
    identity = {'request_id': REQUEST_ID, 'private_archive_sha256': ARCHIVE_SHA256,
                'manifest_sha256': MANIFEST_SHA256}
    initial = {'schema': 'hepta-known-law-budget-launcher-v1', 'identity': identity,
               'completed': False, 'phase': 'PREPARATION_INTENT',
               'scientific_driver_entries_interval': [0, 1], 'solver_calls_interval': [0, 276],
               'new_Actor_or_DP_or_worlds_or_gradients': 0}
    write(root/'RUN_INTENT.json', initial, exclusive=True)
    write(root/'SUMMARY.json', initial)
    write(root/'RESULT.json', initial)
    driver_entered = False
    try:
        if sys.flags.optimize != 0 or sys.platform != 'linux': raise ValueError('PYTHON_ENVIRONMENT')
        if shutil.disk_usage(root).free < 64*1024**2: raise ValueError('DISK_RESERVE_64_MIB')
        resource.setrlimit(resource.RLIMIT_CPU, (540, 550))
        resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            os.environ[name] = '1'
        signal.signal(signal.SIGXCPU, limit_signal)
        signal.signal(signal.SIGALRM, limit_signal)
        signal.alarm(570)
        target = unpack(root)
        protocol = json.loads((target/'code/PROTOCOL.json').read_bytes())
        if protocol['request_id'] != REQUEST_ID: raise ValueError('REQUEST_IDENTITY')
        references = json.loads((target/'code/INPUT_PINS.json').read_bytes())
        sys.path.insert(0, str(target/'code'))
        import driver
        driver_entered = True
        result = driver.run(root, target/'inputs', protocol, references, identity)
        print(json.dumps({'completed': result['completed'], 'counts': result.get('counts'),
                          'phase': result.get('phase')}, sort_keys=True), flush=True)
        return 0 if result['completed'] else 1
    except BaseException as error:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.alarm(0)
        try:
            failure = json.loads((root/'SUMMARY.json').read_bytes())
        except BaseException:
            failure = dict(initial)
        failure.update(completed=False,
                       launcher_failure={'type': type(error).__name__, 'message': str(error)[:1024]},
                       scientific_driver_entries_interval=[1, 1] if driver_entered else [0, 0],
                       launcher_window_CPU_seconds=time.process_time()-began_cpu,
                       launcher_window_wall_seconds=time.perf_counter()-began_wall)
        if not driver_entered: failure['solver_calls_interval'] = [0, 0]
        for name in ARTIFACTS:
            path = root/name
            if not path.exists():
                if name == 'DUALS.private.bin':
                    with path.open('xb') as stream:
                        stream.write(b'HPTKDU1\0');stream.flush();os.fsync(stream.fileno())
                    sync(root)
                else:
                    write(path, {'completed': False, 'missing_scientific_artifact': True,
                                 'identity': identity})
        write(root/'RESULT.json', failure)
        write(root/'SUMMARY.json', failure)
        print(json.dumps({'completed': False, 'launcher_failure': failure['launcher_failure']},
                         sort_keys=True), flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
