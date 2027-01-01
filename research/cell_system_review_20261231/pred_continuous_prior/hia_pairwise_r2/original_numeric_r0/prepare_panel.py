"""Bounded exact-rational preparation, with no Hepta import or execution.

All expectations and whole-buffer files are materialized before a separately
reviewed VM/native request can exist. This is not a native-history replay.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

START = time.monotonic()
MIB = 1024 * 1024
ROOT = None
EXPIRED = False
SUCCESS = False
EXPECTED_LIMITS = {
    'wall_trigger_seconds': 240, 'supervisor_seconds': 300,
    'cpu_soft_seconds': 180, 'cpu_hard_seconds': 190,
    'address_space_bytes': 512 * MIB, 'file_bytes': 32 * MIB,
    'output_bytes': 32 * MIB, 'output_files': 512,
    'minimum_free_bytes': 512 * MIB, 'free_abort_bytes': 128 * MIB,
    'oracle_arithmetic_operations': 2_000_000,
}


class BudgetStop(BaseException):
    pass


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()


def read_file(path, maximum=32 * MIB):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
            'bounded ordinary file required: ' + path.name)
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(maximum + 1)
        closed = os.fstat(stream.fileno())
    after = path.lstat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(key(before) == key(opened) == key(closed) == key(after)
            and len(data) == before.st_size, 'file changed during read: ' + path.name)
    return data


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_file(path, data):
    path = Path(path)
    require(len(data) <= 32 * MIB and path.parent.is_dir(), 'write bound or parent')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(read_file(path) == data, 'written bytes differ: ' + path.name)
    fsync_dir(path.parent)
    return {'bytes': len(data), 'sha256': digest(data)}


def write_json(path, value):
    return write_file(path, canonical(value))


def safe_rel(value):
    require(type(value) is str, 'relative path type')
    path = Path(value)
    require(not path.is_absolute() and '..' not in path.parts
            and path.as_posix() == value and value not in ('', '.'), 'relative path syntax')
    return path


def free_bytes(path):
    s = os.statvfs(path)
    return s.f_bavail * s.f_frsize


def output_rows():
    rows, total = [], 0
    if ROOT is None:
        return rows
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'output symlink directory')
        for name in files:
            path = Path(directory) / name
            st = path.lstat()
            require(stat.S_ISREG(st.st_mode), 'output nonordinary file')
            rows.append({'path': path.relative_to(ROOT).as_posix(), 'bytes': st.st_size})
            total += st.st_size
            require(total <= 32 * MIB and len(rows) <= 512, 'output aggregate bound')
    return sorted(rows, key=lambda row: row['path'])


def monitor(signum=None, frame=None):
    global EXPIRED
    try:
        require(time.monotonic() - START < 240, '240-second termination trigger')
        if ROOT is not None:
            output_rows()
            require(free_bytes(ROOT) >= 128 * MIB, 'free-space termination trigger')
    except BaseException as exc:
        EXPIRED = True
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise BudgetStop(str(exc)) from exc


def guard_file(path, spec, maximum=32 * MIB):
    data = read_file(path, maximum)
    require(len(data) == spec['bytes'] and digest(data) == spec['sha256'],
            'fixed identity mismatch: ' + Path(path).name)
    return data


def source_guard(root, inventory):
    root = Path(root)
    names, total = set(), 0
    for row in inventory['files']:
        relative = safe_rel(row['path'])
        require(row.get('kind', 'file') == 'file' and row['path'] not in names,
                'source kind or duplicate')
        names.add(row['path'])
        data = guard_file(root / relative, row)
        total += len(data)
    actual = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'source directory kind')
        for name in files:
            actual.add((Path(directory) / name).relative_to(root).as_posix())
    require(actual == names and len(names) == 6343 and total == 213870433,
            'complete original compiled-source namespace')
    return {'files': len(names), 'bytes': total}


def audit_preparation(event, args):
    if event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                 'socket.__new__', 'ctypes.dlopen', 'ctypes.dlsym'):
        raise RuntimeError('preparation forbids subprocess/network/ctypes: ' + event)


def load_frozen(name, path):
    require(name not in sys.modules, 'fresh preparation module required')
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, 'explicit module loader')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def check_panel(root):
    raw_manifest = read_file(root / 'FILE_MANIFEST.json')
    manifest = json.loads(raw_manifest)
    names, total = set(), 0
    for row in manifest['files']:
        name = row['path']
        require(name not in names and name != 'FILE_MANIFEST.json', 'panel file namespace')
        names.add(name)
        total += len(guard_file(root / safe_rel(name), row, 16 * MIB))
    require(total == manifest['payload_bytes'] and total <= 16 * MIB, 'panel payload accounting')
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    require(actual == names | {'FILE_MANIFEST.json'}, 'complete panel namespace')
    panel = json.loads(read_file(root / 'PANEL.json'))
    require(panel['scalar_vm_cases'] == 16 and panel['buffer_vm_cases'] == 20
            and panel['native_capture_cases'] == 20 and panel['native_scalar_division_cases'] == 0,
            'frozen VM/native case shape')
    require(panel['positive_buffer_cases'] == 6 and panel['rejected_buffer_cases'] == 14
            and panel['oracle_prefix_frames'] == 65, 'frozen finite panel')
    require(panel['oracle_counts'] == {'add': 737176, 'multiply': 583704,
                                      'divide': 149209, 'round': 1470083},
            'predeclared exact arithmetic operation counts')
    for row in panel['scalar_cases']:
        require(row['function'] == 'gp_div_normal' and len(row['arguments_decimal']) == 2
                and len(row['expected_values_decimal']) == 1, 'scalar ABI case')
        require(all(type(v) is str and str(int(v)) == v and 0 <= int(v) < 1 << 64
                    for v in row['arguments_decimal'] + row['expected_values_decimal']),
                'lossless scalar integers')
    require(len({row['id'] for row in panel['scalar_cases']}) == 16, 'unique scalar cases')
    require(len({row['id'] for row in panel['buffer_cases']}) == 20, 'unique buffer cases')
    for case in panel['buffer_cases']:
        require(case['expected_return'] in (0, 10, 11) and case['initial_output_marker'] == 1,
                'return or old output marker')
        args, expected = case['arguments'], case['expected_buffers']
        require(len(args) == len(expected) == (3 if case['function'] == 'gp_seed' else 4),
                'borrowed argument counts')
        for index, (a, e) in enumerate(zip(args, expected)):
            require(a['argument'] == e['argument'] == index and a['kind'] == e['kind']
                    == ('mutbuf' if index == len(args) - 1 else 'readbuf'), 'buffer ABI')
            initial = guard_file(root / safe_rel(a['file']['path']), a['file'])
            final = guard_file(root / safe_rel(e['file']['path']), e['file'])
            require(len(initial) == len(final), 'buffer extent preservation')
            if index < len(args) - 1 or case['expected_return'] != 0:
                require(initial == final, 'read-only or reject must preserve every byte')
    for directory, _dirs, files in os.walk(root):
        for name in files:
            with (Path(directory) / name).open('rb') as stream:
                os.fsync(stream.fileno())
        fsync_dir(directory)
    return panel, {'bytes': len(raw_manifest), 'sha256': digest(raw_manifest),
                   'payload_files': len(names), 'payload_bytes': total}


def runtime_inventory():
    rows = {}
    for module in tuple(sys.modules.values()):
        origin = getattr(module, '__file__', None)
        if not origin:
            continue
        path = Path(origin).resolve(strict=True)
        data = read_file(path)
        rows[str(path)] = {'path': str(path), 'bytes': len(data), 'sha256': digest(data)}
    return {'scope': 'actual loaded Python modules of this preparation, not every OS library',
            'files': [rows[name] for name in sorted(rows)],
            'sys_platform': sys.platform, 'byteorder': sys.byteorder,
            'machine': platform.machine(), 'version': sys.version,
            'implementation': platform.python_implementation(),
            'flags': {'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site,
                      'dont_write_bytecode': sys.flags.dont_write_bytecode}}


def archive_payload(destination, names):
    payload, rows = [], []
    for name in sorted(names):
        data = read_file(ROOT / safe_rel(name))
        payload.append((name, data))
        rows.append({'path': name, 'bytes': len(data), 'sha256': digest(data)})
    index = canonical({'schema': 'hepta.gaussian-original-numeric.prepared-archive.r0', 'files': rows})
    with destination.open('xb') as raw:
        os.chmod(destination, 0o600)
        with zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in payload + [('PREPARED_MEMBER_INDEX.json', index)]:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o100600 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data, compresslevel=6)
        raw.flush()
        os.fsync(raw.fileno())
    result = read_file(destination)
    with zipfile.ZipFile(destination) as z:
        require(z.namelist() == [name for name, _ in payload] + ['PREPARED_MEMBER_INDEX.json']
                and z.testzip() is None, 'archive namespace or CRC')
        for name, data in payload + [('PREPARED_MEMBER_INDEX.json', index)]:
            require(z.read(name) == data, 'archive full byte comparison')
    fsync_dir(destination.parent)
    return {'bytes': len(result), 'sha256': digest(result), 'payload_files': len(rows),
            'members': len(rows) + 1, 'full_member_byte_and_crc_readback': True}


def main():
    global ROOT, SUCCESS
    require(len(sys.argv) == 3, 'manifest path and exact SHA required')
    manifest_path = Path(sys.argv[1])
    raw = read_file(manifest_path, 128 * 1024)
    require(digest(raw) == sys.argv[2], 'preparation manifest digest')
    manifest = json.loads(raw)
    ROOT = Path(manifest['root'])
    require(ROOT.is_absolute() and ROOT.resolve() == ROOT and manifest_path.parent == ROOT,
            'fixed canonical preparation root')
    require(manifest['limits'] == EXPECTED_LIMITS and not (ROOT / 'PREPARATION_INTENT.json').exists(),
            'limits or one preparation attempt')
    require(sys.platform == 'linux' and sys.byteorder == 'little'
            and platform.machine() == 'x86_64' and platform.python_implementation() == 'CPython'
            and tuple(sys.version_info[:3]) == (3, 14, 4)
            and (sys.flags.isolated, sys.flags.no_site, sys.flags.dont_write_bytecode) == (1, 1, 1),
            'fixed isolated Python environment')
    require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.rounds == 1, 'host literal packing rounding environment')
    require(free_bytes(ROOT) >= 512 * MIB, 'preparation initial free-space floor')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (180, 190))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * MIB, 32 * MIB))
    signal.signal(signal.SIGALRM, monitor)
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    sys.addaudithook(audit_preparation)
    guard_file(Path(sys.executable).resolve(strict=True), manifest['python'])
    guard_file(Path(__file__), manifest['runner'])
    guard_file(ROOT / 'PREPARATION_PROTOCOL_R0.json', manifest['protocol'])
    write_json(ROOT / 'PREPARATION_INTENT.json', {
        'schema': 'hepta.gaussian-original-numeric.preparation-intent.r0',
        'manifest_sha256': digest(raw), 'candidate_HIA_imports': 0, 'VM': 0, 'native': 0,
        'source': 'independent exact-rational expectations; all outputs fixed before numeric execution',
        'limits': EXPECTED_LIMITS, 'automatic_retry': False,
    })
    (ROOT / 'rules').mkdir(mode=0o700)
    for row in manifest['inputs']:
        if 'source_path' in row:
            require(row['path'].startswith('rules/'), 'only original rules have external source paths')
            data = guard_file(row['source_path'], row, 2 * MIB)
            write_file(ROOT / safe_rel(row['path']), data)
    before = {row['path']: guard_file(ROOT / safe_rel(row['path']), row)
              for row in manifest['inputs']}
    inventory_raw = guard_file(manifest['compiler_inventory']['path'], manifest['compiler_inventory'])
    inventory = json.loads(inventory_raw)
    guard_before = source_guard(manifest['compiler_source'], inventory)
    original_raw = guard_file(manifest['compiled_archive']['path'], manifest['compiled_archive'])
    import io
    with zipfile.ZipFile(io.BytesIO(original_raw)) as z:
        original_index = json.loads(z.read('CLOSED_MEMBER_INDEX.json'))
        original_rows = original_index['files']
        require(len(original_rows) == 12 and len(z.infolist()) == 13
                and z.testzip() is None, 'original compiler archive shape or CRC')
        require({x.filename for x in z.infolist()} ==
                {row['path'] for row in original_rows} | {'CLOSED_MEMBER_INDEX.json'},
                'original compiler archive namespace')
        for row in original_rows:
            data = z.read(row['path'])
            require(len(data) == row['bytes'] and digest(data) == row['sha256'],
                    'original compiler payload hash')
        (ROOT / 'compiled').mkdir(mode=0o700)
        for name, spec in manifest['compiled_files'].items():
            data = z.read(name)
            require(len(data) == spec['bytes'] and digest(data) == spec['sha256'],
                    'exact original Core or ELF')
            write_file(ROOT / 'compiled' / safe_rel(name), data)
    oracle = load_frozen('exact_binary64_oracle', ROOT / 'exact_binary64_oracle.py')
    pack = load_frozen('gaussian_pack_model_original_r2', ROOT / 'pack_model.py')
    materializer = load_frozen('gaussian_materialize_original_numeric_r0', ROOT / 'materialize_panel.py')
    require(oracle.MAX_ARITHMETIC_OPERATIONS == 2_000_000, 'oracle arithmetic cap')
    materializer.materialize(ROOT / 'rules', pack, ROOT / 'panel')
    panel, panel_identity = check_panel(ROOT / 'panel')
    require(not any(name == 'hepta' or name.startswith('hepta.') for name in sys.modules),
            'preparation must not import Hepta')
    after = {row['path']: guard_file(ROOT / safe_rel(row['path']), row) for row in manifest['inputs']}
    require(after == before, 'preparation sources or original rules changed')
    for row in manifest['inputs']:
        if 'source_path' in row:
            require(guard_file(row['source_path'], row, 2 * MIB) == before[row['path']],
                    'original external rule changed')
    guard_after = source_guard(manifest['compiler_source'], inventory)
    require(guard_before == guard_after, 'compiled source before/after')
    require(guard_file(manifest['compiled_archive']['path'], manifest['compiled_archive']) == original_raw,
            'original compiler archive changed')
    write_json(ROOT / 'SOURCE_GUARDS.json', {'before': guard_before, 'after': guard_after,
               'same_inputs': True, 'compiler_source_write': False, 'original_archive_unchanged': True})
    runtime = runtime_inventory()
    write_json(ROOT / 'PREPARATION_RUNTIME.private.json', runtime)
    archive_names = [row['path'] for row in output_rows()
                     if row['path'] not in ('PREPARED_RAW.zip', 'PREPARATION_RESULT.json')]
    archive = archive_payload(ROOT / 'PREPARED_RAW.zip', archive_names)
    monitor()
    result = {'schema': 'hepta.gaussian-original-numeric.preparation-result.r0',
              'status': 'prepared_pending_separate_VM_native_request_review',
              'manifest_sha256': digest(raw), 'panel_manifest': panel_identity,
              'archive': archive, 'oracle_counts': panel['oracle_counts'],
              'reference_cases': 36, 'native_capture_cases': 20,
              'Hepta_imports': 0, 'official_parse': 0, 'compiler': 0, 'VM': 0, 'native': 0,
              'owner_or_business_adoption': 0, 'random_trajectories': 0,
              'elapsed_before_result_seconds': time.monotonic() - START,
              'runtime_inventory_sha256': digest(canonical(runtime)),
              'source_guard': guard_after, 'automatic_retry': False}
    write_json(ROOT / 'PREPARATION_RESULT.json', result)
    monitor()
    print(json.dumps({'status': result['status'], 'panel_manifest': panel_identity,
                      'archive': archive, 'Hepta_imports': 0, 'VM': 0, 'native': 0}), flush=True)
    fsync_dir(ROOT)
    monitor()
    SUCCESS = True
    signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if ROOT is not None:
            try:
                write_json(ROOT / 'PREPARATION_FAILURE.json', {
                    'status': 'preparation_failed', 'type': type(exc).__name__, 'message': str(exc),
                    'traceback': traceback.format_exc(), 'expired': EXPIRED,
                    'elapsed_seconds': time.monotonic() - START,
                    'Hepta_imports': int(any(name == 'hepta' or name.startswith('hepta.') for name in sys.modules)),
                    'official_parse': 0, 'compiler': 0, 'VM': 0, 'native': 0,
                    'automatic_retry': False,
                })
            except BaseException:
                traceback.print_exc()
        traceback.print_exc()
        raise SystemExit(1)
