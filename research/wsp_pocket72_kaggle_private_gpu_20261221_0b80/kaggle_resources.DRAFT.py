"""Private Kaggle T4 resource evidence and supervision; importing this never imports Torch.

This new contract is not the old CPU AS contract or Pocket's 6 GiB cgroup.
Only a new owned process group is sampled. No cgroup is modified.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import time

GPU_SUPERVISION = 'hepta-gpu-supervision.json'
GPU_PROFILE = {
    'name': 'private-kaggle-t4-process-160-v1', 'wall_seconds': 160,
    'cpu_soft_seconds': 240, 'cpu_hard_seconds': 241,
    'address_space_policy': 'inherited_unmodified_cuda_virtual_address_space',
    'file_bytes': 1 << 30, 'nofile': 256, 'core_bytes': 0,
    'nice': 15, 'affinity_count': 2, 'scope': 'owned-scientific-process-group',
    'cgroup_enforced_by_this_runner': False,
    'instance_ram_max_bytes': 32 << 30, 'host_available_min_bytes': 8 << 30,
    'group_rss_sample_limit_bytes': 6 << 30,
    'group_cpu_sample_limit_seconds': 240,
    'sample_interval_seconds': 0.1, 'sample_interval_is_not_upper_bound': True,
    'proc_scan_max': 512,
    'owned_group_process_max': 32, 'proc_stat_bytes_max': 4096,
    'torch_allocator_limit_bytes': 3 << 30,
    'gpu_free_min_bytes': 8 << 30, 'gpu_total_min_bytes': 14 << 30,
    'gpu_names': ['Tesla T4', 'NVIDIA Tesla T4'],
    'sampled_limits_may_transiently_overshoot': True,
    'provider_ram_capacity_is_not_exclusive_to_child': True,
}


def gpu_require(value, code):
    if not value:
        raise ValueError(code)


def gpu_read(path, maximum):
    with open(path, 'rb') as f:
        raw = f.read(maximum + 1)
    gpu_require(len(raw) <= maximum, 'GPU_METADATA_READ_CAP')
    return raw


def gpu_atomic(path, value):
    path = Path(path)
    temp = path.with_name(path.name + '.new')
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    gpu_require(len(raw) <= 65536, 'GPU_RECEIPT_SIZE')
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(temp, path)
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(parent)
    finally: os.close(parent)


def gpu_memory_fields(raw):
    result = {}
    for line in raw.decode('ascii').splitlines():
        key, _, rest = line.partition(':')
        if key in ('MemTotal', 'MemAvailable', 'SwapTotal'):
            words = rest.split()
            gpu_require(key not in result and len(words) == 2 and words[1] == 'kB'
                        and words[0].isdigit(), 'GPU_MEMINFO_FORMAT')
            result[key] = int(words[0]) * 1024
    gpu_require(set(result) == {'MemTotal', 'MemAvailable', 'SwapTotal'}, 'GPU_MEMINFO_MISSING')
    return result


def gpu_ram_policy(memory, finite_cgroup_max, vendor, product, *, admission=True, headroom=None):
    """Pure admission predicate. A VM physical-capacity branch is distinguished.

    The VM branch records guest-visible physical RAM and no swap, not a provider
    API quota promise, tenant exclusivity or a child-specific hard RAM limit.
    """
    p = GPU_PROFILE
    gpu_require(all(type(memory[k]) is int and memory[k] >= 0
                    for k in ('MemTotal', 'MemAvailable', 'SwapTotal')), 'GPU_RAM_VALUE')
    if admission:
        gpu_require(memory['MemAvailable'] >= p['host_available_min_bytes'], 'GPU_HOST_MEMORY_UNAVAILABLE')
    gpu_require(memory['SwapTotal'] == 0, 'GPU_SWAP_NOT_ZERO')
    if finite_cgroup_max is not None:
        gpu_require(type(finite_cgroup_max) is int
                    and 0 < finite_cgroup_max <= p['instance_ram_max_bytes'], 'GPU_INSTANCE_CGROUP_LIMIT')
        gpu_require(finite_cgroup_max >= p['host_available_min_bytes'], 'GPU_INSTANCE_CGROUP_TOO_SMALL')
        gpu_require(type(headroom) is int and 0 <= headroom <= finite_cgroup_max, 'GPU_CGROUP_HEADROOM_UNPROVEN')
        if admission:
            gpu_require(headroom >= p['host_available_min_bytes'], 'GPU_CGROUP_HEADROOM_UNAVAILABLE')
        return 'read_only_ancestor_cgroup_memory_max'
    gpu_require(vendor == 'Google' and product == 'Google Compute Engine'
                and 0 < memory['MemTotal'] <= p['instance_ram_max_bytes'], 'GPU_INSTANCE_CAPACITY_UNPROVEN')
    return 'google_compute_engine_guest_physical_ram_no_swap'


def gpu_instance_observation(*, admission=True):
    memory = gpu_memory_fields(gpu_read('/proc/meminfo', 16384))
    rows = gpu_read('/proc/self/cgroup', 8192).decode('ascii').splitlines()
    unified = [row[3:] for row in rows if row.startswith('0::')]
    limits = []; headrooms = []
    if len(unified) == 1:
        relative = Path(unified[0])
        gpu_require(relative.is_absolute() and '..' not in relative.parts, 'GPU_CGROUP_PATH')
        root = Path('/sys/fs/cgroup')
        current = root / str(relative).lstrip('/')
        gpu_require(current.resolve() == current, 'GPU_CGROUP_SYMLINK')
        for depth in range(33):
            path = current / 'memory.max'
            if path.is_file():
                raw = gpu_read(path, 64).strip()
                gpu_require(raw == b'max' or raw.isdigit(), 'GPU_CGROUP_VALUE')
                if raw != b'max':
                    used = gpu_read(current / 'memory.current', 64).strip()
                    gpu_require(used.isdigit(), 'GPU_CGROUP_CURRENT_VALUE')
                    limits.append(int(raw)); headrooms.append(max(0, int(raw) - int(used)))
            if current == root: break
            current = current.parent
        else: raise ValueError('GPU_CGROUP_DEPTH')
    vendor = product = None
    if not limits:
        vendor = gpu_read('/sys/class/dmi/id/sys_vendor', 128).decode('ascii').strip()
        product = gpu_read('/sys/class/dmi/id/product_name', 128).decode('ascii').strip()
    bound = min(limits) if limits else None
    headroom = min(headrooms) if headrooms else None
    kind = gpu_ram_policy(memory, bound, vendor, product, admission=admission, headroom=headroom)
    return {'kind': kind, 'memory': memory, 'finite_ancestor_memory_max': bound,
            'finite_ancestor_headroom_bytes': headroom,
            'vendor': vendor, 'product': product, 'cgroup_write_count': 0,
            'provider_api_ram_quota_observed': False}


def gpu_parse_stat(raw):
    # No command names or argv are exported. Field indices are Linux proc(5).
    end = raw.rfind(b')')
    gpu_require(end > 0, 'GPU_PROC_STAT_FORMAT')
    pid = int(raw.split(b' ', 1)[0]); fields = raw[end + 2:].split()
    gpu_require(len(fields) >= 22, 'GPU_PROC_STAT_FIELDS')
    return {'pid': pid, 'state': fields[0].decode('ascii'), 'ppid': int(fields[1]),
            'pgrp': int(fields[2]), 'session': int(fields[3]),
            'cpu_ticks': sum(int(fields[i]) for i in (11, 12, 13, 14)),
            'start_ticks': int(fields[19]), 'rss_pages': int(fields[21])}


def gpu_sample_group(root_pid, expected_start_ticks=None):
    gpu_require(type(root_pid) is int and root_pid > 1, 'GPU_ROOT_PID')
    members = []; scanned = 0
    with os.scandir('/proc') as entries:
        for entry in entries:
            if not entry.name.isdigit(): continue
            scanned += 1
            gpu_require(scanned <= GPU_PROFILE['proc_scan_max'], 'GPU_PROC_SCAN_LIMIT')
            try: row = gpu_parse_stat(gpu_read(Path(entry.path) / 'stat', GPU_PROFILE['proc_stat_bytes_max']))
            except (FileNotFoundError, ProcessLookupError): continue
            if row['pgrp'] != root_pid: continue
            gpu_require(row['session'] == root_pid, 'GPU_GROUP_SESSION_MISMATCH')
            if row['pid'] == root_pid and expected_start_ticks is not None:
                gpu_require(row['start_ticks'] == expected_start_ticks, 'GPU_ROOT_PID_REUSED')
            members.append(row)
            gpu_require(len(members) <= GPU_PROFILE['owned_group_process_max'], 'GPU_GROUP_PROCESS_LIMIT')
    return {'members': members, 'scanned': scanned,
            'rss_bytes': sum(max(0, r['rss_pages']) for r in members) * os.sysconf('SC_PAGE_SIZE'),
            'cpu_seconds': sum(r['cpu_ticks'] for r in members) / os.sysconf('SC_CLK_TCK')}


def gpu_monitor_step(state, root_pid):
    now = time.monotonic()
    if state.get('last_sample_monotonic') is not None:
        state['max_sample_gap_seconds'] = max(state['max_sample_gap_seconds'], now - state['last_sample_monotonic'])
    state['last_sample_monotonic'] = now
    sample = gpu_sample_group(root_pid, state.get('root_start_ticks'))
    for row in sample['members']:
        if row['pid'] == root_pid: state['root_start_ticks'] = row['start_ticks']
    state['samples'] += 1
    state['peak_group_rss_sample_bytes'] = max(state['peak_group_rss_sample_bytes'], sample['rss_bytes'])
    state['peak_group_cpu_sample_seconds'] = max(state['peak_group_cpu_sample_seconds'], sample['cpu_seconds'])
    state['peak_group_process_count'] = max(state['peak_group_process_count'], len(sample['members']))
    state['max_proc_entries_scanned'] = max(state['max_proc_entries_scanned'], sample['scanned'])
    if sample['rss_bytes'] > GPU_PROFILE['group_rss_sample_limit_bytes']: return 'gpu_group_rss_sample_limit'
    if sample['cpu_seconds'] > GPU_PROFILE['group_cpu_sample_limit_seconds']: return 'gpu_group_cpu_sample_limit'
    return None


def gpu_monitor_initial():
    return {'schema': 'hepta-private-gpu-supervision-v1', 'profile': GPU_PROFILE,
            'samples': 0, 'root_start_ticks': None, 'peak_group_rss_sample_bytes': 0,
            'peak_group_cpu_sample_seconds': 0.0, 'peak_group_process_count': 0,
            'max_proc_entries_scanned': 0, 'last_sample_monotonic': None, 'max_sample_gap_seconds': 0.0,
            'sampled_cpu_is_not_full_process_cpu': True,
            'rss_sums_may_double_count_shared_pages': True,
            'new_session_escape_prevention_claimed': False}


def gpu_monitor_preflight():
    # Check Linux accounting before Popen. Popen, not a sample, owns kill rights.
    gpu_require(sys.platform == 'linux' and os.sysconf('SC_CLK_TCK') > 0
                and os.sysconf('SC_PAGE_SIZE') > 0, 'GPU_LINUX_ACCOUNTING_REQUIRED')
    count = 0
    with os.scandir('/proc') as entries:
        for entry in entries:
            if not entry.name.isdigit(): continue
            count += 1
            gpu_require(count <= GPU_PROFILE['proc_scan_max'], 'GPU_PROC_SCAN_LIMIT')
            try: gpu_parse_stat(gpu_read(Path(entry.path) / 'stat', GPU_PROFILE['proc_stat_bytes_max']))
            except (FileNotFoundError, ProcessLookupError): pass
    return {'proc_entries': count, 'verified_before_child': True,
            'clock_ticks_per_second': os.sysconf('SC_CLK_TCK'), 'page_size': os.sysconf('SC_PAGE_SIZE')}


def gpu_child_main(binding, script, work, inputs, input_attestation, resource_attestation):
    started = time.monotonic(); cpu_started = time.process_time()
    p = GPU_PROFILE
    def lower(kind, soft, hard):
        a, b = resource.getrlimit(kind)
        cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
        hard = cap(b, hard); resource.setrlimit(kind, (min(cap(a, soft), hard), hard))
        return list(resource.getrlimit(kind))
    limits = {'CPU': lower(resource.RLIMIT_CPU, p['cpu_soft_seconds'], p['cpu_hard_seconds']),
              'AS': list(resource.getrlimit(resource.RLIMIT_AS)),
              'FSIZE': lower(resource.RLIMIT_FSIZE, p['file_bytes'], p['file_bytes']),
              'NOFILE': lower(resource.RLIMIT_NOFILE, p['nofile'], p['nofile']),
              'CORE': lower(resource.RLIMIT_CORE, 0, 0)}
    affinity = sorted(os.sched_getaffinity(0))
    gpu_require(len(affinity) >= p['affinity_count'], 'GPU_CPU_AFFINITY_UNAVAILABLE')
    os.sched_setaffinity(0, set(affinity[:p['affinity_count']]))
    if os.nice(0) < p['nice']: os.nice(p['nice'] - os.nice(0))
    record = {'schema': 'hepta-private-gpu-resources-v1', 'profile': p,
              'binding': binding, 'actual_rlimits': limits, 'affinity': sorted(os.sched_getaffinity(0)),
              'nice': os.nice(0), 'pid': os.getpid(), 'python': sys.version,
              'cgroup_enforced_by_this_runner': False, 'torch_import_attempts': 0,
              'torch_import_returned': 0, 'scientific_source_entered': False,
              'scientific_source_returned': False, 'phase': 'before_instance_admission'}
    target = Path(work) / resource_attestation
    gpu_atomic(target, record)
    torch = None
    try:
        # Never raise an inherited limit. Unsupported finite CUDA VA limits
        # are rejected before importing Torch.
        gpu_require(limits['AS'] == [resource.RLIM_INFINITY, resource.RLIM_INFINITY], 'GPU_UNBOUNDED_INHERITED_VA_REQUIRED')
        record['instance_before'] = gpu_instance_observation()
        record['self_group_accounting_probe'] = gpu_sample_group(os.getpid())
        record['phase'] = 'before_torch'; gpu_atomic(target, record)
        os.environ.update(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                          TOKENIZERS_PARALLELISM='false')
        visible = os.environ.get('CUDA_VISIBLE_DEVICES')
        gpu_require(visible is None or len(visible.encode()) <= 256, 'GPU_DEVICE_MASK_CAP')
        record['inherited_cuda_visible_devices_sha256'] = None if visible is None else hashlib.sha256(visible.encode()).hexdigest()
        gpu_require(visible in (None, '0', '0,1'), 'KAGGLE_INHERITED_DEVICE_MASK_UNSUPPORTED')
        os.environ['CUDA_VISIBLE_DEVICES'] = '0'
        record['cuda_device_mask_overridden'] = visible != '0'
        record['child_cuda_visible_devices'] = '0'
        record['device_mask_scope'] = 'narrow this newly-owned batch child only; not a system or other-task change'
        record['torch_import_attempts'] += 1; gpu_atomic(target, record)
        import torch as torch_module
        torch = torch_module; record['torch_import_returned'] += 1
        gpu_require(torch.version.hip is None and isinstance(torch.version.cuda, str)
                    and torch.cuda.is_available() and torch.cuda.device_count() == 1, 'GPU_CUDA_DEVICE_CONTRACT')
        props = torch.cuda.get_device_properties(0)
        free, total = torch.cuda.mem_get_info(0)
        gpu_require(props.name in p['gpu_names'] and (props.major, props.minor) == (7, 5)
                    and total == props.total_memory and total >= p['gpu_total_min_bytes']
                    and free >= p['gpu_free_min_bytes'], 'GPU_T4_CAPACITY')
        fraction = p['torch_allocator_limit_bytes'] / total
        torch.cuda.set_per_process_memory_fraction(fraction, 0)
        torch.cuda.reset_peak_memory_stats(0)
        record['gpu'] = {'name': props.name, 'major': props.major, 'minor': props.minor,
                         'total_bytes': total, 'free_before_bytes': free,
                         'allocator_fraction_requested': fraction,
                         'allocator_budget_is_not_all_driver_allocations': True}
        record['torch_version'] = str(torch.__version__); record['cuda_version'] = str(torch.version.cuda)
        os.environ['HEPTA_PRIVATE_INPUT_ROOT'] = str(inputs)
        os.environ['HEPTA_PRIVATE_INPUT_ATTESTATION'] = str(input_attestation)
        record['phase'] = 'science'; record['scientific_source_entered'] = True
        gpu_atomic(target, record)
        sys.argv = [script]; runpy.run_path(script, run_name='__main__')
        record['scientific_source_returned'] = True
    except BaseException as exc:
        record['failure_class'] = type(exc).__name__
        raise
    finally:
        try:
            if torch is not None and torch.cuda.is_initialized():
                torch.cuda.synchronize(0)
                record['torch_peak_allocated_bytes'] = torch.cuda.max_memory_allocated(0)
                record['torch_peak_reserved_bytes'] = torch.cuda.max_memory_reserved(0)
                gpu_require(max(record['torch_peak_allocated_bytes'], record['torch_peak_reserved_bytes'])
                            <= p['torch_allocator_limit_bytes'], 'GPU_ALLOCATOR_PEAK_LIMIT')
            if record.get('scientific_source_returned'):
                record['instance_after'] = gpu_instance_observation(admission=False)
                gpu_require(record['instance_before'] == record['instance_after']
                            or (record['instance_before']['kind'] == record['instance_after']['kind']
                                and record['instance_before']['finite_ancestor_memory_max'] == record['instance_after']['finite_ancestor_memory_max']
                                and record['instance_before']['memory']['MemTotal'] == record['instance_after']['memory']['MemTotal']),
                            'GPU_INSTANCE_CAPACITY_CHANGED')
        except BaseException as exc:
            record['finalization_failure_class'] = type(exc).__name__
            raise
        finally:
            record['phase'] = 'final'
            record['self_cpu_seconds_before_receipt'] = time.process_time() - cpu_started
            record['self_peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            record['wall_seconds_before_receipt'] = time.monotonic() - started
            record['reaped_child_cpu_seconds_before_receipt'] = sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])
            gpu_atomic(target, record)
