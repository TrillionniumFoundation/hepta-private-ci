"""One independent bounded Torch import diagnosis; no scientific task retry.

ROOT alone may launch the exact PROCESS.json. There is no model, checkpoint,
candidate, dataset, tensor creation, optimizer or original task invocation.
"""
import os
import sys
import time

OUTPUT_FD = os.dup(1)
os.set_inheritable(OUTPUT_FD, False)
FIRST = b'HEPTA_PHASE {"phase":"PYTHON_SOURCE_STARTED","schema":"hepta.torch-import-only.profile.v1"}\n'
os.write(OUTPUT_FD, FIRST)

import faulthandler
import hashlib
import json
import resource
import signal
import stat

PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
PYTHON_BYTES = 8014048
PYTHON_SHA = '665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a'
RUN_BYTES = 68392
RUN_SHA = 'de28cc5757d3789efa5f6fed5659893410469f68b42175d4531f5b34d3a09e16'
UNIT = 'hepta-torch-import-only-profile-v1.service'
PHASE_BYTES = len(FIRST)
PHASE_COUNT = 1
PHASE = 'PYTHON_SOURCE_STARTED'
BIRTH = None
TIMER_ARMS = 0
PYTHON_ALARM_CALLBACKS = 0
REGISTERED = False
IMPORT_RETURNED = False
IN_IMPORT = False


class Rejected(RuntimeError):
    pass


def need(ok, label):
    if not ok:
        raise Rejected(label)


def text_file(path, cap=4096):
    with open(path, 'rb') as stream:
        raw = stream.read(cap+1)
    need(len(raw) <= cap, 'bounded_pseudofile')
    return raw.decode('ascii', 'strict').strip()


def age():
    return None if BIRTH is None else time.clock_gettime(time.CLOCK_BOOTTIME)-BIRTH


def phase(label, **fields):
    global PHASE, PHASE_BYTES, PHASE_COUNT
    PHASE = label
    row = {'schema': 'hepta.torch-import-only.profile.v1', 'phase': label,
           'whole_process_wall_seconds': age(), 'process_cpu_seconds': time.process_time(),
           'timer_arms': TIMER_ARMS, 'python_alarm_callbacks': PYTHON_ALARM_CALLBACKS,
           **fields}
    raw = b'HEPTA_PHASE '+json.dumps(row, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('ascii')+b'\n'
    need(len(raw) <= 4096 and PHASE_BYTES+len(raw) <= 16384 and PHASE_COUNT < 12,
         'phase_output_bound')
    PHASE_COUNT += 1
    PHASE_BYTES += len(raw)
    need(os.write(OUTPUT_FD, raw) == len(raw), 'phase_short_write')


def regular_pin(path, size, digest):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == size, 'regular_fixed_executable')
        raw = stream.read(size+1)
        after = os.fstat(stream.fileno())
    final = os.stat(path, follow_symlinks=False)
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    need(all(getattr(before, k) == getattr(after, k) == getattr(final, k) for k in fields)
         and len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
         'whole_stable_fixed_executable')
    return {'bytes': size, 'sha256': digest}


def snapshot():
    rows = text_file('/proc/self/cgroup', 16384).splitlines()
    unified = [line.split(':', 2)[2] for line in rows if line.startswith('0::')]
    need(len(unified) == 1 and unified[0].startswith('/')
         and '..' not in unified[0].split('/') and unified[0].endswith('/'+UNIT),
         'new_import_only_unit_cgroup')
    root = '/sys/fs/cgroup'+unified[0]
    names = ('memory.max', 'memory.swap.max', 'cpu.max', 'memory.current',
             'memory.peak', 'memory.events', 'cpu.stat')
    return {'cgroup_path': unified[0],
            'limits_and_usage': {name: text_file(root+'/'+name) for name in names},
            'rlimits': {name: list(resource.getrlimit(getattr(resource, 'RLIMIT_'+name)))
                        for name in ('CPU', 'AS', 'NOFILE', 'CORE')},
            'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0)}


def admissible(row):
    v = row['limits_and_usage']
    need(v['memory.max'] == '1073741824' and v['memory.swap.max'] == '0'
         and v['cpu.max'] == '100000 100000', 'actual_oneGiB_swap0_CPU100')
    need(row['affinity'] == [0] and row['nice'] == 15, 'actual_CPU0_nice15')
    need(row['rlimits']['AS'] == [-1, -1], 'original_inherited_AS_unchanged')
    need(row['rlimits']['CPU'] == [10, 11], 'actual_CPU10_11')
    need(row['rlimits']['NOFILE'] == [128, 128] and row['rlimits']['CORE'] == [0, 0],
         'actual_bounded_descriptors_and_no_core')
    need(age() is not None and 0 <= age() < 20 and time.process_time() < 10,
         'whole_process_budget_before_and_after_import')


def after_native_dump(signum, frame):
    global PYTHON_ALARM_CALLBACKS, TIMER_ARMS
    PYTHON_ALARM_CALLBACKS += 1
    need(PYTHON_ALARM_CALLBACKS <= 3 and signum == signal.SIGALRM, 'at_most_three_callbacks')
    # The native handler already wrote the receiving thread's current stack.
    # This Python callback may be delayed by C code. There is no repeating timer.
    phase('NATIVE_STACK_SIGNAL_CALLBACK', import_still_active=IN_IMPORT,
          native_dump_precedes_python_callback=True,
          receiving_thread_not_claimed_to_be_main=True)
    if IN_IMPORT and TIMER_ARMS < 3 and age() < 14.5:
        TIMER_ARMS += 1
        signal.setitimer(signal.ITIMER_REAL, 5.0, 0.0)


def stop_sampling():
    global REGISTERED, IN_IMPORT
    IN_IMPORT = False
    signal.setitimer(signal.ITIMER_REAL, 0.0, 0.0)
    if REGISTERED:
        faulthandler.unregister(signal.SIGALRM)
        REGISTERED = False
    signal.signal(signal.SIGALRM, signal.SIG_IGN)


def main():
    global BIRTH, TIMER_ARMS, REGISTERED, IMPORT_RETURNED, IN_IMPORT
    need(sys.platform == 'linux' and sys.implementation.name == 'cpython'
         and list(sys.version_info[:3]) == [3, 12, 3], 'same_CPython_3_12_3')
    need(sys.executable == PYTHON and sys.flags.isolated == 1
         and sys.dont_write_bytecode and not sys.flags.no_site, 'same_venv_I_B_without_S')
    fields = text_file('/proc/self/stat', 8192).rsplit(') ', 1)[1].split()
    BIRTH = int(fields[19])/os.sysconf('SC_CLK_TCK')
    interpreter = regular_pin(PYTHON, PYTHON_BYTES, PYTHON_SHA)
    systemd_run = regular_pin('/usr/bin/systemd-run', RUN_BYTES, RUN_SHA)
    before = snapshot()
    admissible(before)
    need('torch' not in sys.modules, 'fresh_Torch_import_in_new_process')
    need(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), 'no_existing_alarm_to_replace')
    # Only our bounded phase records and native current-thread dumps reach the
    # saved stdout descriptor. Package ordinary stdout/stderr go to /dev/null.
    null_fd = os.open('/dev/null', os.O_WRONLY)
    try:
        os.dup2(null_fd, 1)
        os.dup2(null_fd, 2)
    finally:
        os.close(null_fd)
    signal.signal(signal.SIGALRM, after_native_dump)
    faulthandler.register(signal.SIGALRM, file=OUTPUT_FD, all_threads=False, chain=True)
    REGISTERED = True
    phase('BEFORE_IMPORT_TORCH', runtime=before, interpreter=interpreter,
          systemd_run=systemd_run, model_weight_candidate_dataset_reads=0,
          phase_records_cap_bytes=16384, native_current_stack_signals_cap=3,
          ordinary_package_stdout_stderr_suppressed=True)
    IN_IMPORT = True
    TIMER_ARMS = 1
    signal.setitimer(signal.ITIMER_REAL, 5.0, 0.0)
    try:
        import torch
        IMPORT_RETURNED = True
    finally:
        stop_sampling()
    version = str(torch.__version__)
    need(len(version) <= 120, 'bounded_version_string')
    phase('TORCH_IMPORT_RETURNED', torch_version=version,
          model_calls=0, tensor_creation_calls=0, scientific_queries=0)
    need(version == '2.14.1+cpu', 'original_Torch_version')
    after = snapshot()
    admissible(after)
    need(after['cgroup_path'] == before['cgroup_path'], 'same_new_cgroup_after_import')
    phase('COMPLETE_IMPORT_ONLY_DIAGNOSIS', complete=True, runtime=after,
          original_scientific_task_retried=False, original_c1b8_cause_identified=False,
          diagnostic_source_child_processes=0, diagnostic_source_created_files=0,
          AS_limit_changed=False, HOME_home_CODEX_HOME_reassigned=False)


try:
    main()
except BaseException as error:
    failed_phase = PHASE
    try:
        stop_sampling()
        phase('FAILED_IMPORT_ONLY_DIAGNOSIS', complete=False,
              last_phase=failed_phase, error_type=type(error).__name__,
              rejection_label=str(error) if type(error) is Rejected else None,
              import_returned=IMPORT_RETURNED, original_scientific_task_retried=False,
              original_c1b8_cause_identified=False)
    except BaseException:
        pass
    raise SystemExit(1)
raise SystemExit(0)
