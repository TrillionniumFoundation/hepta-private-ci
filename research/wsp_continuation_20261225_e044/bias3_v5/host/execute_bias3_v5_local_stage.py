"""Run an unchanged frozen v5 entry with explicitly enforced local CPU60 caps."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import time

parser = argparse.ArgumentParser()
parser.add_argument('--packet', type=Path, required=True)
args = parser.parse_args()
packet = args.packet.resolve()
request = json.loads((packet / 'REQUEST.json').read_text())
phase = request['phase']
assert phase in ('programs', 'select', 'materialize', 'evaluate')
assert not (Path.cwd() / 'LOCAL_STAGE_COMPLETE.json').exists()
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
os.environ['HEPTA_PRIVATE_INPUT_ROOT'] = str(packet)
for name, limit in [('RLIMIT_CPU', (45, 46)), ('RLIMIT_AS', (1 << 30, 1 << 30)),
                    ('RLIMIT_FSIZE', (4 << 20, 4 << 20)), ('RLIMIT_CORE', (0, 0)),
                    ('RLIMIT_NOFILE', (64, 64))]:
    resource.setrlimit(getattr(resource, name), limit)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.nice(max(0, 15 - os.getpriority(os.PRIO_PROCESS, 0)))
signal.setitimer(signal.ITIMER_REAL, 60.0)
limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in
          ('RLIMIT_CPU', 'RLIMIT_AS', 'RLIMIT_FSIZE', 'RLIMIT_CORE', 'RLIMIT_NOFILE')}
entry = packet / 'cloud_entry.py'
identity = {'bytes': entry.stat().st_size, 'sha256': hashlib.sha256(entry.read_bytes()).hexdigest()}
receipt = {'schema': 'hepta-bias3-v5-local-stage-receipt-v1', 'phase': phase,
           'provider': 'local_explicit_fallback', 'source_entry': identity,
           'limits': limits, 'wall_timer_seconds': 60.0,
           'affinity': sorted(os.sched_getaffinity(0)),
           'nice': os.getpriority(os.PRIO_PROCESS, 0),
           'cloud_scientific_execution': False}
print(json.dumps(receipt), flush=True)
started, cpu = time.monotonic(), time.process_time()
runpy.run_path(str(entry), run_name='__main__')
signal.setitimer(signal.ITIMER_REAL, 0.0)
receipt.update(completed=True, CPU_seconds=time.process_time() - cpu,
               wall_seconds=time.monotonic() - started,
               peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
with (Path.cwd() / 'LOCAL_STAGE_COMPLETE.json').open('x') as stream:
    json.dump(receipt, stream, indent=2)
    stream.write('\n')
print(json.dumps(receipt), flush=True)
