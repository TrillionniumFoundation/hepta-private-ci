"""One bounded CPU sample and only root-named task affinities. No ML imports."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

START = time.monotonic()
ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'controls'))
import desktop_io as io
import desktop_contract as dc


def main():
    deadline = START + 30
    def stop(*_):
        os._exit(124)
    def guard():
        if time.monotonic() >= deadline:
            stop()
    signal.signal(signal.SIGALRM, stop)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, deadline - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    for name in ('source-sha256', 'related-pids', 'related-pids-sha256', 'output'):
        parser.add_argument('--' + name, required=True)
    a = parser.parse_args()
    io.need(ROOT == dc.SOURCE and Path.cwd() == dc.REMOTE,
            'Actual new source and read-only observation cwd')
    before = io.source(ROOT, a.source_sha256, guard)
    related_raw = io.read(a.related_pids, 16384, check=guard)
    io.need(sha256(related_raw).hexdigest() == a.related_pids_sha256, 'Exact root-named related-task metadata')
    related = io.parse(related_raw)
    io.need(type(related) is dict and set(related) == {'schema', 'rows'}
            and related['schema'] == 'ndu.encoder.related-task-pids.v2'
            and type(related['rows']) is list and len(related['rows']) <= 32,
            'At most32 explicitly supplied tasks; no process scan')
    seen = set()
    for row in related['rows']:
        io.need(type(row) is dict and set(row) == {'label', 'pid', 'normal_job_id'}
                and type(row['label']) is str and 0 < len(row['label']) <= 80
                and type(row['pid']) is int and 1 <= row['pid'] < 1 << 30
                and (row['normal_job_id'] is None or type(row['normal_job_id']) is str)
                and row['pid'] not in seen, 'Only exact root-supplied related PIDs')
        seen.add(row['pid'])
    allowed = sorted(os.sched_getaffinity(0))
    io.need(0 < len(allowed) <= 256 and max(allowed) < 4096, 'Finite actual allowed CPU set')
    def proc_raw(path, cap):
        guard()
        with open(path, 'rb') as f:
            raw = f.read(cap + 1)
            io.need(len(raw) <= cap and f.read(1) == b'', 'Bounded complete diagnostic original')
        return raw
    def tasks():
        out = []
        for row in related['rows']:
            guard()
            try:
                raw = proc_raw('/proc/%d/stat' % row['pid'], 16384)
                fields = raw.decode().rsplit(')', 1)[1].split()
                out.append({**row, 'starttime_ticks': int(fields[19]),
                    'actual_affinity': sorted(os.sched_getaffinity(row['pid'])),
                    'job_to_pid_is_root_supplied_not_proved_here': True})
            except (OSError, ValueError, IndexError) as error:
                out.append({**row, 'unavailable': {'type': type(error).__name__, 'message': str(error)}})
        return out
    def parse_cpu(raw):
        out = {}
        for line in raw.decode('ascii').splitlines():
            words = line.split()
            if words and words[0].startswith('cpu') and words[0][3:].isdigit():
                number = int(words[0][3:])
                if number in allowed:
                    io.need(len(words) >= 9, 'Original eight CPU counters')
                    out[str(number)] = [int(x) for x in words[1:9]]
        io.need(set(out) == {str(x) for x in allowed}, 'Every allowed CPU has original counters')
        return out
    raw0 = proc_raw('/proc/stat', 65536)
    time0, wall0 = time.monotonic_ns(), time.time_ns()
    tasks0 = tasks()
    time.sleep(.5)
    guard()
    raw1 = proc_raw('/proc/stat', 65536)
    time1, wall1 = time.monotonic_ns(), time.time_ns()
    tasks1 = tasks()
    io.need(sorted(os.sched_getaffinity(0)) == allowed, 'Allowed affinity stable during this sample')
    cpu0, cpu1 = parse_cpu(raw0), parse_cpu(raw1)
    deltas = {}
    for cpu in sorted(cpu0, key=int):
        ds = [b - x for x, b in zip(cpu0[cpu], cpu1[cpu])]
        total = sum(ds)
        valid = all(x >= 0 for x in ds) and total > 0
        deltas[cpu] = {'before': cpu0[cpu], 'after': cpu1[cpu], 'delta': ds,
            'counter_order': ['user', 'nice', 'system', 'idle', 'iowait', 'irq', 'softirq', 'steal'],
            'total_ticks': total, 'busy_ticks_excluding_idle_iowait': total - ds[3] - ds[4],
            'valid_nonnegative_counter_delta': valid,
            'busy_ratio': {'numerator': total - ds[3] - ds[4], 'denominator': total} if valid else None}
    topology = {}
    for cpu in allowed:
        topology[str(cpu)] = {}
        for name in ('physical_package_id', 'core_id', 'thread_siblings_list'):
            p = '/sys/devices/system/cpu/cpu%d/topology/%s' % (cpu, name)
            try:
                topology[str(cpu)][name] = proc_raw(p, 4096).decode('ascii').strip()
            except OSError as error:
                topology[str(cpu)][name] = {'unavailable_errno': error.errno}
    result = {'schema': 'ndu.encoder.cpu-placement-observation.v2', 'passed': True,
        'source_manifest_sha256': a.source_sha256, 'allowed_affinity': allowed,
        'sample_start_monotonic_ns': time0, 'sample_end_monotonic_ns': time1,
        'sample_start_wall_unix_ns': wall0, 'sample_end_wall_unix_ns': wall1,
        'sample_interval_seconds': (time1-time0)/1e9, 'clock_ticks_per_second': os.sysconf('SC_CLK_TCK'),
        'cpu_stat_before_original': raw0.decode('ascii'), 'cpu_stat_after_original': raw1.decode('ascii'),
        'cpu_deltas': deltas, 'topology': topology,
        'related_tasks_before': tasks0, 'related_tasks_after': tasks1,
        'related_pid_list_original': related_raw.decode('utf-8'),
        'unprovided_tasks_are_unknown': True, 'exclusive_CPU_claimed': False,
        'sampling_window_is_not_a_future_idle_guarantee': True,
        'model_calls': 0, 'processes_started_or_signalled': 0}
    io.need(io.source(ROOT, a.source_sha256, guard) == before, 'Source unchanged through read-only observation')
    output = Path(a.output)
    io.need(output.parent == dc.REMOTE and output.name.startswith('placement_observation_')
            and len(output.name) <= 80, 'Independent create-only observation output')
    io.mkdir(output)
    saved = io.write(output / 'OBSERVATION.json', io.canonical(result), 1 << 20, guard)
    io.write(output / 'RELATED_PIDS.original.json', related_raw, 16384, guard)
    guard()
    sys.stdout.buffer.write(io.canonical({'passed': True, 'observation': saved, 'model_calls': 0}))
    sys.stdout.buffer.flush()
    guard(); os._exit(0)


if __name__ == '__main__':
    main()
