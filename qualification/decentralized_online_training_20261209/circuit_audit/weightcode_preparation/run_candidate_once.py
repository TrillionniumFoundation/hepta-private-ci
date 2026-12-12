"""One authorized candidate attempt; external resource telemetry only."""
from pathlib import Path
import hashlib, json, os, resource, signal, subprocess, sys, time

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/weightcode-scan-reproduction-0910')
PREP = ROOT / 'candidate-prep-v1'
OUT = ROOT / 'candidate_v1_once_001'
CGROUP = Path('/sys/fs/cgroup') / Path('/proc/self/cgroup').read_text().strip().split(':', 2)[2].lstrip('/')
EXPECTED = {
    'run_candidate.py': '05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478',
    'REPLAY_INPUT_PINS.json': '24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5',
    'centroid_floor_no_diagnostics.py': 'c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8',
}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_new(name, value):
    with (PREP / name).open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')

def resources():
    return {name: (CGROUP / name).read_text().strip() for name in (
        'cpu.max', 'cpu.stat', 'memory.max', 'memory.current', 'memory.peak', 'memory.events', 'pids.current')}

def cpu_delta(before, after):
    def parse(value):
        return {k: int(v) for k, v in (row.split() for row in value['cpu.stat'].splitlines())}
    a, b = parse(before), parse(after)
    return {key.replace('_usec', '_seconds'): (b[key] - a[key]) / 1e6
            for key in ('usage_usec', 'user_usec', 'system_usec')}

outer_start = time.monotonic_ns()
for name, expected in EXPECTED.items():
    assert digest(PREP / name) == expected, name
assert not OUT.exists(), 'Scientific candidate output already exists: automatic retry prohibited'
preflight = json.loads((ROOT / 'candidate_v1_preflight_001/CANDIDATE_RESULT.json').read_text())
assert preflight['preflight_complete'] and not preflight['execute_requested']
assert preflight['run_update_calls'] == 0 and preflight['test_readout_calls'] == 0
command = json.loads((PREP / 'PROPOSED_CANDIDATE_COMMAND.json').read_text())
argv = command['argv']
assert argv[0] == str(ROOT / 'venv/bin/python')
assert argv[2] == str(PREP / 'run_candidate.py') and argv[-1] == '--execute'
assert argv[argv.index('--out') + 1] == str(OUT)
assert command['cwd'] == str(ROOT) and command['required_outer_timeout_seconds'] == 1200
for name, expected in command['environment'].items():
    assert os.environ.get(name) == expected, name
before = resources()
assert before['cpu.max'] == '400000 100000' and before['memory.max'] == '8589934592'
assert os.getpriority(os.PRIO_PROCESS, 0) == 10
plan = {
    'schema': 'weightcode-candidate-external-telemetry-v1', 'argv': argv, 'cwd': str(ROOT),
    'outer_runner_sha256': digest(Path(__file__)), 'verified_files': EXPECTED,
    'command_sha256': digest(PREP / 'PROPOSED_CANDIDATE_COMMAND.json'),
    'preflight_result_sha256': digest(ROOT / 'candidate_v1_preflight_001/CANDIDATE_RESULT.json'),
    'resources_before': before, 'cgroup': str(CGROUP), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
    'thread_environment': command['environment'], 'load_average_before': os.getloadavg(),
    'program_wall_s': 300.0, 'outer_timeout_s': 1200,
    'authorized_scientific_attempts': 1, 'automatic_retry': False, 'llm_calls': 0,
    'authorization': 'Root explicit single candidate execution after independent source review',
    'cli_wall_comparable_to_original': False,
    'rusage_scope': 'RUSAGE_CHILDREN observed separately; not assumed to cover all descendants',
}
write_new('CANDIDATE_OUTER_EXECUTION_PLAN.json', plan)
write_new('CANDIDATE_SCIENTIFIC_ATTEMPT.json', {'attempt': 1, 'unix_ns': time.time_ns(), 'argv': argv, 'automatic_retry': False})
before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
start = time.monotonic_ns()
process = None
exit_code = None
exception = None

def interrupted(signum, frame):
    raise RuntimeError('Outer runner received signal ' + str(signum))

signal.signal(signal.SIGTERM, interrupted)
try:
    with (PREP / 'CANDIDATE.stdout').open('xb') as stdout, (PREP / 'CANDIDATE.stderr').open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=ROOT, stdout=stdout, stderr=stderr)
        print(json.dumps({'status': 'candidate_attempt_started', 'pid': process.pid}), flush=True)
        exit_code = process.wait()
except BaseException as error:
    exception = repr(error)
    if process is not None:
        exit_code = process.poll()
finally:
    end = time.monotonic_ns()
    after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = resources()
    receipt = {
        'schema': 'weightcode-candidate-external-execution-receipt-v1',
        'exit': exit_code, 'exception': exception,
        'real_launcher_wall_ns': end - start, 'real_outer_wall_ns': end - outer_start,
        'rusage_child_user_seconds': after_cpu.ru_utime - before_cpu.ru_utime,
        'rusage_child_system_seconds': after_cpu.ru_stime - before_cpu.ru_stime,
        'rusage_child_cpu_seconds': after_cpu.ru_utime + after_cpu.ru_stime - before_cpu.ru_utime - before_cpu.ru_stime,
        'rusage_children_maxrss_kib': after_cpu.ru_maxrss,
        'cgroup_cpu_delta': cpu_delta(before, after),
        'resources_after': after, 'load_average_after': os.getloadavg(),
        'stdout_sha256': digest(PREP / 'CANDIDATE.stdout'), 'stderr_sha256': digest(PREP / 'CANDIDATE.stderr'),
        'scientific_attempts': 1, 'automatic_retry': False, 'llm_calls': 0,
        'cli_wall_comparable_to_original': False,
        'time_note': 'External monotonic wall and full cgroup CPU; RUSAGE_CHILDREN is separate and may omit descendants.',
    }
    write_new('CANDIDATE_OUTER_EXECUTION_RECEIPT.json', receipt)
    print(json.dumps(receipt), flush=True)
if exit_code != 0 or exception:
    raise SystemExit(1)
result = json.loads((OUT / 'CANDIDATE_RESULT.json').read_text())
assert result['execution_complete'] and result['run_update_calls'] == 1
assert result['all_child_tensor_bytes_equal_actual_original'] and result['expected_child_and_257_changes_verified']
assert result['same_inputs_except_program'] and result['test_readout_calls'] == 0 and not result['post_guard_failures']
print(json.dumps({'status': 'candidate_same_child_verified', 'result': str(OUT / 'CANDIDATE_RESULT.json'),
                  'result_sha256': digest(OUT / 'CANDIDATE_RESULT.json'), 'timing': result['timing_comparison']}), flush=True)
