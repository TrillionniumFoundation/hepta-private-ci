"""One non-scientific limit-inheritance probe, never opens a model or graph."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

started = time.monotonic()
root = Path('/home/qq/.local/state/hepta-compute/wsp-20a6-strict-resource-probe-v1')
root.mkdir(exist_ok=False)
cpu0 = resource.getrusage(resource.RUSAGE_CHILDREN)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, raw):
    with (root/name).open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert (root/name).read_bytes() == raw


assert not Path('/proc/self/task/{}/children'.format(os.getpid())).read_text().strip()
assert os.path.realpath(sys.executable) == '/usr/bin/python3.14'
assert hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest() == '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
assert sys.version == '3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]'
volume = os.statvfs(root)
assert volume.f_bavail * volume.f_frsize >= 2 * 1024**3
reserve = hashlib.shake_256(b'hepta.strict.resource-probe.reserve.v1').digest(1024**2)
save('receipt.reserve', reserve)
assert (root/'receipt.reserve').stat().st_blocks * 512 >= len(reserve)
assert signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL
resource.setrlimit(resource.RLIMIT_CPU, (22, 25))
resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
parent_limits = {'cpu': resource.getrlimit(resource.RLIMIT_CPU),
                 'as': resource.getrlimit(resource.RLIMIT_AS),
                 'core': resource.getrlimit(resource.RLIMIT_CORE)}
child_source = "import json,resource,sys; print(json.dumps({'cpu':resource.getrlimit(resource.RLIMIT_CPU),'as':resource.getrlimit(resource.RLIMIT_AS),'fsize':resource.getrlimit(resource.RLIMIT_FSIZE),'nofile':resource.getrlimit(resource.RLIMIT_NOFILE),'core':resource.getrlimit(resource.RLIMIT_CORE),'python':sys.version},sort_keys=True),flush=True)"


def preexec():
    resource.setrlimit(resource.RLIMIT_CPU, (25, 25))
    resource.setrlimit(resource.RLIMIT_AS, (768*1024*1024, 768*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024*1024, 16*1024*1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


proc = None
error = None
out = err = b''
launch = time.monotonic()
try:
    proc = subprocess.Popen([sys.executable, '-B', '-S', '-c', child_source],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True, close_fds=True, preexec_fn=preexec)
    out, err = proc.communicate(timeout=2)
except BaseException as exc:
    error = repr(exc)
    if proc is not None and proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
        try:
            out, err = proc.communicate(timeout=1)
        except subprocess.TimeoutExpired:
            pass
child_wall = time.monotonic() - launch
save('child.stdout', out)
save('child.stderr', err)
stdlib_path = Path(subprocess.__file__).resolve()
stdlib = stdlib_path.read_bytes()
save('subprocess.py', stdlib)
child = json.loads(out) if error is None else None
expected = {'cpu': [25, 25], 'as': [805306368, 805306368], 'fsize': [16777216, 16777216],
            'nofile': [64, 64], 'core': [0, 0], 'python': sys.version}
children = Path('/proc/self/task/{}/children'.format(os.getpid())).read_text().strip()
(root/'receipt.reserve').unlink()
own = resource.getrusage(resource.RUSAGE_SELF)
waited = resource.getrusage(resource.RUSAGE_CHILDREN)
cpu = own.ru_utime + own.ru_stime + waited.ru_utime + waited.ru_stime - cpu0.ru_utime - cpu0.ru_stime
wall = time.monotonic() - started
passed = error is None and proc is not None and proc.returncode == 0 and not err and child == expected and not children and cpu <= 1 and wall <= 5
result = {'schema': 'hepta.strict.resource-inheritance-probe.v1', 'status': 'PASS' if passed else 'FAIL',
          'error': error, 'parent_limits': parent_limits, 'child': child,
          'child_reaped': proc is not None and proc.returncode is not None,
          'exit_code': None if proc is None else proc.returncode, 'remaining_children': children,
          'whole_combined_cpu_seconds': cpu, 'main_wall_seconds': wall,
          'child_wall_seconds': child_wall, 'parent_cpu_acceptance_not_scientifically_changed': 20,
          'scope': 'One Python child reads its limits and exits; no native checkpoint binary/model/graph/reference is loaded. Main scientific protocol remains unexecuted after its original failed attempt.',
          'new_nn_dp_qr_calls': 0, 'new_model_or_graph_reads': 0,
          'subprocess_source': {'path': str(stdlib_path), **pin(stdlib)},
          'stdout': pin(out), 'stderr': pin(err),
          'measurement_scope': 'Whole owner plus waited child CPU and main-entry wall, reserve write/fsync/readback/release and full stdlib/output copies included; final small receipt serialization only excluded.'}
save('RESULT.json', (json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(result, sort_keys=True), flush=True)
sys.exit(0 if passed else 1)
