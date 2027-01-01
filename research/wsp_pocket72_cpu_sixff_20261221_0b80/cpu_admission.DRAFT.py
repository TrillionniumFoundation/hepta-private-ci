"""Observe actual Linux cgroup limits before a separate new CPU epoch."""
import os
from pathlib import Path, PurePosixPath
import platform
import sys
import sysconfig

LIMIT = 6 << 30

def need(ok, code):
    if not ok: raise ValueError(code)

def text(path, cap=65536):
    # procfs/sysfs may return normal short reads; continue until EOF under cap.
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        raw = bytearray()
        while True:
            chunk = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not chunk: break
            raw.extend(chunk); need(len(raw) <= cap, 'RESOURCE_READ_CAP')
        return raw.decode('ascii')
    finally: os.close(fd)

def pairs(value):
    out = {}
    for line in value.splitlines():
        fields = line.split(); need(len(fields) == 2 and fields[0] not in out and fields[1].isdigit(), 'RESOURCE_PAIRS')
        out[fields[0]] = int(fields[1])
    return out

def snapshot():
    raw = text('/proc/self/cgroup')
    lines = raw.splitlines(); need(len(lines) == 1 and lines[0].startswith('0::/'), 'UNIFIED_CGROUP')
    rel = PurePosixPath(lines[0][3:]); need('..' not in rel.parts and len(rel.parts) <= 32, 'CGROUP_PATH')
    mount = Path('/sys/fs/cgroup'); own = mount.joinpath(*rel.parts[1:])
    need(own != mount, 'NONROOT_OWN_CGROUP')
    rows = []; path = own
    while path != mount:
        limit = text(path / 'memory.max', 128).strip()
        need(limit == 'max' or limit.isdigit(), 'CGROUP_MEMORY_MAX')
        row = {'path': str(path), 'memory_max': None if limit == 'max' else int(limit),
               'memory_current': int(text(path / 'memory.current', 128).strip()),
               'cpu_max': text(path / 'cpu.max', 128).strip(),
               'memory_events': pairs(text(path / 'memory.events', 4096)),
               'cpu_stat': pairs(text(path / 'cpu.stat', 4096))}
        rows.append(row)
        path = path.parent; need(len(rows) < 32, 'ANCESTOR_COUNT')
    mem = {}
    for line in text('/proc/meminfo').splitlines():
        fields = line.split()
        if fields[0] in ('MemAvailable:', 'MemTotal:'):
            need(len(fields) == 3 and fields[2] == 'kB', 'MEMINFO_UNITS')
            mem[fields[0][:-1]] = int(fields[1]) * 1024
    return {'cgroup_raw': raw, 'ancestors': rows, 'host_memory': mem,
            'cpu_affinity': sorted(os.sched_getaffinity(0)), 'pid': os.getpid(),
            'python': sys.version, 'machine': platform.machine(),
            'GIL_disabled_config': sysconfig.get_config_var('Py_GIL_DISABLED') or 0}

def admit(observed):
    need(sys.version_info[:3] == (3, 14, 4) and os.geteuid() == 1000 and sys.flags.no_site
         and observed['machine'] == 'x86_64' and not observed['GIL_disabled_config'], 'CPU_INTERPRETER_IDENTITY')
    own = observed['ancestors'][0]
    need(own['memory_max'] == LIMIT and LIMIT - own['memory_current'] >= 5 << 30,
         'ACTUAL_OWN_6GIB_LIMIT_AND_5GIB_HEADROOM')
    own_cpu = own['cpu_max'].split()
    need(len(own_cpu) == 2 and all(x.isdigit() for x in own_cpu)
         and int(own_cpu[1]) > 0 and int(own_cpu[0]) == 2 * int(own_cpu[1]), 'ACTUAL_TWO_CPU_QUOTA')
    need(observed['host_memory']['MemAvailable'] >= 8 << 30 and len(observed['cpu_affinity']) >= 2,
         'NEW_ROG_HOST_MEMORY_AND_AFFINITY')
    for row in observed['ancestors'][1:]:
        need(row['memory_max'] is None or row['memory_max'] - row['memory_current'] >= LIMIT,
             'ANCESTOR_6GIB_HEADROOM')
        fields = row['cpu_max'].split()
        need(len(fields) == 2 and fields[1].isdigit() and int(fields[1]) > 0, 'ANCESTOR_CPU_FORMAT')
        need(fields[0] == 'max' or (fields[0].isdigit() and int(fields[0]) >= 2 * int(fields[1])),
             'ANCESTOR_TWO_CPU_QUOTA')
    os.sched_setaffinity(0, set(observed['cpu_affinity'][:2]))
    return {'accepted': True, 'actual_hard_memory_limit_bytes': LIMIT,
            'actual_CPU_quota': 2, 'selected_affinity': sorted(os.sched_getaffinity(0)),
            'host_memory_snapshot_is_not_a_reservation': True,
            'distinct_from_Pocket_PSI_and_memory_admission': True}

def compare(before, after):
    need(before['cgroup_raw'] == after['cgroup_raw'], 'CGROUP_CHANGED')
    a = before['ancestors'][0]; b = after['ancestors'][0]
    need(a['memory_max'] == b['memory_max'] == LIMIT and a['cpu_max'] == b['cpu_max'], 'CGROUP_LIMIT_CHANGED')
    delta = {key: b['memory_events'].get(key, 0) - a['memory_events'].get(key, 0)
             for key in ('oom', 'oom_kill', 'max')}
    need(all(v == 0 for v in delta.values()), 'CGROUP_MEMORY_PRESSURE_EVENT')
    return {'own_memory_event_delta': delta,
            'own_cpu_usage_usec_delta': b['cpu_stat']['usage_usec'] - a['cpu_stat']['usage_usec']}
