"""A single finite-census process, with a hard 900-second subprocess deadline."""
if not __debug__:
    raise RuntimeError('Optimized Python may remove assertion guards; census supervisor refuses execution')
from pathlib import Path
import argparse, hashlib, json, os, resource, signal, subprocess, sys, time

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-scan-reproduction-0910')
PREP = ROOT / 'census-prep-v1'
CENSUS_SHA = '69a3101dac49a8f4d519b3b262ef4fe14605f46e4a7471e88e3c190684aa5963'
CHILD_FILE_SHA = 'e6f51e95bc8f9171e4574bd833520f57a86e0d7b764c35088957c98788bf221c'

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write_new(name, data):
    with (PREP / name).open('x') as f:
        json.dump(data, f, indent=2, allow_nan=False); f.write('\n'); f.flush(); os.fsync(f.fileno())
def resources(cgroup):
    return {n: (cgroup / n).read_text().strip() for n in (
        'cpu.max', 'cpu.stat', 'memory.max', 'memory.current', 'memory.peak', 'memory.events')}
def cpu_delta(before, after):
    def p(raw): return {k: int(v) for k, v in (row.split() for row in raw['cpu.stat'].splitlines())}
    a, b = p(before), p(after)
    return {key.replace('_usec', '_seconds'): (b[key] - a[key]) / 1e6 for key in ('usage_usec', 'user_usec', 'system_usec')}

args = argparse.ArgumentParser()
args.add_argument('--expected-self-sha256', required=True)
args.add_argument('--expected-command-sha256', required=True)
args = args.parse_args()
began = time.monotonic_ns()
supervisor_raw = Path(__file__).read_bytes()
command_raw = (PREP / 'CENSUS_CHILD_COMMAND.json').read_bytes()
assert hashlib.sha256(supervisor_raw).hexdigest() == args.expected_self_sha256
assert hashlib.sha256(command_raw).hexdigest() == args.expected_command_sha256
command = json.loads(command_raw)
assert sha(PREP / 'census.py') == CENSUS_SHA
assert sha(ROOT / 'candidate_v1_once_001/CANDIDATE_CHILD.npz') == CHILD_FILE_SHA
argv = command['argv']
assert argv[0] == str(ROOT / 'venv/bin/python') and argv[2] == str(PREP / 'census.py')
assert argv[-1] == '--execute' and argv[argv.index('--expected-self-sha256') + 1] == CENSUS_SHA
out = Path(argv[argv.index('--out') + 1])
assert out == ROOT / 'census_v1_once_001' and not out.exists(), 'No repeat/overwrite of census attempt'
sequence = json.loads((ROOT / 'interleaved_v1_once_001/RESULT.json').read_text())
assert sequence['complete'] and sequence['run_update_calls'] == 8, 'Previously authorized interleaved series must finish successfully first'
for name, value in command['environment'].items(): assert os.environ.get(name) == value, name
cgroup = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split(':', 2)[2].lstrip('/')
before = resources(cgroup)
assert before['cpu.max'] == '400000 100000' and before['memory.max'] == '8589934592'
assert os.getpriority(os.PRIO_PROCESS, 0) == 10
plan = {'schema': 'weightcode-census-supervisor-plan-v1', 'argv': argv, 'cwd': str(ROOT),
        'supervisor_sha256': args.expected_self_sha256, 'command_sha256': args.expected_command_sha256,
        'census_sha256': CENSUS_SHA, 'child_file_sha256': CHILD_FILE_SHA,
        'preceding_series_result_sha256': sha(ROOT / 'interleaved_v1_once_001/RESULT.json'),
        'cgroup': str(cgroup), 'resources_before': before, 'load_before': os.getloadavg(),
        'nice': 10, 'subprocess_hard_timeout_seconds': 900, 'h_job_timeout_seconds': 1200,
        'automatic_retry': False, 'attempts': 1}
write_new('CENSUS_SUPERVISOR_PLAN.json', plan)
write_new('CENSUS_SCIENTIFIC_ATTEMPT.json', {'unix_ns': time.time_ns(), 'attempt': 1, 'automatic_retry': False})
process = None; exit_code = None; exception = None; timed_out = False
r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
call_start = time.monotonic_ns()

def interrupted(signum, frame):
    raise RuntimeError('Supervisor received signal ' + str(signum))
signal.signal(signal.SIGTERM, interrupted)

try:
    with (PREP / 'CENSUS.stdout').open('xb') as stdout, (PREP / 'CENSUS.stderr').open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
        print(json.dumps({'status': 'finite_census_started', 'pid': process.pid, 'hard_timeout_s': 900}), flush=True)
        try:
            exit_code = process.wait(timeout=900)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait(timeout=30)
except BaseException as exc:
    exception = repr(exc)
    if process is not None and process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
        exit_code = process.wait(timeout=30)
finally:
    end = time.monotonic_ns(); r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = resources(cgroup)
    supervisor_unchanged = Path(__file__).read_bytes() == supervisor_raw
    command_unchanged = (PREP / 'CENSUS_CHILD_COMMAND.json').read_bytes() == command_raw
    if not supervisor_unchanged or not command_unchanged:
        exception = exception or 'Supervisor source or command bytes changed during the attempt'
    receipt = {'schema': 'weightcode-census-supervisor-result-v1', 'exit': exit_code, 'exception': exception,
               'subprocess_timed_out': timed_out, 'real_subprocess_wall_ns': end - call_start,
               'real_supervisor_wall_ns': end - began, 'cgroup_cpu_delta': cpu_delta(before, after),
               'rusage_children_user_seconds': r1.ru_utime - r0.ru_utime,
               'rusage_children_system_seconds': r1.ru_stime - r0.ru_stime,
               'resources_after': after, 'load_after': os.getloadavg(), 'automatic_retry': False,
               'supervisor_raw_unchanged': supervisor_unchanged, 'command_raw_unchanged': command_unchanged,
               'stdout_sha256': sha(PREP / 'CENSUS.stdout'), 'stderr_sha256': sha(PREP / 'CENSUS.stderr')}
    write_new('CENSUS_SUPERVISOR_RECEIPT.json', receipt)
    print(json.dumps(receipt), flush=True)
if exit_code != 0 or exception or timed_out: raise SystemExit(1)
result = json.loads((out / 'CENSUS_RESULT.json').read_text())
assert result['execution_complete'] and result['model_forward_calls_attempted'] == 82
assert result['training_calls'] == 0 and not result.get('post_guard_failures')
print(json.dumps({'status': 'finite_census_complete', 'result_path': str(out / 'CENSUS_RESULT.json'),
                  'result_sha256': sha(out / 'CENSUS_RESULT.json'), 'metrics': result['metrics']}), flush=True)
