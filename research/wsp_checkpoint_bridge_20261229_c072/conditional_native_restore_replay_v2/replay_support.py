"""Known historical replay only: immutable inputs and existing host contract."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time

KNOWN_HISTORICAL_REPLAY = True
BASE = Path('/home/qian/hepta-hia-release-e8e4620c-270d-r3')
BINARY = BASE / 'bin/hepta-runtime'
CONFIG = BASE / 'binary-readiness-v1/ordinary-stdio/runtime.json'
WORKSPACE = BASE / 'binary-readiness-v1/ordinary-stdio/workspace'
STATE = BASE / 'binary-readiness-v1/ordinary-stdio/state'
TASK = WORKSPACE / 'c072-conditional-native-restore-20261230-v2'
INPUTS = TASK / 'inputs'
OUTPUT = TASK / 'output'
BINARY_SHA = 'ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664'
CONFIG_SHA = '8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134'
CHILD_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
CANDIDATE_SHA = '39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68'
MAX64 = (1 << 64) - 1


def require(condition, code):
    if not condition:
        raise RuntimeError(code)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def parsed(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def finite_float(value):
        number = float(value)
        require(math.isfinite(number), 'NONFINITE_JSON_NUMBER')
        return number
    return json.loads(raw, object_pairs_hook=unique, parse_float=finite_float,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))


def file_record(path, *, private=False):
    path = Path(path)
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, 'REGULAR_SINGLE_LINK_FILE_REQUIRED')
    if private:
        require(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o600,
                'PRIVATE_FILE_OWNER_MODE')
    return {'bytes': st.st_size, 'sha256': digest(path), 'uid': st.st_uid,
            'mode': stat.S_IMODE(st.st_mode), 'device': st.st_dev, 'inode': st.st_ino}


def save(name, value):
    path = OUTPUT / name
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False).encode() + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {'filename': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


class Journal:
    def __init__(self):
        fd = os.open(OUTPUT / 'EVENTS.public.ndjson',
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.stream = os.fdopen(fd, 'wb')
        self.sequence = 0
    def event(self, stage, **fields):
        self.sequence += 1
        record = {'sequence': self.sequence, 'at_unix_ns': time.time_ns(),
                  'stage': stage, 'known_historical_replay': True, **fields}
        self.stream.write(canonical(record) + b'\n')
        self.stream.flush()
        os.fsync(self.stream.fileno())
    def close(self):
        self.stream.close()


def same_config_processes(exclude=()):
    found = []
    for item in Path('/proc').iterdir():
        if not item.name.isdigit() or int(item.name) in exclude:
            continue
        try:
            if item.stat().st_uid != os.geteuid():
                continue
            argv = [x.decode('utf-8', 'replace') for x in
                    (item / 'cmdline').read_bytes().split(b'\0') if x]
            if str(CONFIG) in argv:
                found.append(int(item.name))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return sorted(found)


def cgroup():
    for line in Path('/proc/self/cgroup').read_text().splitlines():
        if line.startswith('0::'):
            root = Path('/sys/fs/cgroup') / line[3:].lstrip('/')
            return {key: (root / key).read_text().strip()
                    for key in ('cpu.max', 'memory.max', 'memory.peak', 'memory.events')}
    raise RuntimeError('SELF_CGROUP_UNAVAILABLE')


def resource_gate():
    observed = cgroup()
    quota, period = observed['cpu.max'].split()
    require(quota != 'max' and int(quota) == int(period) and int(period) > 0,
            'ONE_CPU_QUOTA_REQUIRED')
    require(int(observed['memory.max']) == 536870912, 'ORIGINAL_512_MIB_CGROUP_LIMIT_REQUIRED')
    require(int(observed['memory.peak']) <= 536870912, 'MEMORY_PEAK_EXCEEDED')
    events = dict(line.split() for line in observed['memory.events'].splitlines())
    require(int(events['oom']) == int(events['oom_kill']) == 0, 'OOM_EVENT')
    require(os.getpriority(os.PRIO_PROCESS, 0) >= 10, 'NICE_AT_LEAST_TEN_REQUIRED')
    return observed


def unchanged_identity(before, path):
    now = file_record(path)
    require(all(now[k] == before[k] for k in ('bytes', 'sha256', 'uid', 'mode', 'device', 'inode')),
            'PINNED_FILE_IDENTITY_CHANGED')
    return now
