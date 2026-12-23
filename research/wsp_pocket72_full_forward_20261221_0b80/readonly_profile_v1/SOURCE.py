"""Bounded metadata observation only: no model/GPU import or admission grant."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import sys
import time

EVENT = 'wsp0b80-pocket72-readonly-profile-v1'
PYTHON_ROOT = Path('/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202')
SITE = PYTHON_ROOT / 'lib/python3.14/site-packages'
RUNTIME = Path('/home/alex/.local/share/heptatrader/laya-resident/releases/08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223')
GUARD_ROOT = Path('/home/alex/.local/share/heptatrader/laya-guard/releases/d0cd7ea3c18b9eaef9c28559a812785830c042f0fa829b7b29db67895890d9e1')
GUARD_CONFIG = Path('/home/alex/.config/heptatrader-laya-resident/279493d0ea9c4b0a2244c20c85b8743daaf4a82c77284b93db3ee34716f1a9e0.json')
GUARD_SHA = 'b6760d5a84266efc7e70e174a4b87139763fc59d824f6b42839cfb172b5334e0'
EXPECTED = {'torch': '2.13.0+rocm7.14.0', 'transformers': '5.20.2',
            'numpy': '2.4.1', 'safetensors': '0.8.0', 'tokenizers': '0.23.1'}
CODE_BLOBS = {'common.py': '45b5e2a43d437cb50e4ac41320c4c18181749cda',
              'revisions.py': '85a31f3d4bf902b9c9cde4d22787eb3618510f29',
              '__init__.py': 'ba200d91f214e062ea7b0c86c47d1caf89ef8298'}
LEDGER = {'regular_reads': 0, 'proc_reads': 0, 'bytes_returned': 0,
          'single_link_fd_opens': 0, 'package_directory_entries': 0}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, cap, *, dynamic=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), 'REGULAR_OR_PROC_FILE_REQUIRED')
        if not dynamic:
            need(before.st_nlink == 1 and before.st_size <= cap, 'BOUNDED_SINGLE_LINK_FILE')
            LEDGER['single_link_fd_opens'] += 1
        remaining = (2 << 20) - LEDGER['bytes_returned']
        need(remaining > 0, 'TOTAL_READ_CAP')
        take = min(cap, remaining)
        raw = os.read(fd, take + 1)
        LEDGER['bytes_returned'] += len(raw)
        LEDGER['proc_reads' if dynamic else 'regular_reads'] += 1
        need(len(raw) <= take, 'READ_CAP_EXCEEDED')
        after = os.fstat(fd)
        if not dynamic:
            need(len(raw) == before.st_size and
                 (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                 (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                 'REGULAR_INPUT_CHANGED_OR_SHORT_READ')
        return raw
    finally:
        os.close(fd)


def package_metadata():
    names = []
    with os.scandir(SITE) as entries:
        for item in entries:
            LEDGER['package_directory_entries'] += 1
            need(LEDGER['package_directory_entries'] <= 4096, 'SITE_ENTRY_CAP')
            if item.name.endswith('.dist-info'):
                names.append(item.name)
    result = {}
    for package, version in EXPECTED.items():
        matches = [x for x in names if x.startswith(package + '-')]
        need(len(matches) == 1, 'SINGLE_DISTRIBUTION:' + package)
        raw = read(SITE / matches[0] / 'METADATA', 256 << 10)
        text = raw.decode('utf-8')
        header = text.partition('\n\n')[0]
        versions = re.findall(r'^Version: ([^\r\n]+)$', header, flags=re.M)
        need(len(versions) == 1, 'VERSION_HEADER:' + package)
        result[package] = {'observed_version': versions[0], 'expected_version': version,
                           'version_matches': versions[0] == version,
                           'metadata_sha256': digest(raw), 'metadata_bytes': len(raw)}
    return result


def observe():
    need(os.getuid() == os.geteuid() == 1000 and platform.machine() == 'x86_64', 'OWNER_ABI')
    need(Path(sys.prefix) == PYTHON_ROOT and sys.version_info[:3] == (3, 14, 4), 'PYTHON_PROFILE')
    need('torch' not in sys.modules and 'numpy' not in sys.modules, 'NO_NUMERIC_IMPORTS')
    config_raw = read(GUARD_CONFIG, 65536)
    need(digest(config_raw) == GUARD_SHA, 'ORIGINAL_GUARD_CONFIG_PIN')
    config = json.loads(config_raw)
    guard_code = {}
    for name, expected in config['guard_files_sha256'].items():
        need(Path(name).name == name, 'GUARD_SOURCE_BASENAME')
        raw = read(GUARD_ROOT / 'historical_training' / name, 131072)
        guard_code[name] = {'bytes': len(raw), 'sha256': digest(raw), 'expected_sha256': expected,
                            'matches': digest(raw) == expected}
    package_init = GUARD_ROOT / 'historical_training/__init__.py'
    guard_package = {'init_exists': os.path.lexists(package_init)}
    if guard_package['init_exists']:
        raw = read(package_init, 131072)
        guard_package.update(bytes=len(raw), sha256=digest(raw))
    packages = package_metadata()
    code = {}
    for name, expected in CODE_BLOBS.items():
        raw = read(SITE / 'laya' / name, 131072)
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        code[name] = {'bytes': len(raw), 'sha256': digest(raw), 'git_blob': blob,
                      'expected_git_blob': expected, 'matches': blob == expected}
    original_raw = read(config['original_config'], 65536)
    need(digest(original_raw) == config['original_config_sha256'], 'ORIGINAL_CONFIG_PIN')
    original = json.loads(original_raw)
    need(original['runtime_directory'] == str(RUNTIME) and
         original['python'] == str(PYTHON_ROOT / 'bin/python'), 'CONFIGURED_RUNTIME_PROFILE')
    actual_source = {}
    for name in ('model.py', 'resident_model.py', 'tokenizer.py', 'integrity.py', 'resident_hip_runtime.py'):
        relative = 'learn/laya_cell/' + name
        raw = read(RUNTIME / relative, 131072)
        actual_source[name] = {'bytes': len(raw), 'sha256': digest(raw),
                               'expected_sha256': original['runtime_sha256'][relative],
                               'matches': digest(raw) == original['runtime_sha256'][relative]}
    memory = {}
    for line in read(Path('/proc/meminfo'), 16384, dynamic=True).decode().splitlines():
        fields = line.split()
        if fields and fields[0].rstrip(':') in ('MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'):
            need(len(fields) == 3 and fields[2] == 'kB' and fields[1].isdecimal(), 'MEMINFO')
            memory[fields[0].rstrip(':')] = int(fields[1]) * 1024
    need(set(memory) == {'MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'}, 'MEMINFO_KEYS')
    lines = [s for s in read(Path('/proc/pressure/memory'), 16384, dynamic=True).decode().splitlines()
             if s.startswith('full ')]
    need(len(lines) == 1, 'FULL_PSI')
    values = dict(part.split('=', 1) for part in lines[0].split()[1:])
    pressure = {key: float(values[key]) for key in ('avg10', 'avg60')}
    need(all(math.isfinite(v) and 0 <= v <= 100 for v in pressure.values()), 'PSI_RANGE')
    held = os.path.lexists(config['manual_hold_path'])
    lock = Path(config['state_root']) / 'heavy-worker.lock'
    fd = os.open(lock, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == 1000 and info.st_nlink == 1,
             'ORIGINAL_LEASE_METADATA')
        target = (os.major(info.st_dev), os.minor(info.st_dev), info.st_ino)
    finally:
        os.close(fd)
    own_flocks = 0
    for line in read(Path('/proc/locks'), 128 << 10, dynamic=True).decode().splitlines():
        parts = line.split()
        if '->' in parts or 'FLOCK' not in parts:
            continue
        for value in parts:
            if re.fullmatch(r'[0-9a-fA-F]+:[0-9a-fA-F]+:[0-9]+', value):
                a, b, c = value.split(':')
                own_flocks += (int(a, 16), int(b, 16), int(c)) == target
    plan_raw = read(Path(config['value_priority']['plan_path']), 512 << 10)
    need(digest(plan_raw) == config['value_priority']['plan_sha256'], 'VALUE_PRIORITY_PLAN_PIN')
    plan = json.loads(plan_raw);now = time.time_ns() // 1000000
    need(type(plan['input_start_ms']) is int and type(plan['input_end_ms']) is int, 'PLAN_WINDOW_TYPES')
    resource_conditions = {'manual_hold_absent': not held,
                           'available_memory_at_least_8GiB': memory['MemAvailable'] >= 8 << 30,
                           'full_psi_avg10_at_most_1': pressure['avg10'] <= 1.0,
                           'full_psi_avg60_at_most_0_1': pressure['avg60'] <= 0.1,
                           'no_existing_flock_observed': own_flocks == 0}
    need('torch' not in sys.modules and 'numpy' not in sys.modules, 'NO_NUMERIC_IMPORTS_AT_END')
    return {'event': EVENT, 'metadata_complete': True, 'at_ms': now,
            'python_version': platform.python_version(), 'packages': packages,
            'laya_code': code, 'configured_release_source': actual_source,
            'guard_code': guard_code, 'guard_package': guard_package,
            'memory_bytes': memory, 'full_memory_psi': pressure,
            'resource_condition_snapshot': resource_conditions,
            'value_priority_plan_outside_window': not plan['input_start_ms'] <= now < plan['input_end_ms'],
            'value_priority_journal_body_read': False, 'heavy_lease_acquired': False,
            'admission_granted': False, 'atomic_across_files': False,
            'GPU_architecture_or_library_runtime_observed': False,
            'actual_guard_recheck_and_lease_required_in_execution': True,
            'new_model_imports': 0, 'new_model_forwards': 0, 'production_writes': 0,
            'broker_or_socket_operations': 0, 'ledger': dict(LEDGER)}


def main():
    start, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('WALL_CAP')))
    signal.alarm(5)
    passed = False
    try:
        protocol_raw = sys.stdin.buffer.read(8193)
        need(len(protocol_raw) <= 8192 and len(sys.argv) == 2 and digest(protocol_raw) == sys.argv[1], 'PROTOCOL_ARG')
        protocol = json.loads(protocol_raw)
        source = sys.orig_argv[sys.orig_argv.index('-c') + 1].encode()
        need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_APPROVED_ONCE' and
             digest(source) == protocol['source_sha256'] and
             len(source) == protocol['source_bytes'], 'ACTUAL_C_SOURCE_BINDING')
        result = observe();passed = True
    except BaseException as exc:
        result = {'event': EVENT, 'metadata_complete': False, 'error_type': type(exc).__name__,
                  'error': str(exc)[:200], 'ledger': dict(LEDGER), 'no_retry': True,
                  'model_forwards': 0, 'admission_granted': False}
    try:
        result.update(process_CPU_before_terminal=time.process_time(),
                      main_CPU_before_terminal=time.process_time()-cpu,
                      wall_before_terminal=time.monotonic()-start,
                      peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        raw = json.dumps(result, sort_keys=True, allow_nan=False) + '\n'
        need(len(raw.encode()) <= 32768, 'STDOUT_CAP')
        print(raw, end='', flush=True)
        need(time.process_time() < 3 and time.monotonic()-start < 5, 'POST_FLUSH_RESOURCE_GATE')
    finally:
        signal.alarm(0)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
