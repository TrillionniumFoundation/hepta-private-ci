"""One real serial native seed-to-64 history over the original R2 ELF.

Only previous original captured output supplies the next state. The 65
existing oracle prefixes are immutable comparisons, never state inputs.
No VM, recompilation, new oracle, service, adoption or business owner.
"""
from __future__ import annotations
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

START = time.monotonic()
MIB = 1024 * 1024
CORE_SHA = 'd71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44'
SOURCE_SHA = 'a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510'
ELF_SHA = 'ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1'
EXPORTS = (('gp_seed', 17584), ('gp_step', 17584))
BUFFER_PROFILE = 'hepta.hia.agent.borrowed-byte-snapshots.v1'
SCALAR_EXPORTS = frozenset(('add64', 'gp_div_normal', 'gp_predict_minus',
    'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam'))
EXPECTED_LIMITS = {'wall_trigger_seconds': 620, 'supervisor_seconds': 720, 'native_child_wall_ms': 5000, 'native_child_wall_total_ms': 330000, 'measured_native_calls_total_ns': 5000000000, 'child_address_space_bytes': 536870912, 'parent_address_space_bytes': 2147483648, 'parent_cpu_soft_seconds': 600, 'parent_cpu_hard_seconds': 610, 'file_bytes': 67108864, 'runtime_bytes': 67108864, 'evidence_bytes': 134217728, 'closed_payload_bytes': 67108864, 'closed_member_limit': 1024, 'minimum_durable_free_bytes': 536870912, 'minimum_runtime_free_bytes': 268435456, 'durable_free_abort_bytes': 134217728, 'runtime_free_abort_bytes': 67108864}

EVIDENCE = RUNTIME = SOURCE = PHASE = None
EXPIRED = SUCCESS = False
EVIDENCE_CREATED = RUNTIME_CREATED = False
PROCESSES, EVENTS, CALLS = [], [], []
COMMUNICATIONS = {}
NATIVE_OBSERVED = CAPTURES_OBSERVED = 0
HISTORY_FRAMES_OBSERVED = HISTORY_STEPS_OBSERVED = 0
NATIVE_CALL_NS = NATIVE_WALL_NS = 0


class BudgetStop(BaseException):
    pass


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode()


def read_file(path, maximum=64 * MIB):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, 'bounded ordinary file: ' + path.name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(maximum + 1)
        closed = os.fstat(stream.fileno())
    after = path.lstat()
    identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    require(identity(before) == identity(opened) == identity(closed) == identity(after)
            and len(data) == before.st_size, 'file changed during read: ' + path.name)
    return data


def guard_file(path, spec):
    data = read_file(path)
    require(len(data) == spec['bytes'] and digest(data) == spec['sha256'], 'exact frozen file: ' + Path(path).name)
    return data


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_file(path, data):
    path = Path(path)
    require(len(data) <= 64 * MIB and path.parent.is_dir(), 'write extent/parent')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, 'wb') as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    require(read_file(path) == data, 'complete output byte readback')
    fsync_dir(path.parent)
    return {'bytes': len(data), 'sha256': digest(data)}


def write_json(path, value):
    return write_file(path, canonical(value))


def relative(value):
    require(type(value) is str, 'path type')
    path = Path(value)
    require(not path.is_absolute() and '..' not in path.parts and path.as_posix() == value
            and value not in ('', '.'), 'canonical relative path')
    return path


def free_bytes(path):
    value = os.statvfs(path)
    return value.f_bavail * value.f_frsize


def tree_files(root, maximum):
    if root is None or not root.exists():
        return []
    rows, total = [], 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'private output symlink')
        for name in files:
            path = Path(directory) / name
            st = path.lstat()
            require(stat.S_ISREG(st.st_mode), 'private output nonordinary file')
            total += st.st_size
            rows.append({'path': path.relative_to(root).as_posix(), 'bytes': st.st_size})
            require(total <= maximum and len(rows) <= 1024, 'output aggregate bound')
    return sorted(rows, key=lambda row: row['path'])


def monitor(signum=None, frame=None):
    global EXPIRED
    try:
        require(time.monotonic() - START < 620, '620-second termination trigger')
        for root, maximum, floor in ((EVIDENCE, 128 * MIB, 128 * MIB), (RUNTIME, 64 * MIB, 64 * MIB)):
            if root is not None:
                tree_files(root, maximum)
                require(free_bytes(root) >= floor, 'free-space termination trigger')
    except BaseException as exc:
        EXPIRED = True
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise BudgetStop(str(exc)) from exc


def source_guard(root, inventory):
    root = Path(root)
    names, total = set(), 0
    for row in inventory['files']:
        require(row.get('kind', 'file') == 'file' and row['path'] not in names, 'source inventory kind/duplicate')
        names.add(row['path'])
        total += len(guard_file(root / relative(row['path']), row))
    actual = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'source directory kind')
        actual.update((Path(directory) / name).relative_to(root).as_posix() for name in files)
    require(names == actual and len(names) == 6343 and total == 213870433, 'exact full compiler-source namespace')
    return {'files': len(names), 'bytes': total}


def dependency_guard(inventory):
    present = absent = 0
    for row in inventory['files']:
        path = Path(row['path'])
        require(path.is_absolute(), 'absolute dependency path')
        if row.get('present', True):
            guard_file(path, row)
            present += 1
        else:
            require(not os.path.lexists(path), 'expected absent dependency appeared')
            absent += 1
    return {'present': present, 'absent': absent, 'scope': inventory.get('scope')}


def runtime_inventory():
    files = {}
    for module in tuple(sys.modules.values()):
        origin = getattr(module, '__file__', None)
        if origin:
            path = Path(origin).resolve(strict=True)
            data = read_file(path)
            files[str(path)] = {'path': str(path), 'bytes': len(data), 'sha256': digest(data)}
    return {'scope': 'actual loaded parent modules, not all child imports or all OS libraries',
            'files': [files[name] for name in sorted(files)], 'sys_version': sys.version,
            'sys_platform': sys.platform, 'byteorder': sys.byteorder,
            'machine': platform.machine(), 'interpreter': str(Path(sys.executable).resolve(strict=True))}


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def cleanup_children():
    receipts = []
    for row in PROCESSES:
        process = row['object']
        pid = getattr(process, 'pid', None)
        if pid is None:
            receipts.append({'index': row['index'], 'pid_known': False,
                             'terminal_observation': 'constructor exposed no child identity'})
            continue
        if process.poll() is None:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except BaseException:
                pass
        receipts.append({'index': row['index'], 'pid': pid, 'returncode': process.poll(),
                         'group_absent': group_absent(pid)})
    return receipts


def expected_process_args():
    require(PHASE is not None, 'child requires one frozen active phase')
    return [sys.executable, '-B', '-E', '-s', '-m', 'hepta.hia_agent_runner',
            str(os.getpid()), str(512 * MIB), str(max(1, math.ceil(PHASE['timeout_ms'] / 1000)))]


def audit(event, args):
    if event in ('os.system', 'os.fork', 'os.forkpty', 'socket.__new__'):
        raise RuntimeError('unapproved system/network operation: ' + event)
    if event == 'ctypes.dlopen':
        require(args[0] is None, 'parent cannot load a candidate or other foreign library')
    if event == 'subprocess.Popen':
        executable, argv, cwd, env = args
        require(argv == expected_process_args() and executable == sys.executable
                and Path(cwd) == SOURCE and env is None, 'only original fixed HIA runner allowed')
        require(not EXPIRED and len(PROCESSES) <= 66, 'child count or expired request')


def observe_request(data):
    require(type(data) is bytes and len(data) <= 8 * MIB, 'original child request size')
    request = json.loads(data)
    require(PHASE is not None and request['mode'] == PHASE['mode']
            and request['artifact_sha256'] == PHASE['artifact_sha256']
            and request['cases'] == PHASE['cases'] and request['signatures'] == PHASE['signatures']
            and request['warmup'] == 0 and request['repetitions'] == 1
            and request['foreign_buffer_exports'] == [list(row) for row in EXPORTS],
            'dispatched request differs from frozen phase')
    artifact = Path(request['artifact'])
    require(artifact.is_relative_to(RUNTIME / 'scratch')
            and digest(read_file(artifact)) == PHASE['artifact_sha256'], 'child artifact backing')
    require(len(request['snapshot_files']) == len(PHASE['cases']), 'snapshot list shape')
    for case, rows in zip(PHASE['cases'], request['snapshot_files']):
        if PHASE['mode'] == 'reference':
            require(rows == [], 'reference cannot invent native backing')
        else:
            require(len(rows) == len(case['arguments']), 'native full snapshot arguments')
            for index, row in enumerate(rows):
                expected_kind = PHASE['signatures'][case['function']]['params'][index]
                raw = bytes.fromhex(case['arguments'][index]['bytes_hex'])
                path = Path(row['path'])
                require(row['argument'] == index and row['kind'] == expected_kind
                        and row['byte_length'] == len(raw) and path.is_relative_to(RUNTIME / 'scratch')
                        and read_file(path) == raw, 'original parent-created snapshot identity')
    return request


def observer(frame, event, arg):
    code = frame.f_code
    if code is subprocess.Popen.__init__.__code__ and event == 'call':
        require(PHASE is not None and len(PROCESSES) < 66, 'unexpected child construction')
        local = frame.f_locals
        require(local['args'] == expected_process_args() and local['start_new_session'] is True
                and local['stdin'] == subprocess.PIPE and local['stdout'] == subprocess.PIPE
                and local['stderr'] == subprocess.PIPE and Path(local['cwd']) == SOURCE,
                'original process construction contract')
        PROCESSES.append({'index': len(PROCESSES), 'object': local['self'],
                          'phase': PHASE['label'], 'mode': PHASE['mode']})
    if code is subprocess.Popen.communicate.__code__:
        process = frame.f_locals['self']
        rows = [row for row in PROCESSES if row['object'] is process]
        require(len(rows) == 1, 'communicate must belong to original child')
        row = rows[0]
        if event == 'call':
            data = frame.f_locals.get('input')
            if data is not None:
                observe_request(data)
                require(row['index'] not in COMMUNICATIONS, 'no replay of child payload')
                COMMUNICATIONS[row['index']] = 1
                row['request_observed_monotonic_ns'] = str(time.monotonic_ns())
                row['request'] = write_file(RUNTIME / 'processes' / f"{row['index']:02d}.request.json", data)
                row['request_persisted_monotonic_ns'] = str(time.monotonic_ns())
        elif event == 'return' and type(arg) is tuple and len(arg) == 2:
            stdout, stderr = arg
            require(type(stdout) is bytes and type(stderr) is bytes and len(stdout) <= 8 * MIB
                    and len(stderr) <= 8 * MIB, 'bounded raw child output')
            prefix = RUNTIME / 'processes' / f"{row['index']:02d}"
            if not Path(str(prefix) + '.stdout').exists():
                row['stdout'] = write_file(Path(str(prefix) + '.stdout'), stdout)
                row['stderr'] = write_file(Path(str(prefix) + '.stderr'), stderr)
            else:
                require(read_file(Path(str(prefix) + '.stdout')) == stdout
                        and read_file(Path(str(prefix) + '.stderr')) == stderr,
                        'cleanup communicate changed final output')
    if (event in ('call', 'return') and code.co_name in ('run_native_batch', 'run_reference_batch')
            and frame.f_globals.get('__name__') == 'hepta.hia_agent_runner'):
        EVENTS.append({'method': code.co_name, 'event': event, 'phase': PHASE['label'],
                       'elapsed_seconds': time.monotonic() - START})
        require(len(EVENTS) <= 256, 'method event bound')


def process_records():
    result = []
    for row in PROCESSES:
        process = row['object']
        pid = getattr(process, 'pid', None)
        result.append({**{key: value for key, value in row.items() if key != 'object'},
                       'pid': pid, 'returncode': process.poll() if pid is not None else None})
    return result


def observe_library_result(result, process_index):
    require(result.get('termination_confirmed') is True and result.get('started') is True
            and result.get('returncode') == 0 and result.get('status') == 'returned',
            'original execution did not return with confirmed termination')
    require(len(PROCESSES) == process_index + 1 and process_index in COMMUNICATIONS,
            'one original disposable process per library call')
    process = PROCESSES[process_index]
    require(process['object'].poll() == 0 and group_absent(process['object'].pid),
            'original process/group not terminal')
    for name in ('stdout', 'stderr'):
        require(result[name + '_sha256'] == process[name]['sha256'], 'original raw output digest')
    require(process['stderr']['bytes'] == 0, 'unexpected child diagnostic output')
    report = result.get('report')
    require(type(report) is dict and report.get('complete') is True
            and report.get('warmup') == 0 and report.get('repetitions') == 1,
            'complete frozen original report required')
    require(json.loads(read_file(RUNTIME / 'processes' / f'{process_index:02d}.stdout')) == report,
            'raw stdout must equal original returned report')
    return report


def load_panel(preparation, manifest):
    panel_root = preparation / 'panel'
    file_manifest = json.loads(guard_file(panel_root / 'FILE_MANIFEST.json', manifest['panel_manifest']))
    require(len(file_manifest['files']) == 164 and file_manifest['payload_bytes'] == 2210747,
            'original prepared finite panel size')
    contents, total = {}, 0
    for row in file_manifest['files']:
        name = row['path']
        require(name not in contents, 'duplicate panel file')
        contents[name] = guard_file(panel_root / relative(name), row)
        total += len(contents[name])
    actual = {path.relative_to(panel_root).as_posix() for path in panel_root.rglob('*') if path.is_file()}
    require(actual == set(contents) | {'FILE_MANIFEST.json'} and total == 2210747, 'complete prepared panel')
    panel = json.loads(contents['PANEL.json'])
    require(digest(contents['PANEL.json']) == manifest['panel']['sha256']
            and len(contents['PANEL.json']) == manifest['panel']['bytes'], 'original panel identity')
    require(panel['original_canonical_core_sha256'] == CORE_SHA
            and panel['original_compiled_elf_sha256'] == ELF_SHA
            and panel['original_core_source_sha256'] == SOURCE_SHA, 'panel source/image binding')
    scalar, buffers = [], []
    for row in panel['scalar_cases']:
        scalar.append({'function': row['function'], 'arguments': [int(v) for v in row['arguments_decimal']],
                       'expected': {'status': 'returned', 'values': [int(v) for v in row['expected_values_decimal']]}})
    for row in panel['buffer_cases']:
        arguments = [{'bytes_hex': contents[a['file']['path']].hex()} for a in row['arguments']]
        expected = [{'argument': b['argument'], 'kind': b['kind'],
                     'byte_length': len(contents[b['file']['path']]),
                     'sha256': digest(contents[b['file']['path']])} for b in row['expected_buffers']]
        buffers.append({'function': row['function'], 'arguments': arguments,
                        'expected': {'status': 'returned', 'values': [row['expected_return']], 'buffers': expected}})
    require(len(scalar) == 16 and len(buffers) == 20 and
            sum(c['expected']['values'] == [0] for c in buffers) == 6 and
            sum(c['expected']['values'] == [10] for c in buffers) == 13 and
            sum(c['expected']['values'] == [11] for c in buffers) == 1, 'frozen numerical case counts')
    require(all(c['function'] == 'gp_div_normal' for c in scalar), 'only declared scalar division cases')
    return panel, scalar, buffers, contents


def retained_native_result(index, result):
    """Keep actual post-exit bytes before any comparison can reject them."""
    preserved = {key: value for key, value in result.items() if key != 'captured_buffers'}
    references = []
    for position, row in enumerate(result.get('captured_buffers', [])):
        require(type(row) is dict and type(row.get('data')) is bytes
                and len(row['data']) <= 17584 and position < 4, 'bounded original captured byte record')
        name = f'{index:02d}-{position:02d}.bin'
        identity = write_file(RUNTIME / 'captured' / name, row['data'])
        references.append({**{key: value for key, value in row.items() if key != 'data'},
                           'actual_bytes_file': 'captured/' + name, 'actual_file': identity})
    preserved['captured_buffers'] = references
    write_json(RUNTIME / f'NATIVE_RESULT_{index:02d}.json', preserved)
    return references


def word(raw, offset):
    return int.from_bytes(raw[offset:offset + 8], 'little')


def assert_previous_numeric(manifest):
    root = Path(manifest['original_numeric_evidence'])
    result = json.loads(guard_file(root / 'RUN_RESULT.json', manifest['original_numeric_result']))
    require(result['status'] == 'passed' and result['Core_VM_cases'] == 36
            and result['native_calls'] == 20 and result['native_complete_captured_buffers'] == 75
            and result['canonical_core_sha256'] == CORE_SHA and result['compiled_elf_sha256'] == ELF_SHA,
            'original finite numerical prerequisite')
    require(not os.path.lexists(root / 'FAILURE.json'), 'original numeric failure appeared')
    archive = guard_file(root / 'CLOSED_RAW.zip', manifest['original_numeric_archive'])
    with zipfile.ZipFile(io.BytesIO(archive)) as saved:
        require(saved.testzip() is None and len(saved.namelist()) == 197, 'original numeric archive CRC/count')
        raw_abi = saved.read('VERIFIED_ABI.json')
        require(len(raw_abi) == manifest['original_verified_abi']['bytes']
                and digest(raw_abi) == manifest['original_verified_abi']['sha256'], 'original verified ABI exact bytes')
        abi = json.loads(raw_abi)
        require(abi['canonical_sha256'] == CORE_SHA and abi['Core_schema'] == 'hepta.hia.program.v9'
                and frozenset(abi['Core_scalar_entries']) == SCALAR_EXPORTS
                and abi['native_scalar_division'] is False, 'original verification scope')
        signatures = abi['native_signatures']
        require(signatures == {
            'gp_seed': {'params': ['readbuf', 'readbuf', 'mutbuf'], 'returns': ['u32'],
                        'abi': BUFFER_PROFILE, 'max_buffer_bytes': 17584},
            'gp_step': {'params': ['readbuf', 'readbuf', 'readbuf', 'mutbuf'], 'returns': ['u32'],
                        'abi': BUFFER_PROFILE, 'max_buffer_bytes': 17584}}, 'original two ELF signatures')
        require(digest(saved.read('FROZEN_CORE.json')) == CORE_SHA
                and digest(saved.read('FROZEN_ELF.so')) == ELF_SHA, 'original actual artifact custody')
    return signatures


def load_history_inputs(contents, manifest):
    raw = guard_file(Path(sys.argv[1]).parent / 'HISTORY_INPUTS_R0.json', manifest['history_inputs'])
    spec = json.loads(raw)
    require(spec['schema'] == 'hepta.gaussian-pairwise.native-history-inputs.r0'
            and spec['original_panel_sha256'] == manifest['panel']['sha256']
            and spec['original_prepared_archive_sha256'] == manifest['prepared_archive']['sha256'],
            'history input source identity')
    require(spec['trajectory'] == {'prior': 'uniform', 'observations': [0] * 64,
            'synthetic_generation': 7, 'seed_sequence': 0, 'final_sequence': 64,
            'new_random_samples': 0, 'business_observation_authority': False}, 'one frozen existing trajectory')
    require(spec['planned'] == {'native_seed': 1, 'native_successful_steps': 64,
            'native_exhaustion_rejection': 1, 'native_calls': 66, 'original_capture_buffers': 263,
            'successful_native_frames': 65, 'full_capture_bytes': 2424944,
            'VM': 0, 'new_compiler': 0, 'new_oracle_generation': 0}, 'finite history count contract')

    def retained(row):
        data = contents[row['path']]
        require(len(data) == row['bytes'] and digest(data) == row['sha256'], 'original history input bytes')
        return data

    model = retained(spec['model'])
    output = retained(spec['initial_output'])
    seed_control = retained(spec['seed_control'])
    last_control = retained(spec['post_limit_control'])
    require(model == contents['models/uniform.bin'] and len(model) == 1712
            and model[32:64].hex() == spec['model']['model_id_hex'], 'original uniform model')
    require(len(output) == 17584 and word(output, 120) == 1, 'original output with prior marker1')
    require(seed_control.hex() == spec['seed_control']['bytes_hex']
            and last_control.hex() == spec['post_limit_control']['bytes_hex'], 'original seed/exhaustion controls')
    expected, controls = [], []
    require(len(spec['expected_frames']) == 65 and len(spec['step_controls']) == 64, '65 existing prefixes/64 controls')
    for cursor, row in enumerate(spec['expected_frames']):
        require(row['cursor'] == row['sequence'] == cursor, 'expected prefix index')
        frame = retained(row)
        validate_frame_header(frame, model, cursor, bytes.fromhex(row['nonce_hex']))
        expected.append(frame)
    for cursor, row in enumerate(spec['step_controls']):
        data = bytes.fromhex(row['bytes_hex'])
        require(len(data) == row['bytes'] == 128 and digest(data) == row['sha256']
                and row['cursor'] == row['sequence'] == cursor and row['observation'] == 0,
                'frozen packed control bytes')
        require(data[:8] == b'GPOBSR00'
                and [word(data, at) for at in (8, 16, 24, 32, 40)] == [1, cursor, 0, 7, cursor]
                and data[48:80] == model[32:64] and data[112:] == bytes(16)
                and data[80:112] == expected[cursor + 1][88:120], 'control header and original prefix nonce')
        controls.append(data)
    require(last_control[:8] == b'GPOBSR00'
            and [word(last_control, at) for at in (8, 16, 24, 32, 40)] == [1, 64, 0, 7, 64]
            and last_control[48:80] == model[32:64] and last_control[112:] == bytes(16), 'post-limit control')
    return spec, model, output, seed_control, controls, last_control, expected


def validate_frame_header(raw, model, cursor, nonce):
    require(type(raw) is bytes and len(raw) == 17584 and raw[:8] == b'GPSTATR0'
            and [word(raw, at) for at in (8, 16, 24, 64, 72, 80, 120, 152)]
                == [1, cursor, 64, 0, 7, cursor, 1, 0]
            and raw[32:64] == model[32:64] and raw[88:120] == nonce,
            'exact actual frame cursor/sequence/model/history/generation/nonce')


def make_native_case(function, arguments, expected_return, expected_output):
    # The caller supplies state ONLY from an earlier original native capture.
    # The oracle bytes enter the expected-output field, never arguments.
    kinds = ['readbuf'] * (len(arguments) - 1) + ['mutbuf']
    expected_buffers = []
    for index, (kind, data) in enumerate(zip(kinds, arguments)):
        wanted = expected_output if kind == 'mutbuf' else data
        expected_buffers.append({'argument': index, 'kind': kind, 'byte_length': len(wanted), 'sha256': digest(wanted)})
    return {'function': function, 'arguments': [{'bytes_hex': data.hex()} for data in arguments],
            'expected': {'status': 'returned', 'values': [expected_return], 'buffers': expected_buffers}}


def native_history(elf, signatures, spec, model, initial_output, seed_control, controls, last_control, expected, api):
    global PHASE, NATIVE_OBSERVED, CAPTURES_OBSERVED, NATIVE_CALL_NS, NATIVE_WALL_NS
    global HISTORY_FRAMES_OBSERVED, HISTORY_STEPS_OBSERVED
    current_native = None
    previous_capture = None
    previous_edge_sha = None
    previous_persisted_ns = None
    audit_chain = bytes(32)
    edges, native_frames = [], []
    for index in range(66):
        monitor()
        require(NATIVE_CALL_NS < 5000000000 and NATIVE_WALL_NS < 330000000000,
                'native cumulative measured-call or child wall exhausted')
        prior_native = current_native
        if index == 0:
            require(current_native is None, 'seed has no numerical state input')
            function, label, cursor, target, code = 'gp_seed', 'native_seed_uniform', None, 0, 0
            ctl, expected_output = seed_control, expected[0]
            arguments = [model, ctl, initial_output]
        elif index <= 64:
            cursor, target, code = index - 1, index, 0
            function, label = 'gp_step', f'native_step_{index:02d}'
            ctl, expected_output = controls[cursor], expected[target]
            require(type(current_native) is bytes and len(current_native) == 17584
                    and word(current_native, 16) == word(current_native, 80) == cursor,
                    'next state is an earlier actual native frame')
            arguments = [model, current_native, ctl, initial_output]
        else:
            function, label, cursor, target, code = 'gp_step', 'native_t64_exhausted_rejection', 64, 64, 10
            ctl, expected_output = last_control, initial_output
            require(word(current_native, 16) == word(current_native, 80) == 64, 'actual history reached t64')
            arguments = [model, current_native, ctl, initial_output]
        if index > 0:
            require(previous_capture is not None and current_native == read_file(RUNTIME / previous_capture),
                    'state variable must match previous original captured-output file')
        case = make_native_case(function, arguments, code, expected_output)
        PHASE = {'label': label, 'mode': 'native', 'timeout_ms': 5000,
                 'artifact_sha256': ELF_SHA, 'cases': [case], 'signatures': signatures}
        write_json(RUNTIME / f'NATIVE_INTENT_{index:02d}.json', {
            'index': index, 'case': label, 'input_cursor': cursor, 'target_cursor': target,
            'previous_actual_capture_file': previous_capture,
            'previous_actual_frame_sha256': None if prior_native is None else digest(prior_native),
            'previous_edge_sha256': previous_edge_sha,
            'case_sha256': digest(canonical(case)), 'control_sha256': digest(ctl),
            'independent_expected_output_sha256': digest(expected_output),
            'expected_return': code, 'image_sha256': ELF_SHA,
            'timeout_ms': 5000, 'warmup': 0, 'repetitions': 1, 'automatic_retry': False,
            'oracle_state_injection': False, 'business_observation_authority': False})
        intent_persisted_ns = time.monotonic_ns()
        if previous_persisted_ns is not None:
            require(previous_persisted_ns <= intent_persisted_ns, 'serial intent ordering')
        call = {'kind': 'native', 'index': index, 'case': label, 'entered': True,
                'returned': False, 'expected_cases': 1}
        CALLS.append(call)
        helper_enter_ns = time.monotonic_ns()
        result = api(elf, signatures, [case], warmup=0, repetitions=1,
                     timeout_ms=5000, memory_bytes=512 * MIB,
                     foreign_buffer_exports=EXPORTS, capture_buffers=True,
                     _temporary_root=RUNTIME / 'scratch')
        helper_returned_ns = time.monotonic_ns()
        call['returned'] = True
        retained = retained_native_result(index, result)
        capture_files_persisted_ns = time.monotonic_ns()
        report = observe_library_result(result, index)
        require(report['schema'] == 'hepta.hia.agent.native-observation.v1'
                and report['artifact_sha256'] == ELF_SHA
                and report['planned_cases'] == report['completed_cases'] == report['measured_calls'] == 1
                and len(report['observations']) == 1, 'one original native call per history edge')
        row = report['observations'][0]
        require(row['status'] == 'returned' and row['mismatch'] is False
                and row['values'] == [code] and row['buffers'] == case['expected']['buffers'],
                'native history result differs from frozen oracle')
        require(result['buffer_snapshots'] == [{'case': 0, 'buffers': case['expected']['buffers']}],
                'post-exit original snapshot binding')
        captures = result['captured_buffers']
        require(len(captures) == len(arguments), 'complete history capture count')
        for position, actual in enumerate(captures):
            wanted = expected_output if position == len(arguments) - 1 else arguments[position]
            require(actual['argument'] == position and actual['kind'] == signatures[function]['params'][position]
                    and actual['byte_length'] == len(wanted)
                    and actual['sha256'] == digest(actual['data']) and actual['data'] == wanted,
                    'full actual history buffer bytes')
            CAPTURES_OBSERVED += 1
        if index > 0:
            require(captures[1]['data'] == prior_native
                    and digest(captures[1]['data']) == digest(read_file(RUNTIME / previous_capture)),
                    'wire input is exactly the previous native output')
        actual_output = captures[-1]['data']
        if code == 0:
            validate_frame_header(actual_output, model, target, ctl[80:112])
        else:
            require(actual_output == initial_output and word(actual_output, 120) == 1
                    and captures[1]['data'] == current_native,
                    'exhausted t64 call must leave complete state and output unchanged')
        measured = int(report['total_native_ns'])
        wall = int(result['wall_ns'])
        require(0 <= measured == int(row['elapsed_ns']) and 0 < wall <= 5000000000,
                'native measured-call and complete-child wall accounting')
        NATIVE_CALL_NS += measured
        NATIVE_WALL_NS += wall
        require(NATIVE_CALL_NS <= 5000000000 and NATIVE_WALL_NS <= 330000000000,
                'cumulative history cost acceptance')
        process = PROCESSES[index]
        require(helper_enter_ns <= int(process['request_observed_monotonic_ns'])
                <= int(process['request_persisted_monotonic_ns']) <= helper_returned_ns
                <= capture_files_persisted_ns, 'observed original request/capture time order')
        accepted_ns = time.monotonic_ns()
        edge = {
            'schema': 'hepta.gaussian-pairwise.actual-native-history-edge.r0',
            'index': index, 'case': label, 'function': function, 'return': code,
            'state_input_source': 'none-seed' if index == 0 else 'previous-original-native-captured-output',
            'previous_capture_file': previous_capture,
            'state_input_sha256': None if prior_native is None else digest(prior_native),
            'original_request_file': f'processes/{index:02d}.request.json',
            'original_request_sha256': process['request']['sha256'],
            'original_process_index': index, 'original_pid': process['object'].pid,
            'control_sha256': digest(ctl), 'model_sha256': digest(model),
            'model_id_hex': model[32:64].hex(), 'synthetic_generation': 7,
            'input_cursor': cursor, 'output_cursor': target, 'input_sequence': cursor,
            'output_sequence': target, 'successful_advance': 1 <= index <= 64,
            'previous_edge_sha256': previous_edge_sha,
            'actual_captured_output': retained[-1], 'all_captured_buffers': retained,
            'independent_expected_output_sha256': digest(expected_output),
            'post_call_current_frame_sha256': digest(actual_output if code == 0 else current_native),
            'monotonic_ns': {'previous_edge_persisted': None if previous_persisted_ns is None else str(previous_persisted_ns),
                             'intent_persisted': str(intent_persisted_ns), 'helper_enter': str(helper_enter_ns),
                             'request_observed': process['request_observed_monotonic_ns'],
                             'request_persisted': process['request_persisted_monotonic_ns'],
                             'helper_returned': str(helper_returned_ns),
                             'capture_files_persisted': str(capture_files_persisted_ns), 'accepted': str(accepted_ns)},
            'measured_native_ns': str(measured), 'original_child_wall_ns': str(wall),
            'time_scope': 'same parent monotonic execution observations; no external observation timestamp',
            'business_observation_authority': False, 'audit_hash_IS_signature_or_permission': False}
        edge_file = f'CAUSAL_EDGE_{index:02d}.json'
        edge_identity = write_json(RUNTIME / edge_file, edge)
        edge_persisted_ns = time.monotonic_ns()
        require(accepted_ns <= edge_persisted_ns, 'edge custody order')
        audit_chain = hashlib.sha256(b'hepta.gaussian.native-history.audit.v1\0' + audit_chain
                                     + bytes.fromhex(edge_identity['sha256'])).digest()
        edges.append({'index': index, 'edge_file': edge_file, **edge_identity,
                      'edge_persisted_monotonic_ns': str(edge_persisted_ns), 'audit_chain_sha256': audit_chain.hex()})
        previous_edge_sha = edge_identity['sha256']
        previous_persisted_ns = edge_persisted_ns
        if code == 0:
            # Sole state transition: actual original post-exit capture, never expected[target].
            current_native = actual_output
            previous_capture = retained[-1]['actual_bytes_file']
            native_frames.append({'cursor': target, 'sequence': target,
                                  'captured_output_file': previous_capture, 'sha256': digest(current_native),
                                  'original_process_index': index, 'edge_sha256': previous_edge_sha})
            HISTORY_FRAMES_OBSERVED += 1
            if index > 0:
                HISTORY_STEPS_OBSERVED += 1
        else:
            require(current_native is prior_native, 'rejected call cannot replace accepted native state')
        NATIVE_OBSERVED += 1
        PHASE = None
    require(HISTORY_FRAMES_OBSERVED == 65 and HISTORY_STEPS_OBSERVED == 64
            and NATIVE_OBSERVED == 66 and CAPTURES_OBSERVED == 263
            and current_native == expected[64], 'full real history and explicit exhaustion coverage')
    history = {'schema': 'hepta.gaussian-pairwise.actual-native-history.r0',
               'source_sha256': SOURCE_SHA, 'ELF_sha256': ELF_SHA, 'model_sha256': digest(model),
               'observations': [0] * 64, 'frames': native_frames, 'edges': edges,
               'final_actual_capture_file': previous_capture, 'final_actual_frame_sha256': digest(current_native),
               'audit_chain_sha256': audit_chain.hex(), 'seed_calls': 1, 'successful_steps': 64,
               'post_T64_rejection': {'native_calls': 1, 'return': 10, 'state_and_output_unchanged': True},
               'state_input_oracle_injection': False, 'native_scalar_calls': 0, 'VM_cases': 0,
               'post_T64_next_forecast_supported': False, 'business_owner_or_observation_authority': False,
               'causal_scope': 'sequential original native captures within this one frozen synthetic trajectory'}
    write_json(RUNTIME / 'ACTUAL_NATIVE_HISTORY.private.json', history)
    return history


def assert_tmpfs(path):
    path = str(path.resolve())
    entries = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, sep, right = line.partition(' - ')
        require(bool(sep), 'mount metadata format')
        parts = left.split()
        mount = parts[4].replace('\\040', ' ').replace('\\011', '\t').replace('\\134', '\\')
        if path == mount or path.startswith(mount.rstrip('/') + '/'):
            entries.append((len(mount), mount, parts[2], right.split()[0]))
    require(entries, 'runtime mount missing')
    _, mount, device, filesystem = max(entries)
    require(filesystem == 'tmpfs', 'new execution scratch requires observed tmpfs')
    return {'mount': mount, 'device': device, 'filesystem': filesystem}


def closed_archive(destination):
    rows = tree_files(RUNTIME, 64 * MIB)
    require(len(rows) <= 1024, 'closed member count')
    originals, members = [], []
    for row in rows:
        data = read_file(RUNTIME / row['path'])
        require(len(data) == row['bytes'], 'closed member changed')
        originals.append((row['path'], data))
        members.append({**row, 'sha256': digest(data)})
    index = canonical({'schema': 'hepta.gaussian-pairwise.native-history.closed-members.r0',
                       'files': members})
    with destination.open('xb') as raw:
        os.chmod(destination, 0o600)
        with zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in originals + [('CLOSED_MEMBER_INDEX.json', index)]:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.external_attr = 0o100600 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data, compresslevel=6)
        raw.flush()
        os.fsync(raw.fileno())
    archive = read_file(destination)
    with zipfile.ZipFile(destination) as z:
        require(z.namelist() == [name for name, _ in originals] + ['CLOSED_MEMBER_INDEX.json']
                and z.testzip() is None, 'closed archive names/CRC')
        for name, data in originals + [('CLOSED_MEMBER_INDEX.json', index)]:
            require(z.read(name) == data, 'closed archive complete-byte equality')
    require(tree_files(RUNTIME, 64 * MIB) == rows, 'closed tree namespace changed')
    for row in members:
        require(digest(read_file(RUNTIME / row['path'])) == row['sha256'], 'closed tree bytes changed')
    fsync_dir(destination.parent)
    return {'members': len(members) + 1, 'payload_files': len(members),
            'payload_bytes': sum(row['bytes'] for row in members),
            'bytes': len(archive), 'sha256': digest(archive),
            'complete_member_byte_and_CRC_readback': True}


def assert_preparation(preparation, manifest):
    result = json.loads(guard_file(preparation / 'PREPARATION_RESULT.json', manifest['preparation_result']))
    require(result['status'] == 'prepared_pending_separate_VM_native_request_review'
            and result['Hepta_imports'] == result['VM'] == result['native'] == 0
            and result['manifest_sha256'] == manifest['preparation_manifest']['sha256'],
            'exact original preparation result')
    require(not os.path.lexists(preparation / 'PREPARATION_FAILURE.json'), 'preparation failure present')
    guard_file(preparation / 'PREPARATION_MANIFEST.private.json', manifest['preparation_manifest'])
    guard_file(preparation / 'PREPARED_RAW.zip', manifest['prepared_archive'])
    runtime = json.loads(guard_file(preparation / 'PREPARATION_RUNTIME.private.json', manifest['prepared_runtime']))
    for row in runtime['files']:
        guard_file(row['path'], row)
    return result


def main():
    global EVIDENCE, RUNTIME, SOURCE, SUCCESS, EVIDENCE_CREATED, RUNTIME_CREATED
    require(len(sys.argv) == 3, 'exact manifest path and SHA required')
    raw_manifest = read_file(sys.argv[1], 128 * 1024)
    require(digest(raw_manifest) == sys.argv[2], 'history manifest identity')
    manifest = json.loads(raw_manifest)
    require(manifest['limits'] == EXPECTED_LIMITS, 'frozen history limits differ')
    preparation = Path(manifest['preparation'])
    EVIDENCE, RUNTIME, SOURCE = (Path(manifest[name]) for name in ('evidence', 'runtime', 'compiler_source'))
    require(all(path.is_absolute() and path.parent.resolve() == path.parent
                for path in (preparation, EVIDENCE, RUNTIME, SOURCE)), 'canonical parent paths')
    require(not os.path.lexists(EVIDENCE) and not os.path.lexists(RUNTIME), 'create-only history attempt')
    require(sys.platform == 'linux' and sys.byteorder == 'little' and platform.machine() == 'x86_64'
            and platform.python_implementation() == 'CPython' and tuple(sys.version_info[:3]) == (3, 14, 4)
            and (sys.flags.isolated, sys.flags.no_site, sys.flags.dont_write_bytecode) == (1, 1, 1),
            'exact original isolated Python')
    require(not any(key.startswith('HEPTA_HIA_') for key in os.environ), 'inherited HIA selector')
    require(not os.environ.get('LD_PRELOAD') and not os.environ.get('LD_LIBRARY_PATH'), 'loader override')
    require(free_bytes(EVIDENCE.parent) >= 512 * MIB and free_bytes(RUNTIME.parent) >= 256 * MIB,
            'initial storage budget')
    mount = assert_tmpfs(RUNTIME.parent)
    affinity = sorted(os.sched_getaffinity(0))
    require(affinity, 'empty affinity')
    os.sched_setaffinity(0, {affinity[0]})
    require(os.sched_getaffinity(0) == {affinity[0]}, 'one CPU affinity pin')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * MIB, 2 * 1024 * MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (600, 610))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * MIB, 64 * MIB))
    EVIDENCE.mkdir(mode=0o700)
    EVIDENCE_CREATED = True
    RUNTIME.mkdir(mode=0o700)
    RUNTIME_CREATED = True
    for name in ('scratch', 'processes', 'captured', 'expected_prefix'):
        (RUNTIME / name).mkdir(mode=0o700)
    signal.signal(signal.SIGALRM, monitor)
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    require(os.environ.get('TMPDIR') == str(RUNTIME), 'private temporary-root binding')
    guard_file(Path(__file__), manifest['runner'])
    guard_file(Path(sys.executable).resolve(strict=True), manifest['python'])
    guard_file(Path(sys.argv[1]).parent / 'HISTORY_PROTOCOL_R0.json', manifest['protocol'])
    before_preparation = assert_preparation(preparation, manifest)
    source_inventory = json.loads(guard_file(manifest['compiler_inventory']['path'], manifest['compiler_inventory']))
    dependency_inventory = json.loads(guard_file(manifest['dependency_inventory']['path'], manifest['dependency_inventory']))
    source_before = source_guard(SOURCE, source_inventory)
    dependencies_before = dependency_guard(dependency_inventory)
    core = guard_file(preparation / 'compiled' / 'CANONICAL_CORE.json', manifest['canonical_core'])
    elf = guard_file(preparation / 'compiled' / 'gaussian_pairwise_r2.so', manifest['elf'])
    require(digest(core) == CORE_SHA and digest(elf) == ELF_SHA, 'original closed artifact identities')
    panel, old_scalar_cases, old_buffer_cases, contents = load_panel(preparation, manifest)
    require(len(old_scalar_cases) == 16 and len(old_buffer_cases) == 20,
            'original prepared panel retained; these old cases are not executed')
    del old_scalar_cases, old_buffer_cases
    spec, model, initial_output, seed_control, controls, last_control, expected = load_history_inputs(contents, manifest)
    signatures = assert_previous_numeric(manifest)
    write_json(EVIDENCE / 'RUN_INTENT.private.json', {
        'manifest_sha256': digest(raw_manifest), 'source_before': source_before,
        'dependencies_before': dependencies_before, 'history_inputs': manifest['history_inputs'],
        'original_numeric_archive': manifest['original_numeric_archive'],
        'original_affinity': affinity, 'pinned_affinity': [affinity[0]], 'mount': mount,
        'native_seed_calls': 1, 'native_successful_steps': 64, 'native_t64_rejections': 1,
        'native_calls': 66, 'captures': 263, 'VM': 0, 'new_verification_requests': 0,
        'new_compiler': 0, 'new_oracle_generation': 0, 'automatic_retry': False,
        'scope': 'actual serial native synthetic history; no live observation or business owner',
        'limits': EXPECTED_LIMITS})
    write_file(RUNTIME / 'FROZEN_CORE.json', core)
    write_file(RUNTIME / 'FROZEN_ELF.so', elf)
    write_file(RUNTIME / 'FROZEN_HISTORY_INPUTS.json', guard_file(Path(sys.argv[1]).parent / 'HISTORY_INPUTS_R0.json', manifest['history_inputs']))
    write_json(RUNTIME / 'ORIGINAL_ABI_REUSE.json', {'original_raw_abi': manifest['original_verified_abi'],
               'original_numeric_archive': manifest['original_numeric_archive'],
               'native_signatures': signatures, 'new_verify_program_calls': 0,
               'native_scalar_exports_used': [], 'Core_VM': 0})
    for cursor, expected_frame in enumerate(expected):
        write_file(RUNTIME / 'expected_prefix' / f'frame_{cursor:02d}.bin', expected_frame)
    sys.addaudithook(audit)
    sys.path.insert(0, manifest['dependency_site_root'])
    sys.path.insert(0, str(SOURCE))
    from hepta.hia_agent_runner import run_native_batch
    loaded_before = runtime_inventory()
    write_json(RUNTIME / 'LOADED_RUNTIME_BEFORE.private.json', loaded_before)
    monitor()
    sys.setprofile(observer)
    try:
        history = native_history(elf, signatures, spec, model, initial_output,
                                 seed_control, controls, last_control, expected, run_native_batch)
    finally:
        sys.setprofile(None)
    cleanup = cleanup_children()
    require(len(cleanup) == len(PROCESSES) == len(COMMUNICATIONS) == 66
            and all(row.get('returncode') == 0 and row.get('group_absent') is True for row in cleanup),
            'all original children and process groups terminal')
    require(len(CALLS) == 66 and all(row['returned'] is True for row in CALLS)
            and NATIVE_OBSERVED == 66 and CAPTURES_OBSERVED == 263
            and HISTORY_FRAMES_OBSERVED == 65 and HISTORY_STEPS_OBSERVED == 64,
            'complete actual history and exhaustion coverage')
    require(len(EVENTS) == 132 and all(row['method'] == 'run_native_batch' for row in EVENTS)
            and sum(row['event'] == 'call' for row in EVENTS) == 66
            and sum(row['event'] == 'return' for row in EVENTS) == 66, 'original method event balance')
    require(not list((RUNTIME / 'scratch').iterdir()), 'original temporary execution directories not released')
    require(not any(key.startswith('HEPTA_HIA_') for key in os.environ)
            and os.sched_getaffinity(0) == {affinity[0]}, 'selector or affinity changed')
    source_after = source_guard(SOURCE, source_inventory)
    dependencies_after = dependency_guard(dependency_inventory)
    require(source_after == source_before and dependencies_after == dependencies_before,
            'source/dependency before-after identity')
    require(assert_preparation(preparation, manifest) == before_preparation
            and assert_previous_numeric(manifest) == signatures, 'original prerequisites changed')
    after_panel, unused_scalar, unused_buffers, after_contents = load_panel(preparation, manifest)
    del unused_scalar, unused_buffers
    require(after_panel == panel and after_contents == contents, 'original panel changed')
    require(load_history_inputs(after_contents, manifest)
            == (spec, model, initial_output, seed_control, controls, last_control, expected),
            'history inputs or comparison snapshots changed')
    require(guard_file(preparation / 'compiled' / 'CANONICAL_CORE.json', manifest['canonical_core']) == core
            and guard_file(preparation / 'compiled' / 'gaussian_pairwise_r2.so', manifest['elf']) == elf,
            'original artifacts changed')
    for row in loaded_before['files']:
        guard_file(row['path'], row)
    write_json(RUNTIME / 'LOADED_RUNTIME_AFTER.private.json', runtime_inventory())
    write_json(RUNTIME / 'SOURCE_GUARDS.json', {'source_before': source_before, 'source_after': source_after,
               'dependencies_before': dependencies_before, 'dependencies_after': dependencies_after,
               'all_prepared_inputs_unchanged': True, 'all_history_inputs_unchanged': True,
               'original_numeric_prerequisite_unchanged': True, 'original_compiled_bytes_unchanged': True,
               'scope': 'source and input before/after execution, before archive; runtime artifacts rechecked after archive'})
    write_json(RUNTIME / 'ORIGINAL_PROCESS_RECORDS.private.json', process_records())
    write_json(RUNTIME / 'ORIGINAL_METHOD_EVENTS.json', EVENTS)
    write_json(RUNTIME / 'CALLS.json', CALLS)
    parent_usage, child_usage = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    write_json(RUNTIME / 'COST_OBSERVATIONS.json', {
        'parent_user_cpu_seconds': parent_usage.ru_utime, 'parent_system_cpu_seconds': parent_usage.ru_stime,
        'child_user_cpu_seconds': child_usage.ru_utime, 'child_system_cpu_seconds': child_usage.ru_stime,
        'parent_maxrss_kib_linux': parent_usage.ru_maxrss, 'children_maxrss_kib_linux_not_sum': child_usage.ru_maxrss,
        'native_measured_call_ns': str(NATIVE_CALL_NS), 'native_original_child_wall_ns': str(NATIVE_WALL_NS),
        'performance_superiority_claim': False})
    closed = {'schema': 'hepta.gaussian-pairwise.native-history.closed.r0',
              'all_66_original_children_reaped': True, 'all_original_groups_absent': True,
              'original_scratch_released': True, 'cleanup': cleanup, 'VM': 0,
              'compiler_emissions': 0, 'service_instances': 0, 'adopt': 0, 'business_owner': 0,
              'native_history_IS_business_permission': False}
    write_json(RUNTIME / 'CLOSED.json', closed)
    write_json(EVIDENCE / 'CLOSED.json', closed)
    archive = closed_archive(EVIDENCE / 'CLOSED_RAW.zip')
    monitor()
    result = {'schema': 'hepta.gaussian-pairwise.native-history.result.r0', 'status': 'passed',
              'manifest_sha256': digest(raw_manifest), 'source_sha256': SOURCE_SHA,
              'canonical_core_sha256': CORE_SHA, 'compiled_elf_sha256': ELF_SHA,
              'history_inputs_sha256': manifest['history_inputs']['sha256'],
              'original_panel_sha256': manifest['panel']['sha256'], 'archive': archive,
              'native_calls': 66, 'native_seed_calls': 1, 'native_successful_steps': 64,
              'actual_successful_native_frames': 65, 'native_full_captured_buffers': 263,
              'post_T64_native_rejections': 1, 'post_T64_return': 10,
              'final_actual_frame_sha256': history['final_actual_frame_sha256'],
              'audit_chain_sha256': history['audit_chain_sha256'], 'state_oracle_injection': False,
              'new_oracle_generation': 0, 'new_verify_program_calls': 0, 'Core_VM': 0,
              'new_compiler_emissions': 0, 'service_instances': 0, 'adopt': 0,
              'measured_native_call_ns': str(NATIVE_CALL_NS), 'original_native_child_wall_ns': str(NATIVE_WALL_NS),
              'elapsed_before_result_seconds': time.monotonic() - START,
              'full_outer_elapsed': 'take only from original outer receipt, not this pre-result interval',
              'native_prefix_history_scope': 'one frozen uniform-prior all-minus sequence only',
              'post_T64_next_forecast_qualified': False, 'business_owner_or_observation_authority': False,
              'arbitrary_history_or_model_qualified': False, 'alias_injection_qualified': False,
              'whole_backend_refinement_proved': False, 'automatic_retry': False}
    write_json(EVIDENCE / 'RUN_RESULT.json', result)
    monitor()
    print(json.dumps({'status': 'passed', 'native_calls': 66, 'native_steps': 64,
                      'actual_frames': 65, 'captured_buffers': 263, 'post_T64_return': 10,
                      'VM': 0, 'compiler': 0, 'archive': archive}), flush=True)
    fsync_dir(EVIDENCE)
    monitor()
    SUCCESS = True
    signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        sys.setprofile(None)
        signal.setitimer(signal.ITIMER_REAL, 0)
        cleanup = cleanup_children()
        if EVIDENCE_CREATED:
            failure = {'schema': 'hepta.gaussian-pairwise.native-history.failure.r0',
                       'status': 'failed_or_unresolved', 'type': type(exc).__name__, 'message': str(exc),
                       'traceback': traceback.format_exc(), 'elapsed_seconds': time.monotonic() - START,
                       'expired': EXPIRED, 'cleanup': cleanup, 'calls_entered': CALLS,
                       'original_processes': process_records(), 'method_events': EVENTS,
                       'Core_VM': 0, 'history_frames_checked_pass': HISTORY_FRAMES_OBSERVED,
                       'history_steps_checked_pass': HISTORY_STEPS_OBSERVED, 'new_oracle_generation': 0,
                       'native_cases_checked_pass': NATIVE_OBSERVED,
                       'native_complete_buffers_checked_pass': CAPTURES_OBSERVED,
                       'native_execution_may_have_occurred': any(row['kind'] == 'native' for row in CALLS),
                       'unconfirmed_call_counts': 'Retain raw original reports; an entered call without a valid terminal report is not zero execution.',
                       'compiler_emissions': 0, 'service_instances': 0, 'adopt': 0,
                       'partial_custody_has_separate_record': True,
                       'automatic_retry': False}
            try:
                write_json(EVIDENCE / 'FAILURE.json', failure)
            except BaseException:
                traceback.print_exc()
            if RUNTIME_CREATED:
                try:
                    partial = closed_archive(EVIDENCE / 'PARTIAL_RAW.zip')
                    write_json(EVIDENCE / 'FAILURE_CUSTODY.json', {
                        'status': 'partial_bytes_preserved_not_qualification', 'archive': partial,
                        'cleanup': cleanup, 'original_failure_unchanged': True})
                except BaseException as custody_error:
                    try:
                        write_json(EVIDENCE / 'FAILURE_CUSTODY.json', {
                            'status': 'partial_custody_unresolved', 'type': type(custody_error).__name__,
                            'message': str(custody_error), 'cleanup': cleanup,
                            'original_failure_unchanged': True})
                    except BaseException:
                        traceback.print_exc()
        traceback.print_exc()
        raise SystemExit(1)
