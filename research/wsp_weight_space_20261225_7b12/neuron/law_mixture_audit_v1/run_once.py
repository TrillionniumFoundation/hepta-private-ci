"""Durable single-attempt supervisor for the frozen saved-PMF scalar audit."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, value):
    with path.open('xb') as stream:
        stream.write((json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def main():
    root = Path(__file__).resolve().parent
    raw = (root / 'SOURCE_FREEZE.json').read_bytes(); freeze = json.loads(raw)
    for name, expected in freeze['files'].items():
        if pin((root / name).read_bytes()) != expected: raise ValueError('source/input changed before dispatch')
    intent = {'request_id': 'wsp25-7b12-root-law-mixture-audit-v1', 'freeze': pin(raw),
              'automatic_retries': 0, 'child_CPU_soft_hard_seconds': [20, 24],
              'child_wall_seconds': 30, 'outer_wall_seconds': 40, 'scientific_dispatch_bound': [0, 1],
              'new_model_DP_gradient_world_native_calls': [0] * 5}
    put(root / 'RUN_INTENT.json', intent)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start, wall = time.process_time(), time.monotonic()
    result = {'scientific_completed': False, 'subprocess_attempts': 1, 'automatic_retries': 0,
              'intent': pin((root / 'RUN_INTENT.json').read_bytes())}
    with (root / 'stdout.log').open('xb') as out, (root / 'stderr.log').open('xb') as err:
        child = subprocess.Popen([sys.executable, '-B', str(root / 'driver.py')], cwd=root, stdout=out, stderr=err)
        put(root / 'PROCESS_STARTED.json', {'pid': child.pid, 'request_id': intent['request_id']})
        try: result['returncode'] = child.wait(timeout=40)
        except subprocess.TimeoutExpired:
            result['outer_timeout'] = True; child.kill(); result['returncode'] = child.wait()
        out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result['child_CPU_seconds'] = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    result['outer_CPU_seconds'] = time.process_time() - start
    result['wall_seconds'] = time.monotonic() - wall
    result['artifacts'] = {}
    for name in ['run/RESULT.json', 'run/SUMMARY.json', 'run/QUALIFICATION.json', 'run/CERTIFICATE.private.json', 'stdout.log', 'stderr.log']:
        path = root / name
        result['artifacts'][name] = pin(path.read_bytes()) if path.is_file() else None
    try:
        report = json.loads((root / 'run/RESULT.json').read_text())
        summary = json.loads((root / 'run/SUMMARY.json').read_text())
        certificate = pin((root / 'run/CERTIFICATE.private.json').read_bytes())
        valid = (summary == report and report['completed'] is True and report['active_work_bounds'] == {} and
                 report['saved_PMFS_decoded'] == 6 and report['original_endpoint_metric_hash_checks'] == 24 and
                 report['tail_crosschecks_completed'] == report['expected_tail_crosschecks'] and
                 report['completed_relative_comparisons'] == 4 and report['completed_common_threshold_checks'] == 6 and
                 certificate == report['exact_certificate'])
        result['scientific_completed'] = result['returncode'] == 0 and valid
    except BaseException as error: result['collection_failure_type'] = type(error).__name__
    put(root / 'EXECUTION_RECEIPT.json', result)
    print(json.dumps({key: result[key] for key in ['scientific_completed', 'returncode', 'child_CPU_seconds', 'wall_seconds']}, sort_keys=True))


if __name__ == '__main__': main()
