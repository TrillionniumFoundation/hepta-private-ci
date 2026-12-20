"""One bounded read-only observation; ROOT alone may launch this fixed source.

Reads fixed task-path metadata and kernel resource files. No model import,
file creation, directory listing, subprocess, process argv, environment dump,
signal to another process, scientific retry, or original-budget modification.
"""
import os
import resource
import signal
import stat
import sys
import time

WALL_LIMIT = 8.0
CPU_LIMIT = 3
OUT_CAP = 24576
MEMORY_LIMIT = 134217728
BOOT = time.clock_gettime(time.CLOCK_BOOTTIME)
OUTPUT_STARTED = False


def alarm_exit(signum, frame):
    # Constant bounded failure record; no traceback, filesystem write or retry.
    if not OUTPUT_STARTED:
        os.write(1, b'{"schema":"hepta.c1b8.readonly-diagnostic.v1","complete":false,"status":"SELF_WALL_DEADLINE","original_science_retried":false}\n')
    os._exit(124)


signal.signal(signal.SIGALRM, alarm_exit)
signal.setitimer(signal.ITIMER_REAL, WALL_LIMIT)
for kind, cap in ((resource.RLIMIT_CPU, CPU_LIMIT),
                  (resource.RLIMIT_AS, MEMORY_LIMIT),
                  (resource.RLIMIT_NOFILE, 64), (resource.RLIMIT_CORE, 0)):
    old_soft, old_hard = resource.getrlimit(kind)
    hard = cap if old_hard == resource.RLIM_INFINITY else min(cap, old_hard)
    soft = hard if old_soft == resource.RLIM_INFINITY else min(hard, old_soft)
    resource.setrlimit(kind, (soft, hard))

import json

TASK = '/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-saved-nodes-20261218-v1'
ORIGINAL_CGROUP = ('/user.slice/user-1000.slice/user@1000.service/app.slice/'
                   'hepta-two-stage-index3-torch-saved-nodes-v1.service')
KNOWN = (
    '.', 'run_01', 'carrier', 'inputs',
    'INPUT.json', 'RUN.json', 'validate_index3.py', 'launch.py',
    'STAGING.json', 'environment.json',
    'inputs/neural_media_codecs.py', 'inputs/neural_media_model.py',
    'inputs/neural_media_tree.py', 'inputs/recursive_ndu_adjoint.py',
    'inputs/checkpoint_677d.f32le', 'inputs/original_inputs_v2.zip',
    'inputs/producer_source.original.py', 'inputs/producer_candidates.original.json',
    'inputs/producer_result.original.json', 'inputs/producer_normal.original.json',
    'inputs/independent_report.original.json', 'inputs/independent_final.original.json',
    'inputs/runtime_lock.original.json', 'inputs/construct_index3.original.py',
    'inputs/CANDIDATE.json', 'inputs/POLICY_CANDIDATE.f32le',
    'run_01/ADMISSION.json', 'run_01/POLICY_WORDS.json',
    'run_01/COUNTS_AND_DIFFERENCES.json', 'run_01/QUALITY_AND_NDU.json',
    'run_01/RUNTIME.json', 'run_01/RESULT.json', 'run_01/ARTIFACT_MANIFEST.json',
    'carrier/COLLECTION.json', 'carrier/RECEIPT.json',
    'carrier/ctl_version.stderr', 'carrier/ctl_version.stdout',
    'carrier/input.original.json', 'carrier/run_version.stderr',
    'carrier/run_version.stdout', 'carrier/science.stderr', 'carrier/science.stdout',
    'carrier/source.original.py', 'carrier/unit_final.stderr',
    'carrier/unit_final.stdout', 'carrier/unit_initial_0.stderr',
    'carrier/unit_initial_0.stdout', 'carrier/unit_preflight.stderr',
    'carrier/unit_preflight.stdout',
)
MEM_KEYS = ('MemTotal', 'MemFree', 'MemAvailable', 'Buffers', 'Cached',
            'SwapCached', 'SwapTotal', 'SwapFree', 'Dirty', 'Writeback',
            'Slab', 'CommitLimit', 'Committed_AS')
CG_FILES = ('cpu.max', 'cpu.stat', 'memory.max', 'memory.current',
            'memory.swap.max', 'memory.swap.current', 'memory.events')
READ_BYTES = 0
READ_CAP = 524288
READS = 0
STAT_CALLS = 0
PROC_STAT_SAMPLES = 0
MAX_CPUS = 256
REPORT = {'schema': 'hepta.c1b8.readonly-diagnostic.v1', 'complete': False,
          'original_job_id': '1a292ff5bd0-774e-c1b8', 'task_root': TASK,
          'observation_scope': 'current state only; not a reconstruction of failed-process timing',
          'original_science_retried': False, 'model_imports': 0,
          'task_contents_read': False, 'directory_enumerations': 0,
          'process_argv_or_environment_read': False, 'remote_payload_writes': 0}


class Bound(RuntimeError):
    pass


def guard():
    if time.process_time() >= 2.75 or time.clock_gettime(time.CLOCK_BOOTTIME) - BOOT >= 7.25:
        raise Bound('work_reserve_exhausted')


def error_record(exc):
    return {'error_type': type(exc).__name__, 'errno': getattr(exc, 'errno', None)}


def read_small(path, cap):
    global READ_BYTES, READS
    guard()
    if not 0 < cap <= 65536 or READ_BYTES + cap + 1 > READ_CAP or READS >= 96:
        raise Bound('fixed_kernel_read_budget')
    READS += 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise Bound('kernel_file_not_regular')
        chunks = []
        length = 0
        while length <= cap:
            guard()
            chunk = os.read(fd, min(8192, cap + 1 - length))
            if not chunk:
                break
            chunks.append(chunk)
            length += len(chunk)
        data = b''.join(chunks)
        READ_BYTES += len(data)
        if len(data) > cap:
            raise Bound('bounded_kernel_file_exceeded')
        return data.decode('ascii', 'strict')
    finally:
        os.close(fd)


def file_metadata(relative):
    global STAT_CALLS
    guard()
    path = TASK if relative == '.' else TASK + '/' + relative
    # lstat every ancestor; never follow a task-path symlink or enumerate entries.
    current = ''
    try:
        parts = path.split('/')[1:]
        for index, part in enumerate(parts):
            guard()
            current += '/' + part
            info = os.lstat(current)
            STAT_CALLS += 1
            if index + 1 < len(parts) and not stat.S_ISDIR(info.st_mode):
                return {'blocked': 'non_directory_ancestor'}
        kind = ('regular' if stat.S_ISREG(info.st_mode) else 'directory'
                if stat.S_ISDIR(info.st_mode) else 'symlink'
                if stat.S_ISLNK(info.st_mode) else 'other')
        return {'type': kind, 'bytes': info.st_size, 'mode': stat.S_IMODE(info.st_mode),
                'inode': info.st_ino, 'device': info.st_dev, 'nlink': info.st_nlink,
                'mtime_ns': info.st_mtime_ns, 'ctime_ns': info.st_ctime_ns}
    except OSError as exc:
        return error_record(exc)


def cpu_sample():
    global PROC_STAT_SAMPLES
    if PROC_STAT_SAMPLES >= 2:
        raise Bound('two_cpu_samples_only')
    start = time.monotonic_ns()
    text = read_small('/proc/stat', 65536)
    end = time.monotonic_ns()
    PROC_STAT_SAMPLES += 1
    rows = {}
    for line in text.splitlines():
        values = line.split()
        if not values or not (values[0] == 'cpu' or values[0][0:3] == 'cpu'
                              and values[0][3:].isdigit()):
            continue
        if len(rows) >= MAX_CPUS + 1 or len(values) < 9:
            raise Bound('bounded_complete_cpu_set')
        ticks = [int(value) for value in values[1:9]]
        if min(ticks) < 0 or any(value.bit_length() > 64 for value in ticks):
            raise Bound('cpu_counter_range')
        rows[values[0]] = ticks
    if 'cpu' not in rows or len(rows) < 2:
        raise Bound('complete_aggregate_and_per_cpu_rows')
    return {'start_ns': start, 'end_ns': end, 'ticks': rows}


def cpu_comparison(first, second):
    interval = second['end_ns'] - first['start_ns']
    same = set(first['ticks']) == set(second['ticks'])
    report = {'requested_sleep_seconds': 0.2, 'maximum_valid_span_ns': 500000000,
              'actual_span_ns': interval, 'same_cpu_set': same,
              'complete_valid_short_sample': same and 0 < interval <= 500000000,
              'counter_fields_used': ['user', 'nice', 'system', 'idle', 'iowait', 'irq', 'softirq', 'steal'],
              'guest_fields_excluded_to_avoid_double_count': True,
              'row_fields': ['cpu', 'busy_ticks', 'total_ticks', 'busy_percent'], 'rows': []}
    if not report['complete_valid_short_sample']:
        report['reason'] = 'sample_span_over_0_5s_or_CPU_set_changed; no utilization claim'
        return report
    order = ['cpu'] + sorted((k for k in first['ticks'] if k != 'cpu'), key=lambda k: int(k[3:]))
    for key in order:
        delta = [b - a for a, b in zip(first['ticks'][key], second['ticks'][key])]
        total = sum(delta)
        busy = total - delta[3] - delta[4]
        if min(delta) < 0 or total <= 0 or not 0 <= busy <= total:
            report['rows'].append([key, None, None, None])
            report['complete_valid_short_sample'] = False
        else:
            report['rows'].append([key, busy, total, round(100.0 * busy / total, 4)])
    return report


def cgroup_path(value):
    if (not value.startswith('/') or len(value) > 512 or '\0' in value
            or any(part in ('.', '..') for part in value.split('/'))):
        raise Bound('bounded_unified_cgroup_path')
    return value


def cgroup_record(path, files):
    result = {'path': path, 'values': {}}
    for name in files:
        try:
            text = read_small('/sys/fs/cgroup' + ('' if path == '/' else path) + '/' + name, 2048)
            result['values'][name] = text.strip()
        except OSError as exc:
            result['values'][name] = error_record(exc)
    return result


def run():
    global BOOT
    # Resolve process birth without reading /proc/*/cmdline, environ, or other PIDs.
    stat_text = read_small('/proc/self/stat', 8192)
    fields = stat_text.rsplit(') ', 1)[1].split()
    BOOT = int(fields[19]) / os.sysconf('SC_CLK_TCK')
    age = time.clock_gettime(time.CLOCK_BOOTTIME) - BOOT
    if not 0 <= age < WALL_LIMIT:
        raise Bound('whole_process_age_already_exhausted')
    signal.setitimer(signal.ITIMER_REAL, WALL_LIMIT - age)
    guard()
    REPORT['self'] = {'python': list(sys.version_info[:3]), 'isolated': sys.flags.isolated,
                      'no_site': sys.flags.no_site, 'dont_write_bytecode': sys.dont_write_bytecode,
                      'affinity': sorted(os.sched_getaffinity(0)),
                      'nice': os.getpriority(os.PRIO_PROCESS, 0),
                      'rlimits': {name: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + name)))
                                  for name in ('CPU', 'AS', 'NOFILE', 'CORE')},
                      'resources_belong_to_diagnostic_not_original_science': True}
    if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and REPORT['self']['nice'] >= 15 and len(REPORT['self']['affinity']) <= MAX_CPUS):
        raise Bound('required_diagnostic_invocation')
    REPORT['known_file_metadata'] = {name: file_metadata(name) for name in KNOWN}
    REPORT['loadavg'] = read_small('/proc/loadavg', 1024).strip()
    mem = {}
    for line in read_small('/proc/meminfo', 16384).splitlines():
        key, _, value = line.partition(':')
        if key in MEM_KEYS:
            mem[key] = value.strip()
    REPORT['meminfo'] = mem
    memberships = read_small('/proc/self/cgroup', 8192).splitlines()
    unified = [row[3:] for row in memberships if row.startswith('0::')]
    if len(unified) != 1:
        raise Bound('one_own_unified_cgroup_required')
    own = cgroup_path(unified[0])
    REPORT['diagnostic_cgroup'] = cgroup_record(own, CG_FILES)
    REPORT['original_stopped_science_cgroup_if_still_present'] = cgroup_record(ORIGINAL_CGROUP, CG_FILES)
    # Ancestor limits can be tighter than the diagnostic's own configured quota.
    parents = []
    path = own
    for _ in range(10):
        if path == '/':
            break
        path = path.rsplit('/', 1)[0] or '/'
        parents.append(cgroup_record(path, ('cpu.max', 'memory.max', 'memory.current')))
    if path != '/':
        raise Bound('bounded_cgroup_ancestor_depth')
    REPORT['diagnostic_cgroup_ancestor_limits'] = parents
    first = cpu_sample()
    guard()
    time.sleep(0.2)
    second = cpu_sample()
    REPORT['cpu_utilization'] = cpu_comparison(first, second)
    REPORT['complete'] = REPORT['cpu_utilization']['complete_valid_short_sample']
    REPORT['status'] = ('COMPLETE_CURRENT_READONLY_OBSERVATION' if REPORT['complete']
                        else 'INCOMPLETE_SHORT_CPU_SAMPLE')


try:
    run()
except Exception as exc:
    REPORT['status'] = 'INCOMPLETE_BOUNDED_READONLY_OBSERVATION'
    REPORT['error'] = error_record(exc)
    if type(exc) is Bound:
        REPORT['reason'] = str(exc)[:96]
finally:
    # Keep the deadline active through output. No second report follows a write.
    REPORT['counts'] = {'kernel_file_reads': READS, 'kernel_bytes': READ_BYTES,
                        'task_lstat_calls': STAT_CALLS, 'proc_stat_samples': PROC_STAT_SAMPLES}
    REPORT['whole_process_cpu_seconds'] = time.process_time()
    REPORT['whole_process_wall_seconds'] = time.clock_gettime(time.CLOCK_BOOTTIME) - BOOT
    body = (json.dumps(REPORT, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')
    if len(body) > OUT_CAP:
        body = b'{"schema":"hepta.c1b8.readonly-diagnostic.v1","complete":false,"status":"OUTPUT_CAP_EXCEEDED","original_science_retried":false}\n'
        REPORT['complete'] = False
    # One write to the supervisor-provided stdout; no diagnostic output file.
    OUTPUT_STARTED = True
    written = os.write(1, body)
    signal.setitimer(signal.ITIMER_REAL, 0)
    os._exit(0 if REPORT['complete'] and written == len(body) else 2)
