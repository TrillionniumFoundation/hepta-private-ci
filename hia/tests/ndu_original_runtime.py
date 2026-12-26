"""Bounded I/O and child control for the two independent NDU reference stages.

Importing this module starts no process. The only child runner preserves the
inherited environment supplied by its caller and never raises an inherited
resource limit. Loader, linker and SDK closure remain separately unqualified.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import signal
import stat
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'hia/tests/fixtures/ndu_original_reference'
TARGET = 'x86_64-unknown-linux-gnu'
FSIZE_CAP = 128 * 1024 * 1024
CPU_CAP = 60
WALL_CAP = 60
REAP_SECONDS = 5
TOOL_BYTE_CAP = 1024 * 1024 * 1024
TOOL_FILE_CAP = 2048
TREE_FILE_CAP = 4096
SOURCE_MANIFEST_SHA256 = 'bcaaa965394c47b4ed9988b58a4b86940716dd5750070abf1d48ba6d2ea66cdb'
DEPENDENCY_MANIFEST_SHA256 = 'cd3fe06a3fcc2f4dd5cb4c818794af4ab0e8164d26af551073a270952c04c3a4'
RESOURCE_NAMES = ('RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_FSIZE', 'RLIMIT_NOFILE', 'RLIMIT_STACK')


def require(condition, message):
    if not condition:
        raise ValueError(message)


class StageCancelled(BaseException):
    """The outer controller requested immediate owned-child cleanup."""


def install_cancellation():
    def cancel(_signum, _frame):
        raise StageCancelled('NDU outer deadline cancelled the stage')
    signal.signal(signal.SIGTERM, cancel)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def no_link_parents(path):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'noncanonical file path')
    for parent in reversed(path.parents):
        require(stat.S_ISDIR(parent.lstat().st_mode), 'linked or non-directory path ancestor')


def identity(path, *, maximum=FSIZE_CAP, collect=False):
    path = Path(path)
    no_link_parents(path)
    initial = path.lstat()
    require(stat.S_ISREG(initial.st_mode) and initial.st_size <= maximum,
            'input must be a bounded, regular, non-linked file')
    result = hashlib.sha256()
    chunks = [] if collect else None
    count = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        require(stamp(os.fstat(stream.fileno())) == stamp(initial), 'input replaced before read')
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            require(count <= maximum, 'input exceeds its fixed byte bound')
            result.update(chunk)
            if collect:
                chunks.append(chunk)
        require(stamp(os.fstat(stream.fileno())) == stamp(initial), 'input changed during read')
    require(stamp(path.lstat()) == stamp(initial) and count == initial.st_size,
            'input changed or incomplete after read')
    value = {'path': str(path), 'bytes': count, 'sha256': result.hexdigest(), 'stamp': stamp(initial)}
    return (value, b''.join(chunks)) if collect else value


def check_identity(expected, *, collect=False):
    observed = identity(expected['path'], maximum=max(expected['bytes'], 1), collect=collect)
    info = observed[0] if collect else observed
    require(all(info[key] == expected[key] for key in ('bytes', 'sha256')), 'bound input identity differs')
    return observed


def write_bytes(path, raw):
    path = Path(path)
    no_link_parents(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(path, maximum=max(len(raw), 1))


def write_json(path, value):
    return write_bytes(path, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())


def safe_relative(spelling):
    require(type(spelling) is str and 0 < len(spelling) <= 1024, 'relative path type or length differs')
    path = PurePosixPath(spelling)
    require(not path.is_absolute() and str(path) == spelling and '..' not in path.parts
            and '.' not in path.parts and '\0' not in spelling and '\\' not in spelling,
            'noncanonical relative path')
    return path


def directory_files(root, *, cap=TREE_FILE_CAP):
    root = Path(root)
    no_link_parents(root)
    require(stat.S_ISDIR(root.lstat().st_mode), 'tree root is not a regular directory')
    pending, files, directories, count = [root], [], [], 0
    while pending:
        parent = pending.pop()
        names = []
        with os.scandir(parent) as entries:
            for entry in entries:
                count += 1
                require(count <= cap, 'tree enumeration exceeds the fixed entry bound')
                names.append(entry.name)
        directories.append(str(parent.relative_to(root)))
        for name in sorted(names):
            child = parent / name
            mode = child.lstat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(child)
            else:
                require(stat.S_ISREG(mode), 'linked or special tree member')
                files.append(str(child.relative_to(root)))
    return {'directories': sorted(directories), 'files': sorted(files)}


def snapshot(root):
    tree = directory_files(root)
    rows = {name: identity(Path(root) / name) for name in tree['files']}
    return {'tree': tree, 'files': rows}


def fixture_inputs():
    manifests = {}
    files = {}
    for name, expected in (
        ('source-manifest.json', SOURCE_MANIFEST_SHA256),
        ('dependency-source-manifest.json', DEPENDENCY_MANIFEST_SHA256),
    ):
        info, raw = identity(FIXTURE / name, maximum=256 * 1024, collect=True)
        require(info['sha256'] == expected, 'frozen fixture manifest differs')
        manifests[name] = json.loads(raw)
        files[str(FIXTURE / name)] = info
    source = manifests['source-manifest.json']
    require(source['schema'] == 'codex.hia.ndu-original-source-fixture.v1'
            and source['original_revision'] == '1f68ac4ac23b8b7a0b292f3a8f0a730066bd3bea'
            and source['original_tree'] == '084c0050ceda6f142ac5d62aa9719519e2b2f575'
            and source['original_product_file_count'] == 60 and source['reviewed_framing_file_count'] == 5
            and len(source['files']) == 65, 'frozen original source scope differs')
    dependencies = manifests['dependency-source-manifest.json']
    require(dependencies['schema'] == 'codex.hia.ndu-dependency-source-fixture.v1'
            and len(dependencies['files']) == 18, 'dependency source scope differs')
    stored, restored = set(), set()
    for row in source['files'] + dependencies['files']:
        relative = safe_relative(row['stored'])
        require(str(relative) not in stored, 'duplicate fixture file')
        stored.add(str(relative))
        info = identity(FIXTURE / relative, maximum=max(row['bytes'], 1))
        require(all(info[key] == row[key] for key in ('bytes', 'sha256')), 'frozen file differs')
        files[info['path']] = info
        if 'restore' in row:
            restore = str(safe_relative(row['restore']))
            require(restore not in restored and str(relative) == restore + '.txt', 'duplicate restore path')
            restored.add(restore)
    authority = identity(FIXTURE / 'original-source-authority.json', maximum=256 * 1024)
    files[authority['path']] = authority
    observed = directory_files(FIXTURE)
    require(set(observed['files']) == stored | set(manifests) | {'original-source-authority.json'},
            'unexpected or missing frozen fixture member')
    return {'manifests': manifests, 'files': files, 'tree': observed}


def restore_source(destination, admitted):
    destination = Path(destination)
    no_link_parents(destination)
    destination.mkdir(mode=0o700, exist_ok=False)
    restored = {}
    for row in admitted['manifests']['source-manifest.json']['files']:
        _, raw = check_identity(admitted['files'][str(FIXTURE / row['stored'])], collect=True)
        target = destination / safe_relative(row['restore'])
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        restored[row['restore']] = write_bytes(target, raw)
    require(len(restored) == 65 and directory_files(destination)['files'] == sorted(restored),
            'private original source restoration is incomplete')
    return snapshot(destination)


def environment_identity(environment):
    rows = []
    for name in sorted(environment):
        if name.startswith('CODEX_SANDBOX'):
            rows.append({'name': name, 'value_state': 'OPAQUE_INHERITED'})
        else:
            raw = os.fsencode(environment[name])
            rows.append({'name': name, 'bytes': len(raw), 'sha256': digest(raw)})
    return rows


def resource_snapshot():
    return {name: list(resource.getrlimit(getattr(resource, name))) for name in RESOURCE_NAMES}


def capped_pair(pair, maximum):
    return [maximum if value == resource.RLIM_INFINITY else min(value, maximum) for value in pair]


def tool_snapshot(rustc, *, include_cargo):
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64',
            'this current-candidate reference stage admits Linux x86-64 only')
    rustc = Path(rustc).resolve(strict=True)
    require(rustc.name == 'rustc' and rustc.parent.name == 'bin', 'actual rustc path required')
    root = rustc.parent.parent
    tools = {'rustc': identity(rustc), 'python': identity(Path(sys.executable).resolve(strict=True))}
    if include_cargo:
        tools['cargo'] = identity(rustc.with_name('cargo'))
    libraries, entries, total, count = {}, {}, 0, 0
    roots = [root / 'lib', root / 'lib/rustlib' / TARGET / 'lib']
    for directory in roots:
        no_link_parents(directory)
        require(stat.S_ISDIR(directory.lstat().st_mode), 'rust toolchain directory differs')
        names = []
        with os.scandir(directory) as children:
            for entry in children:
                count += 1
                require(count <= TOOL_FILE_CAP, 'toolchain enumeration exceeds its fixed bound')
                names.append(entry.name)
        for name in sorted(names):
            path = directory / name
            info = path.lstat()
            entries[str(path)] = {'mode': info.st_mode, 'stamp': stamp(info)}
            if stat.S_ISDIR(info.st_mode):
                continue
            require(stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode), 'special toolchain member')
            resolved = path.resolve(strict=True)
            require(resolved.is_relative_to(root), 'toolchain link escapes its admitted root')
            if stat.S_ISLNK(info.st_mode):
                entries[str(path)]['target'] = os.readlink(path)
            if str(resolved) not in libraries:
                item = identity(resolved, maximum=TOOL_BYTE_CAP)
                total += item['bytes']
                require(total <= TOOL_BYTE_CAP, 'toolchain libraries exceed the fixed byte bound')
                libraries[str(resolved)] = item
    require(any('/lib/rustlib/' + TARGET + '/lib/libstd-' in path for path in libraries)
            and any('/librustc_driver-' in path for path in libraries), 'incomplete Rust compiler/sysroot closure')
    return {'target': TARGET, 'tools': tools, 'entries': entries, 'libraries': libraries,
            'library_bytes': total, 'SDK_linker_loader_and_Python_runtime_fully_qualified': False}


def admit_prior_rustc_observation(value, rustc):
    """Bind the existing CI rustc stage; do not launch another version probe."""
    require(type(value) is dict and set(value) == {'path', 'sha256', 'version'},
            'complete existing rustc observation is required')
    observed = identity(Path(rustc).resolve(strict=True))
    require(value['path'] == observed['path'] and value['sha256'] == observed['sha256'],
            'existing rustc observation refers to another executable')
    version = value['version']
    require(type(version) is str and 0 < len(version) < 4096, 'rustc version record extent differs')
    lines = version.splitlines()
    require(lines[0] == 'rustc 1.96.0 (ac68faa20 2026-05-25)'
            and 'host: ' + TARGET in lines and 'release: 1.96.0' in lines
            and 'commit-date: 2026-05-25' in lines, 'original compiler version/host differs')
    return value


def candidate_record(path, expected_sha256):
    info, raw = identity(path, maximum=1024 * 1024, collect=True)
    require(info['sha256'] == expected_sha256, 'current candidate identity record changed')
    value = json.loads(raw)
    require(type(value) is dict and set(value) == {'source', 'files', 'source_files_sha256', 'manifest_sha256'},
            'existing complete CI candidate identity is required')
    paths = ('hia/toolchain.json', 'hia/joint_module_roles.json', 'hia/validate.py',
             'hia/validation_matrix.py', 'hia/consumer_manifest.py', 'hia/native_source_preparation.py',
             'codex-rs/Cargo.lock', 'codex-rs/rust-toolchain.toml')
    require(set(value['files']) == set(paths)
            and all(identity(ROOT / name)['sha256'] == value['files'][name] for name in paths),
            'reference candidate differs from current source/routing/lock')
    require(all(type(value[name]) is str and len(value[name]) == 64
                for name in ('source_files_sha256', 'manifest_sha256')), 'candidate tree inventory digest differs')
    return {'record': info, 'value': value}


def run_command(argv, name, *, cwd, environment, logs, stdin_path, started, deadline, commands):
    """Run once; on any failure kill the group once and reap at most once."""
    remaining = deadline - (time.monotonic() - started)
    require(remaining > 0, 'shared child-execution deadline exhausted')
    timeout = min(WALL_CAP, remaining)
    inherited = resource_snapshot()
    row = {'name': name, 'argv': [str(value) for value in argv], 'cwd': str(cwd),
           'wall_timeout_seconds': timeout, 'inherited_resource_limits': inherited,
           'child_limits_requested': {
               'RLIMIT_CPU': capped_pair(inherited['RLIMIT_CPU'], CPU_CAP),
               'RLIMIT_FSIZE': capped_pair(inherited['RLIMIT_FSIZE'], FSIZE_CAP)},
           'own_session_and_process_group': True, 'automatic_retry': False,
           'started': False, 'returncode': None, 'timeout': False,
           'post_SIGKILL_reap_seconds_maximum': REAP_SECONDS,
           'group_kill_attempts': 0, 'reap_attempts': 0,
           'primary_error': None, 'cleanup_error': None, 'reap_error': None,
           'postcheck_errors': [], 'process_group_absent_at_return': False}
    commands.append(row)
    output, error_path = Path(logs) / (name + '.stdout'), Path(logs) / (name + '.stderr')

    def error_record(error):
        return {'type': type(error).__name__, 'message': str(error)}

    def child_limits():
        signal.pthread_sigmask(signal.SIG_SETMASK, original_signal_mask)
        for limit, cap in (('RLIMIT_CPU', CPU_CAP), ('RLIMIT_FSIZE', FSIZE_CAP)):
            number = getattr(resource, limit)
            resource.setrlimit(number, tuple(capped_pair(resource.getrlimit(number), cap)))

    input_file, proc, primary = None, None, None
    cleanup_needed = False
    began = time.monotonic()
    try:
        if stdin_path is not None:
            row['stdin'] = identity(stdin_path)
            input_file = Path(stdin_path).open('rb')
        with output.open('xb') as out, error_path.open('xb') as err:
            # Deferring only SIGTERM until the returned child handle is stored
            # prevents cancellation between spawn and ownership registration.
            # The child restores the exact inherited mask before exec.
            original_signal_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
            try:
                proc = subprocess.Popen(row['argv'], cwd=cwd, env=environment,
                                        stdin=input_file if input_file is not None else subprocess.DEVNULL,
                                        stdout=out, stderr=err, start_new_session=True,
                                        preexec_fn=child_limits)
                row['started'] = True
                row['pid_and_pgid'] = proc.pid
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, original_signal_mask)
            try:
                # Account for input identity/open/spawn time in the existing
                # total deadline before beginning the bounded process wait.
                timeout = min(timeout, deadline - (time.monotonic() - started))
                require(timeout > 0, 'shared child-execution deadline exhausted during spawn')
                row['wall_timeout_seconds'] = timeout
                row['returncode'] = proc.wait(timeout=timeout)
            except BaseException as error:
                primary = error
                row['timeout'] = isinstance(error, subprocess.TimeoutExpired)
                cleanup_needed = True
            if primary is None:
                try:
                    os.killpg(proc.pid, 0)
                except ProcessLookupError:
                    row['process_group_absent_at_return'] = True
                except BaseException as error:
                    primary = error
                    cleanup_needed = True
                else:
                    primary = ValueError('original command left a live process group')
                    row['lingering_descendants_observed'] = True
                    cleanup_needed = True
            if primary is None and row['returncode'] != 0:
                primary = ValueError('original command exited nonzero')
    except BaseException as error:
        if primary is None:
            primary = error
        else:
            row['postcheck_errors'].append(error_record(error))
        cleanup_needed = cleanup_needed or proc is not None
    finally:
        # One shared failure path owns cleanup. A failed reap never returns to
        # another kill/wait branch and never replaces the primary exception.
        if cleanup_needed and proc is not None:
            row['group_kill_attempts'] = 1
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                row['group_already_absent_during_cleanup'] = True
            except BaseException as error:
                row['cleanup_error'] = error_record(error)
            row['reap_attempts'] = 1
            reap_began = time.monotonic()
            try:
                row['returncode'] = proc.wait(timeout=REAP_SECONDS)
            except BaseException as error:
                row['reap_error'] = error_record(error)
            row['reap_elapsed_seconds'] = time.monotonic() - reap_began
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                row['process_group_absent_after_cleanup'] = True
            except BaseException as error:
                row['postcheck_errors'].append(error_record(error))
            else:
                row['process_group_absent_after_cleanup'] = False
        if input_file is not None:
            try:
                input_file.close()
            except BaseException as error:
                row['postcheck_errors'].append(error_record(error))
        row['elapsed_seconds'] = time.monotonic() - began
        for stream, path in (('stdout', output), ('stderr', error_path)):
            try:
                row[stream] = identity(path) if path.exists() else None
            except BaseException as error:
                row[stream] = None
                row['postcheck_errors'].append(error_record(error))
        try:
            row['parent_limits_unchanged'] = resource_snapshot() == inherited
        except BaseException as error:
            row['parent_limits_unchanged'] = False
            row['postcheck_errors'].append(error_record(error))
        row['primary_error'] = error_record(primary) if primary is not None else None
    if primary is not None:
        raise primary
    require(row['started'] and row['returncode'] == 0 and not row['timeout']
            and row['process_group_absent_at_return'] is True, 'original command did not complete normally')
    require(row['parent_limits_unchanged'] and not row['postcheck_errors']
            and row['cleanup_error'] is None and row['reap_error'] is None
            and row['group_kill_attempts'] == row['reap_attempts'] == 0,
            'original command input/resource/output postcheck failed')
    return output
