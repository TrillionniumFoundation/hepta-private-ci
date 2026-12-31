"""Runtime resource and exact module origin checks after source preflight."""
import importlib
import os
from pathlib import Path
import platform
import resource
import sys


QUAL_MODULES = ('qb_limits', 'qb_wire', 'qb_cases', 'qb_io', 'qb_reference',
                'qb_checks', 'qb_admission', 'qb_run')


def resources():
    if sys.platform != 'linux' or sys.version_info < (3, 12):
        raise RuntimeError('LINUX_PYTHON_312_REQUIRED')
    if not sys.flags.dont_write_bytecode or not sys.flags.isolated:
        raise RuntimeError('ISOLATED_NO_BYTECODE_REQUIRED')
    forbidden = ('torch', 'numpy', 'jax', 'tensorflow')
    if any(name.split('.')[0] in forbidden for name in sys.modules):
        raise RuntimeError('UNEXPECTED_SCIENTIFIC_RUNTIME')
    affinity_before = sorted(os.sched_getaffinity(0))
    if not affinity_before:
        raise RuntimeError('EMPTY_AFFINITY')
    os.sched_setaffinity(0, {affinity_before[0]})
    cap = 268435456
    old_soft, old_hard = resource.getrlimit(resource.RLIMIT_AS)
    if old_hard != resource.RLIM_INFINITY and old_hard < cap:
        raise RuntimeError('AS_HARD_LIMIT_TOO_SMALL')
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    after = sorted(os.sched_getaffinity(0))
    if len(after) != 1 or resource.getrlimit(resource.RLIMIT_AS) != (cap, cap):
        raise RuntimeError('RESOURCE_LIMIT_READBACK')
    return {'python': platform.python_version(), 'python_executable': sys.executable,
        'platform': sys.platform, 'pid': os.getpid(), 'ppid': os.getppid(),
        'affinity_before': affinity_before, 'affinity_actual': after,
        'as_before': [old_soft, old_hard], 'as_actual': [cap, cap],
        'cpu_seconds_limit': [60, 65], 'file_size_limit': 2097152,
        'whole_tree_seconds': 90, 'provider_outer_seconds': 120,
        'aggregate_cgroup_memory_verified': False, 'aggregate_cgroup_memory_bytes': None,
        'fresh_child_processes_created_by_qualification': 0,
        'scientific_runtime_imports': 0}


def check_module(module, relative, source_root, rows):
    path = (source_root / relative).resolve(strict=True)
    if relative not in rows:
        raise RuntimeError('MODULE_NOT_IN_SOURCE_FREEZE')
    if Path(module.__file__).resolve(strict=True) != path:
        raise RuntimeError('MODULE_FILE_MISMATCH:' + module.__name__)
    if module.__spec__ is None or Path(module.__spec__.origin).resolve(strict=True) != path:
        raise RuntimeError('MODULE_SPEC_MISMATCH:' + module.__name__)
    if path.name == '__init__.py':
        locations = [Path(p).resolve(strict=True) for p in module.__path__]
        if locations != [path.parent]:
            raise RuntimeError('PACKAGE_SEARCH_PATH_MISMATCH')
    return {'module': module.__name__, 'relative_path': relative,
            'bytes': rows[relative]['bytes'], 'sha256': rows[relative]['sha256']}


def qualify_modules(source_root, rows):
    names = ['exact_finite_belief_qualification_v1'] + [
        'exact_finite_belief_qualification_v1.' + n for n in QUAL_MODULES]
    records = []
    for name in names:
        module = importlib.import_module(name)
        suffix = '__init__.py' if '.' not in name else name.rsplit('.', 1)[1] + '.py'
        records.append(check_module(module,
            'science_repo/exact_finite_belief_qualification_v1/' + suffix, source_root, rows))
    return records


def core_modules(source_root, rows):
    records = []
    modules = {}
    for suffix in ('', '.contract', '.exact_update'):
        name = 'exact_finite_belief_v1' + suffix
        module = importlib.import_module(name)
        relative = 'science_repo/exact_finite_belief_v1/' + (
            '__init__.py' if not suffix else suffix[1:] + '.py')
        records.append(check_module(module, relative, source_root, rows))
        modules[suffix] = module
    update_module = modules['.exact_update']
    contract_module = modules['.contract']
    for function, suffix in ((update_module.update, 'exact_update.py'),
                             (contract_module.admit, 'contract.py')):
        expected = source_root / 'science_repo/exact_finite_belief_v1' / suffix
        if Path(function.__code__.co_filename).resolve(strict=True) != expected.resolve(strict=True):
            raise RuntimeError('CORE_CODE_ORIGIN_MISMATCH')
    return update_module, contract_module, records
