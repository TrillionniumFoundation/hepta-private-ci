"""Run two unmodified upstream ALTER fixture entry points once, with fixed bounds."""
import contextlib
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'official_toy_once'
PROTOCOL = ROOT / 'TOY_PROTOCOL_FROZEN.json'
UPSTREAM = ROOT / 'upstream'
CPU0, WALL0 = time.process_time(), time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
os.nice(15)
affinity_before = sorted(os.sched_getaffinity(0))
os.sched_setaffinity(0, {affinity_before[0]})
signal.alarm(15)
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    if os.environ.get(key) != '1':
        raise RuntimeError('THREAD_ENV:' + key)
sys.dont_write_bytecode = True
OUT.mkdir(mode=0o700)
(OUT / 'tmp').mkdir(mode=0o700)
os.environ['TMPDIR'] = str(OUT / 'tmp')
protocol_bytes = PROTOCOL.read_bytes()
protocol = json.loads(protocol_bytes)
for row in protocol['inputs']:
    path = ROOT / row['path']
    if path.is_symlink():
        raise RuntimeError('SYMLINK')
    raw = path.read_bytes()
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise RuntimeError('INPUT_CHANGED:' + row['path'])

def write(name, data):
    raw = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if len(raw) > 32768:
        raise RuntimeError('OUTPUT_CAP')
    with (OUT / name).open('xb') as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())

write('START.json', dict(event=protocol['event'], protocol_sha256=hashlib.sha256(protocol_bytes).hexdigest(),
                         pid=os.getpid(), affinity_before=affinity_before,
                         affinity_used=sorted(os.sched_getaffinity(0)), nice=os.getpriority(os.PRIO_PROCESS,0)))

def audit(event, args):
    if event in ('socket.__new__', 'socket.connect', 'subprocess.Popen', 'os.system',
                 'os.posix_spawn', 'os.fork', 'os.forkpty'):
        raise RuntimeError('FORBIDDEN_EFFECT:' + event)
    if event == 'open':
        target, mode, flags = args
        writing = ((isinstance(mode, str) and any(c in mode for c in 'wax+')) or
                   (isinstance(flags,int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)))
        if writing and not isinstance(target,int):
            p = Path(os.fsdecode(target)).resolve()
            if not p.is_relative_to(OUT):
                raise RuntimeError('WRITE_OUTSIDE_OUTPUT')

sys.addaudithook(audit)

class Capture(io.StringIO):
    def write(self, text):
        if len(self.getvalue()) + len(text) > 32768:
            raise RuntimeError('CAPTURE_CAP')
        return super().write(text)

phases = []
try:
    for entry in protocol['entrypoints']:
        c0, w0 = time.process_time(), time.monotonic()
        output, error = Capture(), Capture()
        code = 0
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            try:
                runpy.run_path(str(UPSTREAM / entry), run_name='__main__')
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code,int) else (0 if exc.code is None else 1)
        text = output.getvalue()
        row = dict(entrypoint=entry, exit_code=code, stdout=text, stderr=error.getvalue(),
                   cpu_seconds=time.process_time()-c0, wall_seconds=time.monotonic()-w0)
        phases.append(row)
        marker = protocol['required_marker'][entry]
        if code != 0 or marker not in text:
            raise RuntimeError('UPSTREAM_FAILED:' + entry)
    result = dict(status='PASS', phases=phases, event=protocol['event'],
                  python=sys.version, executable=sys.executable,
                  numpy=importlib.metadata.version('numpy'), scipy=importlib.metadata.version('scipy'),
                  real_model_forwards=0, learned_checkpoint_reads=0, gradient_training_steps=0,
                  robot_rollouts=0, cloud_submissions=0,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  cpu_seconds_before_result=time.process_time()-CPU0,
                  wall_seconds_before_result=time.monotonic()-WALL0)
    write('RESULT.json', result)
    files = [p for p in OUT.rglob('*') if p.is_file()]
    result['files_after_fsync'] = len(files)
    result['bytes_after_fsync'] = sum(p.stat().st_size for p in files)
    result['cpu_seconds_after_fsync'] = time.process_time()-CPU0
    result['wall_seconds_after_fsync'] = time.monotonic()-WALL0
    if result['bytes_after_fsync'] > 131072:
        raise RuntimeError('TOTAL_OUTPUT_CAP')
    print(json.dumps(result, sort_keys=True, allow_nan=False))
except BaseException as exc:
    write('FAILED.json', dict(status='FAILED', error_type=type(exc).__name__, error=str(exc), phases=phases,
                              cpu_seconds=time.process_time()-CPU0, wall_seconds=time.monotonic()-WALL0))
    raise
