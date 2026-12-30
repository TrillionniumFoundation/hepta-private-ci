"""Controlled historical artifact handoff only; no model or HIA quality calls."""
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import time

CONTROLLED_HISTORICAL_ARTIFACT_ONLY = True
BASE = Path('/home/qian/hepta-hia-release-e8e4620c-270d-r3')
BINARY = BASE / 'bin/hepta-runtime'
CONFIG = BASE / 'binary-readiness-v1/ordinary-stdio/runtime.json'
WORKSPACE = BASE / 'binary-readiness-v1/ordinary-stdio/workspace'
STATE = BASE / 'binary-readiness-v1/ordinary-stdio/state'
TASK = WORKSPACE / 'c072-controlled-fresh-recovery-20261230-v1'
INPUTS = TASK / 'inputs'
OUTPUT = TASK / 'output'
SOURCE = INPUTS / 'SOURCE_ADAPTER.safetensors'
BINARY_SHA = 'ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664'
CONFIG_SHA = '8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134'
CHILD_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
CANDIDATE_SHA = '39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68'
PARSER_LIMITS = {'RLIMIT_AS': 805306368, 'RLIMIT_CPU': 25, 'RLIMIT_NOFILE': 64,
                 'RLIMIT_CORE': 0, 'RLIMIT_FSIZE': 67108864}


def require(value, code):
    if not value:
        raise RuntimeError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def parsed(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, 'DUPLICATE_JSON_KEY')
            result[k] = v
        return result
    def number(s):
        v = float(s)
        require(math.isfinite(v), 'NONFINITE_JSON_NUMBER')
        return v
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def signature(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_file(path, cap=1048576, private=True):
    path = Path(path)
    require(path.resolve(strict=True) == path, 'SYMLINK_OR_NONCANONICAL_FILE')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                0 <= before.st_size <= cap, 'BOUNDED_SINGLE_LINK_REGULAR_FILE')
        if private:
            require(before.st_uid == os.geteuid() and stat.S_IMODE(before.st_mode) == 0o600,
                    'PRIVATE_FILE_OWNER_MODE')
        raw = stream.read(cap + 1)
        require(signature(before) == signature(os.fstat(stream.fileno())) and
                len(raw) == before.st_size, 'FILE_CHANGED_DURING_READ')
    return raw, {'bytes': len(raw), 'sha256': sha(raw), 'uid': before.st_uid,
                 'mode': stat.S_IMODE(before.st_mode), 'device': before.st_dev,
                 'inode': before.st_ino, 'mtime_ns': before.st_mtime_ns,
                 'ctime_ns': before.st_ctime_ns}


def file_record(path, private=False, cap=268435456):
    return read_file(path, cap=cap, private=private)[1]


def directory(path):
    st = Path(path).lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
            stat.S_IMODE(st.st_mode) == 0o700 and Path(path).resolve(strict=True) == Path(path),
            'PRIVATE_REAL_DIRECTORY_REQUIRED')


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def make_dir(path):
    Path(path).mkdir(mode=0o700, exist_ok=False)
    directory(path)
    fsync_dir(Path(path).parent)


def save(directory_path, name, value, cap=524288):
    require(Path(name).name == name, 'FLAT_OUTPUT_NAME_REQUIRED')
    raw = canonical(value) + b'\n'
    require(0 < cap <= 4194304 and len(raw) <= cap, 'PERSISTED_JSON_SIZE_LIMIT')
    path = Path(directory_path) / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_dir(directory_path)
    return {'filename': name, 'bytes': len(raw), 'sha256': sha(raw),
            'file_fsync_completed': True, 'parent_directory_fsync_completed': True}


def load_record(directory_path, name, expected=None):
    raw, record = read_file(Path(directory_path) / name, cap=524288)
    if expected is not None:
        require(record['bytes'] == expected['bytes'] and
                record['sha256'] == expected['sha256'], 'PERSISTED_RECORD_IDENTITY')
    return parsed(raw), record


class Journal:
    def __init__(self, directory_path, phase):
        self.directory, self.phase, self.sequence = Path(directory_path), phase, 0
        fd = os.open(self.directory / 'EVENTS.public.ndjson',
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.stream = os.fdopen(fd, 'wb')
        self.stream.flush()
        os.fsync(self.stream.fileno())
        fsync_dir(self.directory)
    def event(self, stage, **fields):
        self.sequence += 1
        raw = canonical({'sequence': self.sequence, 'at_unix_ns': time.time_ns(),
                         'stage': stage, 'phase': self.phase,
                         'controlled_historical_artifact_only': True, **fields}) + b'\n'
        require(self.stream.tell() + len(raw) <= 524288, 'EVENT_JOURNAL_CAP')
        self.stream.write(raw)
        self.stream.flush()
        os.fsync(self.stream.fileno())
    def close(self):
        self.stream.close()


def process_identity(pid):
    proc = Path('/proc') / str(pid)
    raw = (proc / 'stat').read_text()
    tail = raw[raw.rfind(')') + 2:].split()
    st = (proc / 'exe').stat()
    return {'pid': pid, 'start_ticks': int(tail[19]), 'process_group': int(tail[2]),
            'session': int(tail[3]), 'uid': proc.stat().st_uid,
            'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            'executable_sha256': digest(proc / 'exe'), 'executable_bytes': st.st_size}


def original_process_absent(identity):
    try:
        current = process_identity(identity['pid'])
    except (FileNotFoundError, ProcessLookupError):
        return True
    return (current['boot_id'], current['start_ticks']) != (identity['boot_id'], identity['start_ticks'])


def same_config_processes(exclude=()):
    found = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit() or int(proc.name) in exclude:
            continue
        try:
            if proc.stat().st_uid != os.geteuid():
                continue
            argv = [x.decode('utf-8', 'replace') for x in (proc/'cmdline').read_bytes().split(b'\0') if x]
            if str(CONFIG) in argv:
                found.append(int(proc.name))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return sorted(found)


def resource_gate():
    group = next(x[3:] for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
    root = Path('/sys/fs/cgroup') / group.lstrip('/')
    value = {k: (root/k).read_text().strip() for k in ('memory.max','memory.peak','memory.events','cpu.max')}
    q, period = value['cpu.max'].split()
    require(q != 'max' and int(q) == int(period) > 0, 'ONE_CPU_QUOTA')
    require(int(value['memory.max']) == 536870912 and int(value['memory.peak']) <= 536870912,
            'ORIGINAL_512_MIB_LIMIT')
    ev = dict(x.split() for x in value['memory.events'].splitlines())
    require(all(int(ev.get(k, 0)) == 0 for k in ('oom','oom_kill','oom_group_kill')), 'OOM_EVENT')
    require(os.getpriority(os.PRIO_PROCESS, 0) >= 10, 'NICE_AT_LEAST_TEN')
    require(len(os.sched_getaffinity(0)) == 1, 'ONE_CPU_AFFINITY')
    value['nice'] = os.getpriority(os.PRIO_PROCESS, 0)
    value['cpu_affinity_count'] = 1
    return value


def limits():
    before = {k: list(resource.getrlimit(getattr(resource,k))) for k in PARSER_LIMITS}
    for k, target in PARSER_LIMITS.items():
        require(before[k][1] == resource.RLIM_INFINITY or before[k][1] >= target,
                'INCOMPATIBLE_INHERITED_HARD_LIMIT_' + k)
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16777216,67108864))
    allowed = os.sched_getaffinity(0)
    require(bool(allowed), 'NO_ALLOWED_CPU')
    os.sched_setaffinity(0,{min(allowed)})
    after = {k: list(resource.getrlimit(getattr(resource,k))) for k in PARSER_LIMITS}
    return {'before': before, 'after': after, 'native_parser_own_limits_unchanged': PARSER_LIMITS}


def assert_coordinator(protocol_sha):
    rec, identity = load_record(OUTPUT, 'COORDINATOR.private.json')
    require(rec['protocol_sha256'] == protocol_sha and os.getppid() == rec['process']['pid'],
            'ORIGINAL_LIVE_COORDINATOR_REQUIRED')
    require(process_identity(os.getppid()) == rec['process'], 'COORDINATOR_IDENTITY_CHANGED')
    raw, lock_rec = read_file(OUTPUT/'coordinator.lock', cap=0)
    require(lock_rec == rec['lock_record'] and raw == b'', 'TASK_LOCK_IDENTITY')
    fd = os.open(OUTPUT/'coordinator.lock', os.O_RDONLY | os.O_NOFOLLOW)
    acquired = False
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except BlockingIOError:
            pass
        require(not acquired, 'ORIGINAL_COORDINATOR_TASK_LOCK_NOT_HELD')
    finally:
        if acquired:
            fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    return rec, identity
