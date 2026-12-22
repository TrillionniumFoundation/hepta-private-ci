"""Original Pocket guard and lease policy. No policy edits or service actions."""
import fcntl
import importlib
import os
from pathlib import Path
import stat
import sys
import time


def originals(io, protocol):
    paths = protocol['original_paths']
    config = io.parse(io.read_bound(paths['guard_config'], protocol['guard_config_pin']))
    guard_root, runtime = Path(paths['guard']), Path(paths['runtime'])
    for name, digest in config['guard_files_sha256'].items():
        io.need(Path(name).name == name, 'GUARD_BASENAME')
        io.read_bound(guard_root/'historical_training'/name, {'sha256': digest}, 131072)
    io.read_bound(guard_root/'historical_training/__init__.py',
                  {'bytes': 0, 'sha256': protocol['empty_sha256']}, 0)
    original = io.parse(io.read_bound(config['original_config'],
                                     {'sha256': config['original_config_sha256']}))
    io.need(original['runtime_directory'] == str(runtime) and
            original['python'] == paths['python'] and
            original['base_directory'] == paths['base'], 'ORIGINAL_RUNTIME_SELECTION')
    # Pin these dependencies before the original module imports. The original
    # guard subsequently verifies its full runtime inventory without changes.
    for name in ('learn/laya_cell/__init__.py', 'learn/laya_cell/integrity.py',
                 'learn/laya_cell/resident_hip_runtime.py', 'learn/sandbox.py'):
        io.read_bound(runtime/name, {'sha256': original['runtime_sha256'][name]}, 131072)
    io.need('torch' not in sys.modules and 'numpy' not in sys.modules, 'NO_GPU_IMPORT_PRE_ADMISSION')
    sys.path[:0] = [str(guard_root), str(runtime/'learn'), str(runtime/'scripts')]
    guard = importlib.import_module('historical_training.resident_resource_guard')
    priority = importlib.import_module('historical_training.value_priority_admission')
    hip = importlib.import_module('laya_cell.resident_hip_runtime')
    for module, expected in ((guard, guard_root/'historical_training/resident_resource_guard.py'),
                             (priority, guard_root/'historical_training/value_priority_admission.py'),
                             (hip, runtime/'learn/laya_cell/resident_hip_runtime.py')):
        io.need(Path(module.__file__).resolve() == expected, 'ORIGINAL_IMPORT_ORIGIN')
    io.need(guard.verify_config(config) == original, 'ORIGINAL_CONFIG_CHANGED')
    hip.check_guard_selection(original, original)
    io.need('torch' not in sys.modules and 'numpy' not in sys.modules, 'GUARD_IMPORTED_GPU_PACKAGE')
    return config, original, guard, priority, hip


def historical_priority(config, priority, now):
    # Additional scope restriction, never weaker than the original policy:
    # this saved-input replay is refused inside the pinned priority window.
    # _load_pinned reads its manifest and directory metadata, no journal body.
    plan, _folder = priority._load_pinned(config['value_priority'])
    if not (type(plan['input_end_ms']) is int and now >= plan['input_end_ms']):
        return True, 'SAVED_REPLAY_REQUIRES_ENDED_PRIORITY_WINDOW', {'scope_gate': True}
    return priority.decision(config['value_priority'], 'trainer', now)


def resident_checks(io, original):
    resident = importlib.import_module('laya_cell.resident')
    io.need(Path(resident.__file__).resolve() ==
            Path(original['runtime_directory'])/'learn/laya_cell/resident.py', 'RESIDENT_IMPORT_ORIGIN')
    resident.config_check(original)
    # Original read-only systemctl check, at most one child with its original
    # five-second timeout. This does not stop, restart or enable any service.
    resident.bootstrap_still_off()
    io.need('torch' not in sys.modules and 'numpy' not in sys.modules,
            'RESIDENT_CONFIG_CHECK_IMPORTED_NUMERIC_PACKAGE')


def assessment(config, guard, priority):
    # Same historical trainer resource branch as the original capture. This
    # role name does not authorize training, live quotes or prospective trials.
    now = int(time.time()*1000)
    manual = os.path.lexists(config['manual_hold_path'])
    if not manual:
        held, reason, proof = historical_priority(config, priority, now)
        if held:
            return {'admit_new_worker': False, 'reasons': [reason],
                    'value_priority_evidence': proof, 'at_ms': now}
    report = guard.assess_resources(guard.parse_meminfo(Path('/proc/meminfo').read_text()),
                                   guard.parse_full_psi(Path('/proc/pressure/memory').read_text()),
                                   now, manual, role='trainer')
    report.update(admission_scope='HISTORICAL_TRAINING_RESOURCES_ONLY',
                  actual_training_steps=0, fresh_original_live_source_proven=False,
                  broker_queries_sent=0)
    if report['admit_new_worker']:
        held, reason, proof = historical_priority(config, priority, int(time.time()*1000))
        report['value_priority_evidence'] = proof
        if held:
            report['admit_new_worker'] = False
            report['reasons'].append(reason)
    return report


def cgroup(io):
    entries = Path('/proc/self/cgroup').read_text().splitlines()
    io.need(len(entries) == 1 and entries[0].startswith('0::/'), 'UNIFIED_CGROUP_REQUIRED')
    root = Path('/sys/fs/cgroup')/entries[0][3:].lstrip('/')
    io.need(root.resolve(strict=True) == root and
            root.is_relative_to('/sys/fs/cgroup'), 'CGROUP_CANONICAL')
    memory = (root/'memory.max').read_text().strip()
    cpu = (root/'cpu.max').read_text().split()
    io.need(memory.isdecimal() and 0 < int(memory) <= 6*1024**3 and
            len(cpu) == 2 and cpu[0].isdecimal() and cpu[1].isdecimal() and
            int(cpu[1]) > 0 and 0 < int(cpu[0]) <= 2*int(cpu[1]),
            'ACTUAL_6GIB_2CPU_CGROUP_REQUIRED')
    return {'path': str(root), 'memory_max': int(memory), 'cpu_max': cpu,
            'kernel_files_observed': True}


def prove_lease(io, descriptor, path):
    path = Path(path)
    io.need(path.resolve(strict=True) == path, 'ORIGINAL_LEASE_REDIRECTED')
    held = os.fstat(descriptor)
    io.need(stat.S_ISREG(held.st_mode) and held.st_uid == os.geteuid() and
            held.st_nlink == 1 and not held.st_mode & 0o077 and
            io.stamp(held) == io.stamp(path.lstat()), 'ORIGINAL_LEASE_IDENTITY')
    probe = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        io.need(io.stamp(os.fstat(probe)) == io.stamp(held), 'LEASE_PROBE_CHANGED')
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return io.stamp(held)
        fcntl.flock(probe, fcntl.LOCK_UN)
        raise ValueError('ORIGINAL_SHARED_LEASE_NOT_HELD')
    finally:
        os.close(probe)


def acquire_lease(io, path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd, prove_lease(io, fd, path)
    except BaseException:
        os.close(fd)
        raise
