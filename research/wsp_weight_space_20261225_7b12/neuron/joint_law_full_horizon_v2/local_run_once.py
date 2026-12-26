"""One original frozen launcher dispatch; no scientific code import here."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
REQUEST = 'wsp25-7b12-joint-law-full-horizon-v2'
PINS = {
    'SOURCE.py': 'aaff7c9da768b12eed7ca395f7ca4ce78ac3a1ad6465100459f230835d391e2a',
    'JOINT_LAW_INPUTS.private.zip': '3db1bd7be3dfc7dd41e1d2789fab5212101562aa694d449f3c426351f1d9cb9c',
    'SOURCE_FREEZE.json': 'ceca28d45a2902141bdf1067678e46b1284fccff70a4317baa88012d658d4018',
    'ROOT_FINAL_READONLY_REVIEW.json': '8842ba496ebb4af8b221ee7c7b2b9ea6ab7f83023a518266d80a6c4ddc17ae07',
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write(path, raw):
    with path.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    syncdir(path.parent)

def save(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2)+'\n').encode())

def main():
    os.umask(0o077)
    for name, expected in PINS.items():
        assert sha(ROOT/name) == expected
    readiness = json.loads((ROOT/'RESOURCE_READINESS_SUMMARY.json').read_bytes())
    assert readiness['terminal'] and len(readiness['evaluations']) == 2
    assert all(not c['ready'] for e in readiness['evaluations'] for c in e['candidates'])
    assert shutil.disk_usage(ROOT).free >= 64*1024**2
    run = ROOT/'run_local_v2'
    run.mkdir(mode=0o700)
    syncdir(ROOT)
    for name in ('inputs', 'work'):
        (run/name).mkdir(mode=0o700)
    syncdir(run)
    write(run/'SOURCE.py', (ROOT/'SOURCE.py').read_bytes())
    write(run/'inputs/JOINT_LAW_INPUTS.private.zip', (ROOT/'JOINT_LAW_INPUTS.private.zip').read_bytes())
    command = [sys.executable, '-B', str(run/'SOURCE.py')]
    intent = {
        'schema':'joint-law-full-horizon-local-launch-v2', 'request_id':REQUEST,
        'backend':'LOCAL_FALLBACK_AFTER_FRESH_FORMAL_COLAB_KAGGLE_REJECTION',
        'at_utc':datetime.now(timezone.utc).isoformat(), 'frozen_pins':PINS,
        'readiness_receipt_sha256':sha(ROOT/'RESOURCE_READINESS_SUMMARY.json'),
        'supervisor_source_sha256':sha(Path(__file__)),
        'scientific_attempt_for_this_revision':1,
        'science_CPU_soft_hard':[180,190], 'science_alarm_seconds':225,
        'source_parent_child_timeout':240, 'outer_transport_supervision_seconds':300,
        'argv':command, 'cwd':str(run/'work'), 'same_identity_science_retry':False,
    }
    save(run/'RUN_INTENT.json', intent)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu, wall = time.process_time(), time.perf_counter()
    error = None
    with (run/'launcher.stdout.txt').open('xb') as stdout, (run/'launcher.stderr.txt').open('xb') as stderr:
        child = subprocess.Popen(command, cwd=run/'work', stdout=stdout, stderr=stderr,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            code = child.wait(timeout=300)
        except subprocess.TimeoutExpired:
            error = 'OUTER_TIMEOUT_CHILD_GROUP_TERMINATION'
            os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
        finally:
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    dispatch_path = run/'work/DISPATCH.json'
    dispatch = json.loads(dispatch_path.read_bytes()) if dispatch_path.exists() else {}
    result = {
        'request_id':REQUEST, 'child_returncode':code, 'outer_error':error,
        'whole_tree_CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        'whole_tree_wall_seconds':time.perf_counter()-wall,
        'supervisor_CPU_seconds_preterminal':time.process_time()-cpu,
        'finished_at_utc':datetime.now(timezone.utc).isoformat(),
        'scientific_completed':code==0 and dispatch.get('scientific_completed') is True,
        'DISPATCH_sha256':sha(dispatch_path) if dispatch_path.exists() else None,
        'automatic_retry':False,
    }
    save(run/'EXECUTION_RECEIPT.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result['scientific_completed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
