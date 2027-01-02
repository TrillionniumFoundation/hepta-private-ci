"""Bound the reviewed single execution and retain all original streams."""
from pathlib import Path
import datetime, hashlib, json, os, signal, subprocess, sys, time

ROOT = Path(__file__).resolve().parent
FREEZE_SHA = '5faed7424ffab374ce81d79defda08e87b5fc44c30e43e9d4d8f130d91a8f4c3'
assert hashlib.sha256((ROOT / 'FREEZE.json').read_bytes()).hexdigest() == FREEZE_SHA
assert not (ROOT / 'execution01').exists(), 'scientific execution already started; do not retry'
OUT = ROOT / 'launcher01'
OUT.mkdir(exist_ok=False)
cmd = [sys.executable, '-B', str(ROOT / 'run_rounding_bridge.py'), '--freeze-sha256', FREEZE_SHA]
receipt = {'schema': 'signed-output-rounding-external-launch.v1', 'command': cmd,
           'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
           'outer_child_wall_limit_seconds': 90, 'new_session': True, 'automatic_retry': False,
           'scientific_result_present': False, 'timed_out': False, 'error': None}
(OUT / 'STARTED.json').write_text(json.dumps(receipt, indent=2) + '\n')
started = time.perf_counter()
proc = None
try:
    with (OUT / 'stdout.bin').open('xb') as stdout, (OUT / 'stderr.bin').open('xb') as stderr:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
        receipt['pid'] = proc.pid
        try:
            receipt['exit_code'] = proc.wait(timeout=90)
        except subprocess.TimeoutExpired:
            receipt['timed_out'] = True
            os.killpg(proc.pid, signal.SIGKILL)
            receipt['exit_code'] = proc.wait(timeout=10)
except BaseException as error:
    receipt['error'] = type(error).__name__ + ': ' + str(error)
    if proc is not None and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        receipt['exit_code'] = proc.wait(timeout=10)
    raise
finally:
    receipt['elapsed_seconds'] = time.perf_counter() - started
    receipt['ended_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    receipt['streams'] = {}
    for name in ['stdout.bin', 'stderr.bin']:
        path = OUT / name
        if path.exists():
            raw = path.read_bytes()
            receipt['streams'][name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    path = ROOT / 'execution01' / 'RESULT.json'
    receipt['scientific_result_present'] = path.is_file()
    if path.is_file():
        raw = path.read_bytes()
        receipt['result_identity'] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        receipt['scientific_passed'] = json.loads(raw)['passed']
    receipt['pass'] = receipt.get('exit_code') == 0 and not receipt['timed_out'] and receipt.get('scientific_passed') is True
    (OUT / 'RESULT.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
sys.exit(0 if receipt['pass'] else 1)
