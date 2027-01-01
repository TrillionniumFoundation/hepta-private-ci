"""Bound one fixed CPU run and preserve complete process costs and raw streams."""
from pathlib import Path
import datetime
import hashlib
import json
import resource
import subprocess
import sys
import time

root = Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1')
source = root / 'run_public_scan_bp_cpu.py'
assert hashlib.sha256(source.read_bytes()).hexdigest() == 'dcc0c60cc596aa65987a9305ffa5cacfeb862026cd047ac0420c07ae023f3dda'
command = ['/home/agent/.cache/wsp-scan-bp-venv-a467/bin/python', '-u', str(source)]
started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
started = time.monotonic()
timed_out = False
with (root / 'stdout_cpu.log').open('xb') as stdout, (root / 'stderr_cpu.log').open('xb') as stderr:
    process = subprocess.Popen(command, cwd=root, stdout=stdout, stderr=stderr)
    try:
        returncode = process.wait(timeout=910)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.terminate()
        try:
            returncode = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            returncode = process.wait()
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
result = {'command': command, 'cwd': str(root), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
          'started_utc': started_utc, 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'returncode': returncode, 'wall_seconds': time.monotonic() - started, 'outer_timed_out': timed_out,
          'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
          'max_rss_kib': usage.ru_maxrss, 'all_streams_preserved': True}
with (root / 'PROCESS_RECEIPT.json').open('xb') as output:
    output.write((json.dumps(result, indent=2, sort_keys=True) + '\n').encode())
print(json.dumps(result), flush=True)
sys.exit(0 if returncode == 0 else 1)
