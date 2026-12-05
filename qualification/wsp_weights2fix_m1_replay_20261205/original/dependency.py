"""Install one pinned public wheel into this experiment's isolated path; no pip or venv mutation."""
from pathlib import Path, PurePosixPath
import base64
import csv
import hashlib
import io
import json
import os
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import urllib.request
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


class StopBudget(BaseException):
    pass


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    raw_plan = (root / 'DEPENDENCY_PLAN.json').read_bytes()
    assert len(sys.argv) == 2 and sha(raw_plan) == sys.argv[1]
    plan = json.loads(raw_plan)
    raw_source = Path(__file__).read_bytes()
    assert sha(raw_source) == plan['source_sha256']
    output = root / 'dependency'
    output.mkdir(mode=0o700, exist_ok=False)
    start = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(StopBudget('wall')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(StopBudget('CPU')))
    signal.setitimer(signal.ITIMER_REAL, plan['wall_seconds'])
    resource.setrlimit(resource.RLIMIT_CPU, (plan['cpu_seconds'], plan['cpu_seconds'] + 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    result = {'status': 'RUNNING', 'plan_sha256': sha(raw_plan), 'new_model_calls': 0,
              'existing_venv_modified': False, 'dependency_resolution': False, 'torch_installed': False,
              'network_requests': 0, 'wheel_bytes_downloaded': 0, 'files': []}

    def save():
        with (output / 'RESULT.json').open('wb') as handle:
            handle.write(enc(result)); handle.flush(); os.fsync(handle.fileno())

    try:
        for pin in plan['inputs']:
            raw = Path(pin['path']).read_bytes()
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
        capture = json.loads(Path(plan['inputs'][0]['path']).read_bytes())
        assert capture['status'] == 'PASS_PUBLIC_DATA_AND_AUTHOR_BYTES_CAPTURED'
        mem = {line.split(':')[0]: int(line.split()[1]) * 1024
               for line in Path('/proc/meminfo').read_text().splitlines()}
        psi = Path('/proc/pressure/memory').read_text()
        full = next(line for line in psi.splitlines() if line.startswith('full '))
        full10 = float(dict(part.split('=') for part in full.split()[1:])['avg10'])
        free = shutil.disk_usage(root).free
        result['admission'] = {'memory_available_bytes': mem['MemAvailable'], 'disk_free_bytes': free,
                               'full_psi_avg10': full10, 'memory_psi': psi}
        assert mem['MemAvailable'] >= plan['minimum_available_memory_bytes']
        assert free >= plan['minimum_free_disk_bytes'] and full10 <= plan['maximum_full_psi_avg10']
        used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        assert used + plan['wheel']['compressed_bytes'] + plan['wheel']['uncompressed_bytes'] + 4 * 1024**2 <= plan['total_retained_cap_bytes']
        wheel = plan['wheel']
        destination = output / wheel['filename']
        digest = hashlib.sha256()
        request = urllib.request.Request(wheel['url'], headers={'User-Agent': 'Hepta-public-research-replay'})
        result['network_requests'] += 1
        with urllib.request.urlopen(request, timeout=30) as response, destination.open('xb') as handle:
            assert response.status == 200
            result['response_headers'] = {k.lower(): v for k, v in response.headers.items()
                if k.lower() in ('content-length', 'last-modified', 'etag', 'content-type')}
            assert int(response.headers['Content-Length']) == wheel['compressed_bytes']
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                result['wheel_bytes_downloaded'] += len(chunk)
                assert result['wheel_bytes_downloaded'] <= wheel['compressed_bytes']
                digest.update(chunk); handle.write(chunk)
            handle.flush(); os.fsync(handle.fileno())
        assert result['wheel_bytes_downloaded'] == wheel['compressed_bytes'] and digest.hexdigest() == wheel['sha256']
        result['wheel_sha256'] = digest.hexdigest()
        target = root / 'dependencies'
        target.mkdir(mode=0o700, exist_ok=False)
        allowed = {'cv2', 'opencv_python_headless.libs', 'opencv_python_headless-5.1.0.95.dist-info'}
        with zipfile.ZipFile(destination) as archive:
            infos = archive.infolist()
            assert len(infos) == wheel['members'] and len({x.filename for x in infos}) == len(infos)
            assert sum(x.file_size for x in infos) == wheel['uncompressed_bytes']
            record_name = 'opencv_python_headless-5.1.0.95.dist-info/RECORD'
            record = list(csv.reader(io.StringIO(archive.read(record_name).decode('utf-8'))))
            records = {row[0]: row[1:] for row in record}
            assert len(records) == len(record)
            for info in infos:
                path = PurePosixPath(info.filename)
                assert not path.is_absolute() and '..' not in path.parts and path.parts[0] in allowed
                mode = info.external_attr >> 16
                assert stat.S_IFMT(mode) in (0, stat.S_IFDIR, stat.S_IFREG)
                if info.is_dir():
                    continue
                assert info.filename in records
                target_path = target / path
                target_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                digest = hashlib.sha256(); size = 0
                with archive.open(info) as source, target_path.open('xb') as handle:
                    while True:
                        chunk = source.read(65536)
                        if not chunk:
                            break
                        digest.update(chunk); size += len(chunk); handle.write(chunk)
                    handle.flush(); os.fsync(handle.fileno())
                assert size == info.file_size
                recorded_hash, recorded_size = records[info.filename]
                if info.filename == record_name:
                    assert recorded_hash == recorded_size == ''
                else:
                    assert recorded_hash == 'sha256=' + base64.urlsafe_b64encode(digest.digest()).decode().rstrip('=')
                    assert int(recorded_size) == size
                result['files'].append({'path': str(target_path.relative_to(root)), 'bytes': size,
                                        'sha256': digest.hexdigest()})
        sys.path.insert(0, str(target))
        import cv2
        import numpy as np
        cv2.setNumThreads(1)
        assert cv2.__version__ == plan['expected_cv2_version'] and np.__version__ == plan['expected_numpy_version']
        assert Path(cv2.__file__).is_relative_to(target)
        result['environment'] = {'python': sys.version, 'executable': sys.executable,
                                  'opencv_version': cv2.__version__, 'numpy_version': np.__version__,
                                  'cv2_file': cv2.__file__, 'numpy_file': np.__file__,
                                  'opencv_build_info_sha256': sha(cv2.getBuildInformation().encode()),
                                  'opencv_threads': cv2.getNumThreads()}
        (output / 'opencv_build_information.txt').write_text(cv2.getBuildInformation())
        for item in result['files']:
            assert sha((root / item['path']).read_bytes()) == item['sha256']
        for pin in plan['inputs']:
            assert sha(Path(pin['path']).read_bytes()) == pin['sha256']
        assert (root / 'DEPENDENCY_PLAN.json').read_bytes() == raw_plan
        assert Path(__file__).read_bytes() == raw_source
        result.update(status='PASS_ISOLATED_PUBLIC_OPENCV', inputs_unchanged=True,
                      dependency_hashes_rechecked=True, model_imports=0)
    except BaseException as error:
        result.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result['wall_seconds'] = time.monotonic() - start
        result['retained_bytes_before_result'] = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        save()
        assert sum(p.stat().st_size for p in root.rglob('*') if p.is_file()) <= plan['total_retained_cap_bytes']
        print(json.dumps({key: result.get(key) for key in ('status', 'error', 'wall_seconds', 'environment',
            'wheel_sha256', 'wheel_bytes_downloaded', 'retained_bytes_before_result', 'new_model_calls')}, sort_keys=True), flush=True)
    return 0 if result['status'].startswith('PASS_') else 1


if __name__ == '__main__':
    raise SystemExit(main())
