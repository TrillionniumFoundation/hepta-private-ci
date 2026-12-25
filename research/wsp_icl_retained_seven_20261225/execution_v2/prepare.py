"""Task-local pinned public inputs and dependencies; bounded single GPU science."""
import hashlib
from email.utils import parsedate_to_datetime
import urllib.error
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
WORK = Path.cwd()
START = time.monotonic()
START_CPU = time.process_time()
RECORD = {'schema': 'hepta-icl-public-preparation-v1', 'completed': False, 'science_submissions': 0,
          'downloaded': [], 'download_attempts': [], 'private_Hepta_inputs': False}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(name, value):
    (WORK / name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def fetch_once(item, base, attempt):
    assert 0 <= item['bytes'] < (1 << 30)
    relative = Path(item['path'])
    assert not relative.is_absolute() and '..' not in relative.parts
    target = base / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + '.part.' + str(attempt))
    sh, gh, total = hashlib.sha256(), hashlib.sha1(b'blob ' + str(item['bytes']).encode() + b'\0'), 0
    req = urllib.request.Request(item['url'], headers={'User-Agent': 'Hepta-WSP-research/1.0'})
    remaining = 150 - (time.monotonic() - START)
    assert remaining > 0, 'PREPARATION_DOWNLOAD_DEADLINE'
    with urllib.request.urlopen(req, timeout=min(30, remaining)) as response, temporary.open('xb') as output:
        while block := response.read(1 << 20):
            assert time.monotonic() - START <= 150, 'PREPARATION_DOWNLOAD_DEADLINE'
            total += len(block)
            if total > item['bytes']:
                raise ValueError('PINNED_DOWNLOAD_SIZE_EXCEEDED')
            output.write(block)
            sh.update(block)
            gh.update(block)
    assert total == item['bytes'], item['path']
    if 'sha256' in item:
        assert sh.hexdigest() == item['sha256'], item['path']
    if 'git_blob' in item:
        assert gh.hexdigest() == item['git_blob'], item['path']
    os.replace(temporary, target)
    return {'path': item['path'], 'bytes': total, 'sha256': sh.hexdigest(), 'git_blob': gh.hexdigest()}



def fetch(item, base):
    relative = Path(item['path'])
    assert not relative.is_absolute() and '..' not in relative.parts
    for attempt in range(1, 4):
        receipt = {'path': item['path'], 'attempt': attempt, 'status': 'dispatched'}
        RECORD['download_attempts'].append(receipt)
        dump('PREPARATION.json', RECORD)
        try:
            result = fetch_once(item, base, attempt)
            receipt.update(status='verified', bytes=result['bytes'], sha256=result['sha256'])
            return result
        except urllib.error.HTTPError as exc:
            receipt.update(status='http_error', status_code=exc.code)
            if exc.code not in (429, 502, 503, 504) or attempt == 3:
                raise
            delay = float(2 ** (attempt - 1))
            header = exc.headers.get('Retry-After') if exc.headers else None
            if header:
                try:
                    requested = float(header)
                except ValueError:
                    requested = parsedate_to_datetime(header).timestamp() - time.time()
                assert math.isfinite(requested), 'INVALID_RETRY_AFTER'
                delay = max(delay, requested)
            receipt['required_backoff_seconds'] = delay
            # An unavailable transport is not a reason to overrun the frozen compute contract.
            if not 0 <= delay <= 30 or time.monotonic() - START + delay >= 150:
                raise RuntimeError('TRANSPORT_RETRY_AFTER_EXCEEDS_FROZEN_BUDGET') from exc
            dump('PREPARATION.json', RECORD)
            time.sleep(delay)
        except BaseException as exc:
            receipt.update(status='nonretryable_error', error_type=type(exc).__name__)
            raise
        finally:
            temporary = base / (item['path'] + '.part.' + str(attempt))
            if temporary.is_file():
                receipt['retained_incomplete_download_bytes'] = temporary.stat().st_size
            dump('PREPARATION.json', RECORD)
    raise AssertionError('UNREACHABLE_DOWNLOAD_RETRY_STATE')

def main():
    assert sys.version_info[:2] == (3, 13), 'FROZEN_PYTHON313_WHEELS'
    protocol = json.loads((ROOT / 'PROTOCOL.json').read_text())
    pins = json.loads((ROOT / 'INPUT_PINS.json').read_text())
    wheels = json.loads((ROOT / 'WHEELS.json').read_text())
    assert sha((ROOT / 'WHEELS.json').read_bytes()) == protocol['wheels_sha256']
    assert sha((ROOT / 'INPUT_PINS.json').read_bytes()) == protocol['input_pins_sha256']
    assert sha((ROOT / 'driver.py').read_bytes()) == protocol['driver_sha256']
    for key in ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
        os.environ[key] = '1'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    import torch
    RECORD['base_environment'] = {'python': sys.version, 'numpy': importlib.metadata.version('numpy'),
        'torch': torch.__version__, 'CUDA_version': torch.version.cuda,
        'CUDA_available': torch.cuda.is_available()}
    if torch.cuda.is_available():
        RECORD['base_environment']['accelerator'] = torch.cuda.get_device_name(0)
    dump('PREPARATION.json', RECORD)
    assert torch.cuda.is_available() and 'T4' in torch.cuda.get_device_name(0), 'FROZEN_GPU_CONTRACT_REQUIRES_T4'
    dependency_files = [{'path': 'wheels/' + x['filename'], 'url': x['url'],
                         'bytes': x['size'], 'sha256': x['sha256']} for x in wheels]
    failures = []
    for item in dependency_files + pins['files']:
        try:
            RECORD['downloaded'].append(fetch(item, ROOT))
        except BaseException as exc:
            failures.append({'path': item['path'], 'error_type': type(exc).__name__, 'error': str(exc)})
        dump('INPUT_DOWNLOAD_RECEIPT.json', RECORD['downloaded'])
        RECORD['download_failures'] = failures
        dump('PREPARATION.json', RECORD)
    assert not failures, 'PINNED_DOWNLOAD_FAILED'
    dump('INPUT_DOWNLOAD_RECEIPT.json', RECORD['downloaded'])
    dep = ROOT / 'dependencies'
    dep.mkdir(exist_ok=False)
    before = time.monotonic()
    with (WORK / 'DEPENDENCY_INSTALL.log').open('w') as log:
        install = subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps',
            '--disable-pip-version-check', '--target', str(dep),
            *[str(ROOT / 'wheels' / x['filename']) for x in wheels]],
            stdout=log, stderr=subprocess.STDOUT,
            timeout=max(1, min(100, protocol['preparation_wall_limit_seconds'] - (time.monotonic() - START))),
            check=False)
    assert install.returncode == 0, 'PINNED_DEPENDENCY_INSTALL_FAILED'
    sys.path.insert(0, str(dep))
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.utils import canonicalize_name
    expected = {canonicalize_name(x['package']): x['version'] for x in wheels}
    expected['numpy'] = importlib.metadata.version('numpy')
    closure = []
    for item in wheels:
        dist = importlib.metadata.distribution(item['package'])
        assert dist.version == item['version'] and Path(dist.locate_file('')).resolve() == dep.resolve()
        for text in dist.requires or []:
            requirement = Requirement(text)
            if requirement.marker is not None and not requirement.marker.evaluate({'extra': ''}):
                continue
            name = canonicalize_name(requirement.name)
            assert name in expected and requirement.specifier.contains(expected[name], prereleases=True), (item['package'], text)
            closure.append({'package': item['package'], 'requires': text, 'version': expected[name]})
    RECORD['dependency_closure'] = closure
    RECORD['dependency_install_wall_seconds'] = time.monotonic() - before
    RECORD['preparation_wall_seconds'] = time.monotonic() - START
    assert RECORD['preparation_wall_seconds'] <= protocol['preparation_wall_limit_seconds'], 'PREPARATION_BUDGET_EXHAUSTED'
    dump('PREPARATION.json', RECORD)
    env = dict(os.environ)
    env['PYTHONPATH'] = str(dep)
    deadline = min(protocol['science_wall_limit_seconds'], 560 - (time.monotonic() - START))
    assert deadline > 0
    RECORD['science_submissions'] += 1
    RECORD['science_wall_limit_at_launch_seconds'] = deadline
    dump('PREPARATION.json', RECORD)
    with (WORK / 'SCIENCE_STDOUT.log').open('w') as output, (WORK / 'SCIENCE_STDERR.log').open('w') as error:
        process = subprocess.Popen([sys.executable, str(ROOT / 'driver.py'), str(ROOT)],
                                   cwd=WORK, env=env, stdout=output, stderr=error, start_new_session=True)
        try:
            RECORD['science_exit_code'] = process.wait(timeout=deadline)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            RECORD['science_timed_out'] = True
            RECORD['science_exit_code'] = process.returncode
    summary = json.loads((WORK / 'SUMMARY.json').read_text()) if (WORK / 'SUMMARY.json').exists() else {}
    RECORD['completed'] = RECORD.get('science_exit_code') == 0 and summary.get('completed') is True
    RECORD['science_summary'] = summary


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        RECORD.update(error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
    finally:
        RECORD['total_wall_seconds'] = time.monotonic() - START
        RECORD['preparation_process_CPU_seconds'] = time.process_time() - START_CPU
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        RECORD['all_child_CPU_seconds'] = children.ru_utime + children.ru_stime
        RECORD['preparation_peak_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        dump('PREPARATION.json', RECORD)
        summary = {'schema': 'hepta-icl-public-job-v1', 'completed': RECORD['completed'],
                   'science_submissions': RECORD['science_submissions'],
                   'total_wall_seconds': RECORD['total_wall_seconds'],
                   'preparation_sha256': sha((WORK / 'PREPARATION.json').read_bytes())}
        for key in ['error_type', 'error', 'science_exit_code', 'science_timed_out', 'science_summary']:
            if key in RECORD:
                summary[key] = RECORD[key]
        dump('JOB_SUMMARY.json', summary)
        with zipfile.ZipFile(WORK / 'ICL_EVIDENCE.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
            for name in ['PREPARATION.json', 'INPUT_DOWNLOAD_RECEIPT.json', 'DEPENDENCY_INSTALL.log',
                         'SCIENCE_STDOUT.log', 'SCIENCE_STDERR.log', 'RESULT.json', 'PARTIAL_RESULT.json',
                         'GENERATIONS.json', 'FORWARD_COUNTER.json', 'SUMMARY.json', 'JOB_SUMMARY.json']:
                if (WORK / name).is_file():
                    archive.write(WORK / name, name)
        print(json.dumps(summary), flush=True)
