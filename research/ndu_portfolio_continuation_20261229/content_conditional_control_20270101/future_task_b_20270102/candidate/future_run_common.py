"""Frozen I/O and observed resources for actual Task B owner collection."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import sys
import time


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path, expected=None, maximum=4*1024**2):
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), 'regular frozen file')
    before = path.stat()
    require(0 < before.st_size <= maximum, 'bounded frozen file')
    raw = path.read_bytes()
    after = path.stat()
    keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    require(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k)
        for k in keys), 'frozen file stable during read')
    require(expected is None or identity(raw) == expected, 'caller-pinned original file')
    return raw


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    require(len(raw) <= 4*1024**2, 'bounded immutable evidence')
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'wb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    require(Path(path).read_bytes() == raw, 'evidence byte readback')
    return identity(raw)


def snapshot(root, expected_freeze):
    raw = read(root/'SOURCE_FREEZE.json', maximum=262144)
    require(identity(raw)['sha256'] == expected_freeze, 'new complete collection source freeze')
    freeze = json.loads(raw)
    require(freeze['schema'] == 'hepta.future-owner-collection-source.v1', 'new task source schema')
    require(180 <= len(freeze['files']) <= 256, 'complete original plus candidate closure')
    observed = {}
    for row in freeze['files']:
        name = row['path']
        rel = PurePosixPath(name)
        require(not rel.is_absolute() and '..' not in rel.parts and name == rel.as_posix()
            and name not in observed, 'unique contained frozen path')
        path = root
        for part in rel.parts:
            path = path/part
            require(not path.is_symlink(), 'no frozen source parent symlink')
        observed[name] = identity(read(path, {k:row[k] for k in ('bytes', 'sha256')}))
    return observed


def impose(seconds):
    require(sys.platform == 'linux' and sys.byteorder == 'little', 'little-endian Linux')
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for name, limit in dict(AS=(16*1024**3,)*2, CPU=(seconds, seconds+5),
            FSIZE=(4*1024**2,)*2, NOFILE=(64, 64), CORE=(0, 0)).items():
        resource.setrlimit(getattr(resource, 'RLIMIT_'+name), limit)
    for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[name] = '1'
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
    sys.dont_write_bytecode = True


def resources():
    rows = [r.split(':', 2)[2] for r in Path('/proc/self/cgroup').read_text().splitlines()
            if r.startswith('0::')]
    require(len(rows) == 1 and rows[0].startswith('/') and '..' not in Path(rows[0]).parts,
            'one original cgroup v2')
    base = Path('/sys/fs/cgroup')/rows[0].lstrip('/')
    value = {k:(base/k).read_text().strip() for k in
             ('memory.max', 'memory.current', 'memory.events', 'cpu.max', 'pids.max')}
    try:
        value['cpuset.cpus.effective'] = (base/'cpuset.cpus.effective').read_text().strip()
    except FileNotFoundError:
        value['cpuset.cpus.effective'] = None
    cpu = value['cpu.max'].split()
    require(value['memory.max'] != 'max' and 0 < int(value['memory.max']) <= 2*1024**3,
            'actual H cgroup MemoryMax at most 2GiB')
    require(len(cpu) == 2 and cpu[0] != 'max' and 0 < int(cpu[0]) <= int(cpu[1]),
            'actual H cgroup at most one CPU quota')
    require(len(os.sched_getaffinity(0)) == 1, 'actual one CPU affinity')
    return dict(cgroup_path=str(base), values=value, affinity=sorted(os.sched_getaffinity(0)),
        rlimits={k:list(resource.getrlimit(getattr(resource, 'RLIMIT_'+k)))
                 for k in ('AS', 'CPU', 'FSIZE', 'NOFILE', 'CORE', 'NPROC')},
        euid=os.geteuid(), aggregate_unit_scope=True, exclusive_cpu_claim=False,
        atomic_snapshot=False)


class Effects:
    def __init__(self, output):
        self.output = output.resolve()
        self.forbidden_attempts = 0

    def audit(self, event, args):
        deny = event in {'subprocess.Popen', 'os.system', 'os.exec', 'os.fork',
                         'os.forkpty', 'os.posix_spawn'} or event.startswith((
                             'socket.connect', 'socket.bind', 'socket.send',
                             'socket.getaddrinfo', 'socket.__new__'))
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0]))
            if path.name.endswith('FUTURE.u8') or path.name.startswith('FUTURE.'):
                deny = True
            mode, flags = args[1:3]
            writing = (isinstance(mode, str) and any(x in mode for x in 'wax+')) or (
                isinstance(flags, int) and flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
            if writing and not path.resolve().is_relative_to(self.output):
                deny = True
        if deny:
            self.forbidden_attempts += 1
            raise RuntimeError('forbidden scientific external effect: '+event)


def numerical_environment(root):
    expected = json.loads(read(root/'inputs/ENVIRONMENT_BINDING.json'))
    import torch
    import numpy as np
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(sys.version == expected['environment']['python_full'] and
        str(torch.__version__) == expected['environment']['torch'] and
        np.__version__ == expected['environment']['numpy'] and torch.version.cuda is None,
        'same newly observed ROG CPU numerical environment')
    require(identity(read(Path(sys.executable).resolve(), maximum=16*1024**2)) ==
        expected['executable_identity'], 'same actual Python executable bytes')
    for name, row in expected['environment']['distribution_records'].items():
        dist = importlib.metadata.distribution(name)
        record = dist.read_text('RECORD')
        require(record is not None and dist.version == row['version'] and
            identity(record.encode())['sha256'] == row['record_sha256'], 'frozen distribution '+name)
    require(torch.__config__.show() == expected['environment']['torch_configuration'],
            'same CPU build and numerical backend configuration')
    require(torch.get_num_threads() == torch.get_num_interop_threads() == 1,
            'single Torch intra-op and inter-op threads')
    return torch, expected


def add_paths(root):
    repo = root/'original'
    natural = repo/'research/ndu_portfolio_continuation_20261229/natural_inputs'
    for path in (repo, natural, natural/'forward_process_interface_v1',
                 natural/'video_forward_owner_v1', root/'candidate'):
        sys.path.insert(0, str(path))
    return repo


def imported_closure(root, frozen):
    result = {}
    for name, module in list(sys.modules.items()):
        file = getattr(module, '__file__', None)
        if not file:
            continue
        path = Path(file).resolve()
        if path.is_relative_to(root):
            relative = str(path.relative_to(root))
            require(relative in frozen and path.suffix == '.py', 'every executed local module frozen')
            require(identity(read(path)) == frozen[relative], 'executed module identity')
            result[name] = dict(path=relative, **frozen[relative])
    return result
