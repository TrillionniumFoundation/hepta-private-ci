"""One registered child; no retry or policy/model invocation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time


def dump(path, value):
    with path.open('x') as f:
        json.dump(value, f, sort_keys=True, indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    root = Path(__file__).resolve().parent
    freeze = (root/'SOURCE_FREEZE.json').read_bytes()
    assert len(sys.argv) == 2 and hashlib.sha256(freeze).hexdigest() == sys.argv[1]
    info = json.loads(freeze)
    for row in info['files']:
        raw = (root/row['file']).read_bytes()
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    for name, pin in json.loads((root/'INPUT_PINS.json').read_bytes())['files'].items():
        raw = (root/'inputs'/name).read_bytes()
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256']
    assert shutil.disk_usage(root).free >= 64*1024**2
    out = root/'run'
    out.mkdir()
    dump(out/'RUN_INTENT.json', {'schema': 'hepta-old-support-mix-intent-v1',
        'request_id': 'wsp25-7b12-old-support-mix-scalar-v1',
        'freeze_sha256': sys.argv[1], 'new_DP_LP_model_world': 0,
        'child_dispatches_interval': [0, 1], 'automatic_retry': False})
    result = {'schema': 'hepta-old-support-mix-execution-v1', 'completed': False,
              'child_dispatches': None, 'child_dispatches_interval': [0, 1]}
    affinity = min(os.sched_getaffinity(0))
    def limits():
        os.sched_setaffinity(0, {affinity})
        resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
        resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    start, before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        with (out/'stdout.log').open('xb') as stdout, (out/'stderr.log').open('xb') as stderr:
            child = subprocess.run([sys.executable, '-B', str(root/'driver.py'), str(out)],
                stdout=stdout, stderr=stderr, timeout=12, preexec_fn=limits, check=False)
        result.update(child_dispatches=1, child_dispatches_interval=[1, 1], returncode=child.returncode)
        a, b = (out/'RESULT.json').read_bytes(), (out/'SUMMARY.json').read_bytes()
        science = json.loads(a)
        result['completed'] = child.returncode == 0 and a == b and science['completed'] is True
        result['result'] = {'bytes': len(a), 'sha256': hashlib.sha256(a).hexdigest()}
    except subprocess.TimeoutExpired:
        result.update(child_dispatches=1, child_dispatches_interval=[1, 1], failure='WALL_TIMEOUT')
    except Exception as error:
        result['failure'] = type(error).__name__
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=time.monotonic()-start,
            child_CPU_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            child_max_RSS_KiB=after.ru_maxrss)
        dump(out/'EXECUTION_RECEIPT.json', result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
