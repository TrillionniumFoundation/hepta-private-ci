"""V8 transport primitives. Importing this module starts no native operation."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import time

ROOT = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v3')
OLD_ROOT = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
V7 = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v7')
OLD_SOURCE = Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1/SOURCE-AFTER.json')
BINARY = Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target/debug/hepta-learning-research')
CARGO = '/home/qian-qi/.cargo/bin/cargo'
JUST = '/home/qian-qi/.cargo/bin/just'
BASE = 'ea53b42d2a323f399a8ac65b45a9e23bf3acd3e1'
V7_SOURCE_SHA = '1c507992f9e3349c0fb042ef2f103fd00746a334ed1a4538520327a3d6a83858'
V7_POSTFIX_SHA = 'fcbfb40431473e22e6e351e4afb8ce84410fd27c2cdf812ccded21772604923f'
V7_BINARY_SHA = '4509a6c17e9fe6b9a28aa14af38854fffaf2738bc46f83bd8ee3691776beeb88'
OLD_SOURCE_SHA = 'cf80270d593ca7ea3cd63991dadadacf59c0773d2c574f92ce31ec43a6599460'
CRATES = ['codex-hepta-agentd', 'codex-hepta-contracts', 'codex-hepta-memory', 'codex-hepta-learning-ledger']
HELD_TEST = 'fixed_bootstrap_blocks_task_import_until_complete_header_and_eof'
PYTHON = '/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-py313/bin/python'


def require(value, reason):
    if not value:
        raise ValueError(reason)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'duplicate JSON key: ' + key)
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda v: require(False, 'nonfinite JSON: ' + v))


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def safe_name(name):
    require(isinstance(name, str) and name and str(PurePosixPath(name)) == name
            and not name.startswith('/') and not any(x in {'..', '.'} for x in name.split('/'))
            and '\\' not in name and '\x00' not in name, 'exact relative source name')
    return name


def identity(fd):
    st = os.fstat(fd)
    return [st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def read(path, cap=32 * 1024 * 1024):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = identity(stream.fileno())
        require(stat.S_ISREG(before[2]) and before[3] <= cap, 'bounded regular file: ' + str(path))
        raw = stream.read(cap + 1)
        require(len(raw) <= cap and identity(stream.fileno()) == before, 'file changed during read')
        return raw


def pinned(path, digest, cap=32 * 1024 * 1024):
    raw = read(path, cap)
    require(sha(raw) == digest, 'original SHA mismatch: ' + str(path))
    return raw


def save(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        require(stream.write(raw) == len(raw), 'complete original archive')
        stream.flush()
        os.fsync(stream.fileno())


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def source_path(root, name):
    path = root / safe_name(name)
    require(root.is_dir() and not root.is_symlink(), 'owned source root')
    for parent in path.parents:
        if parent == root:
            break
        require(not parent.is_symlink(), 'source ancestor symlink: ' + str(parent))
    return path


def snapshot(root, names):
    return {name: sha(read(source_path(root, name))) for name in sorted(names)}


def environment():
    value = os.environ.copy()
    value.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',
                 CARGO_BUILD_JOBS='2', CARGO_NET_OFFLINE='true', CARGO_TERM_COLOR='never', NO_COLOR='1',
                 RUST_MIN_STACK='8388608', NEXTEST_PROFILE='local',
                 CARGO_TARGET_DIR=str(BINARY.parents[1]))
    return value


def command(argv, directory, label, cwd=ROOT / 'codex-rs', env=None):
    """Keep the same child until terminal; no timeout, kill, or automatic retry."""
    save(directory / (label + '-INTENT.json'), encode({'argv': argv, 'cwd': str(cwd), 'automatic_retry': False}))
    start = time.perf_counter_ns()
    errors = []
    with (directory / (label + '.stdout')).open('xb') as stdout, (directory / (label + '.stderr')).open('xb') as stderr:
        child = subprocess.Popen(argv, cwd=cwd, env=environment() if env is None else env, stdout=stdout, stderr=stderr)
        try:
            save(directory / (label + '-STARTED.json'), encode({'pid': child.pid, 'terminal_observed': False}))
        except Exception as error:
            errors.append({'phase': 'started archive', 'error': repr(error)})
        code = child.wait()
        for stream in (stdout, stderr):
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except Exception as error:
                errors.append({'phase': 'stream fsync', 'error': repr(error)})
    result = {'argv': argv, 'cwd': str(cwd), 'pid': child.pid, 'returncode': code,
              'wall_ns': time.perf_counter_ns() - start, 'archive_errors': errors, 'logs': {}}
    for suffix in ('.stdout', '.stderr'):
        path = directory / (label + suffix)
        raw = read(path, 256 * 1024 * 1024)
        result['logs'][path.name] = {'bytes': len(raw), 'sha256': sha(raw)}
    save(directory / (label + '-RETURN.json'), encode(result))
    print(json.dumps({'phase': label, **result}), flush=True)
    return result


def successful(result):
    return result['returncode'] == 0 and not result['archive_errors']


def full_file_row(root, name):
    path = source_path(root, name)
    raw = read(path)
    return {'path': name, 'bytes': len(raw), 'sha256': sha(raw),
            'mode': stat.S_IMODE(path.stat().st_mode), 'data_base64': base64.b64encode(raw).decode()}
