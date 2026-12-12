"""Derive one finite final-prefix recovery. This builder performs no host I/O."""
from pathlib import Path
import ast
import hashlib
import json
import difflib

B = Path(__file__).parent
old = (B / 'resume_cpu_environment.py').read_bytes()
assert hashlib.sha256(old).hexdigest() == 'd2cd63e1bc0ccd6de2d1d2f3d308ae6b29b864c130ed4511b440f607a0584425'
s = old.decode()


def replace_once(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b, 1)


replace_once('"""Resume the fixed CPU wheel into a new copy; preserve first failure and prefix."""',
             '"""Finish the fixed CPU wheel in a new copy; preserve both prior failures/prefixes."""')
replace_once("ROOT = ENVROOT / 'resume-001'", "ROOT = ENVROOT / 'resume-002'")
replace_once("PARTIAL = ENVROOT / 'downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'",
             "PARTIAL = ENVROOT / 'resume-001/downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'")
replace_once('PARTIAL_BYTES = 148897792', 'PARTIAL_BYTES = 197344794')
replace_once("PARTIAL_SHA = '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b'",
             "PARTIAL_SHA = '8c9092d742945f5354b4816f451f3c3cc6925072ddc3597e9df67ec796a40156'")
replace_once("FIRST_FAILURE_SHA = '7daa1f0fa367c92b25fbcefe1a341cdd24aa7a48ad85b519df08c9fc7f6d4a14'",
             """FIRST_FAILURE_SHA = '7daa1f0fa367c92b25fbcefe1a341cdd24aa7a48ad85b519df08c9fc7f6d4a14'
PREVIOUS_FAILURE = ENVROOT / 'resume-001/PREPARATION_RESULT.json'
PREVIOUS_FAILURE_SHA = '29c1de917ab9b5c5e7742818d80b48524acc6f6dc984844f90c2711b0699a551'
INITIAL_PARTIAL = ENVROOT / 'downloads/torch-2.15.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl'
INITIAL_PARTIAL_BYTES = 148897792
INITIAL_PARTIAL_SHA = '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b'""")
replace_once('DEADLINE = time.monotonic() + 1770', 'DEADLINE = time.monotonic() + 870')
replace_once("'schema': 'weightcode-isolated-cpu-environment-recovery-v1'", "'schema': 'weightcode-isolated-cpu-environment-recovery-v2'")
assert s.count("'resume_cpu_environment.py'") == 2
s = s.replace("'resume_cpu_environment.py'", "'resume_cpu_environment_v2.py'")
replace_once('    assert received == TOTAL_BYTES - PARTIAL_BYTES and path.stat().st_size == TOTAL_BYTES',
             """    save('RANGE_DOWNLOAD_END.json', {'received_bytes': received, 'expected_remaining_bytes': TOTAL_BYTES - PARTIAL_BYTES,
         'assembled_bytes': path.stat().st_size, 'expected_total_bytes': TOTAL_BYTES,
         'wall_s': time.monotonic() - begin})
    assert received == TOTAL_BYTES - PARTIAL_BYTES and path.stat().st_size == TOTAL_BYTES, (
        f'Range body incomplete: received {received}/{TOTAL_BYTES - PARTIAL_BYTES}; '
        f'assembled {path.stat().st_size}/{TOTAL_BYTES}')""")
replace_once("    assert sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA, 'Original failure identity'",
             """    assert sha(ENVROOT / 'PREPARATION_RESULT.json') == FIRST_FAILURE_SHA, 'Original failure identity'
    assert sha(PREVIOUS_FAILURE) == PREVIOUS_FAILURE_SHA, 'Prior recovery failure identity'
    assert INITIAL_PARTIAL.stat().st_size == INITIAL_PARTIAL_BYTES and sha(INITIAL_PARTIAL) == INITIAL_PARTIAL_SHA, 'Initial partial identity'
    record['prior_recovery_failure_sha256'] = PREVIOUS_FAILURE_SHA
    record['initial_partial_bytes'] = INITIAL_PARTIAL_BYTES
    record['initial_partial_sha256'] = INITIAL_PARTIAL_SHA""")
replace_once("    if not record['original_failure_unchanged'] or not record['original_partial_unchanged']:",
             """    record['prior_recovery_failure_unchanged'] = sha(PREVIOUS_FAILURE) == PREVIOUS_FAILURE_SHA
    record['initial_partial_unchanged'] = INITIAL_PARTIAL.stat().st_size == INITIAL_PARTIAL_BYTES and sha(INITIAL_PARTIAL) == INITIAL_PARTIAL_SHA
    if not all(record[k] for k in ('original_failure_unchanged', 'original_partial_unchanged',
                                   'prior_recovery_failure_unchanged', 'initial_partial_unchanged')):""")
replace_once("        record['post_guard_failure'] = 'Original failed attempt or partial changed'",
             "        record['post_guard_failure'] = 'At least one original failure or preserved partial changed'")
ast.parse(s)
raw = s.encode()
source_sha = hashlib.sha256(raw).hexdigest()
path = B / 'resume_cpu_environment_v2.py'
with path.open('xb') as handle:
    handle.write(raw)
diff = ''.join(difflib.unified_diff(old.decode().splitlines(True), s.splitlines(True),
                                  fromfile='frozen-d2cd63-recovery-v1', tofile='recovery-v2'))
(B / 'RECOVERY_V2_SOURCE_DIFF.patch').write_text(diff)
cmd = {'schema': 'proposed-bounded-cpu-environment-recovery-v2', 'host': 'desktop',
       'argv': ['/usr/bin/python3', '-B',
                '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1/recovery-prep-v2/resume_cpu_environment_v2.py', source_sha],
       'cwd': '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1',
       'environment': {'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
       'timeout_seconds': 900, 'internal_deadline_seconds': 870, 'cpu_quota_percent': 100,
       'memory_max_bytes': 8589934592, 'nice': 10, 'source_sha256': source_sha, 'source_bytes': len(raw),
       'frozen_prefix_bytes': 197344794,
       'frozen_prefix_sha256': '8c9092d742945f5354b4816f451f3c3cc6925072ddc3597e9df67ec796a40156',
       'remaining_bytes': 12185696, 'total_wheel_bytes': 209530490,
       'required_full_sha256': '0955c7e3446326293f48af18fad67872fa31dee5a36a87690eb9e5be8b465be3',
       'preserved_original_failure_sha256': '7daa1f0fa367c92b25fbcefe1a341cdd24aa7a48ad85b519df08c9fc7f6d4a14',
       'preserved_prior_recovery_failure_sha256': '29c1de917ab9b5c5e7742818d80b48524acc6f6dc984844f90c2711b0699a551',
       'preserved_initial_partial_bytes': 148897792,
       'preserved_initial_partial_sha256': '8844977be95b683066f2e863d24e1ccb427f873c76fd8deace51a98d79e3a96b',
       'stdin_files': ['upstream_cpu_dependency_constraints.txt', 'CONSTRAINTS_SOURCE.json', 'resume_cpu_environment_v2.py'],
       'new_result': '/home/qian-qi/HeptaRuntimeTasks/weightcode-bp-environment-0910-v1/resume-002/PREPARATION_RESULT.json',
       'old_failures_and_both_partials_immutable': True, 'model_forward_calls': 0, 'backward_calls': 0,
       'optimizer_steps': 0, 'automatic_retry': False, 'execution_authorized': False, 'executed': False}
command_raw = (json.dumps(cmd, indent=2) + '\n').encode()
with (B / 'PROPOSED_RECOVERY_V2_COMMAND.json').open('xb') as handle:
    handle.write(command_raw)
payload = {}
for name in cmd['stdin_files']:
    data = (B / name).read_bytes()
    payload[name] = {'text': data.decode(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
with (B / 'RECOVERY_V2_EXECUTION_STDIN.json').open('x') as handle:
    json.dump(payload, handle, ensure_ascii=False)
print(json.dumps({'source_sha256': source_sha, 'source_bytes': len(raw),
                  'command_sha256': hashlib.sha256(command_raw).hexdigest(), 'remaining_bytes': 12185696,
                  'model_forward_calls': 0, 'numeric_tests': 0}))
