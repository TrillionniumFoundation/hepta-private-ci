"""Independent finite VM/native gate over the original closed R2 Core and ELF.

No compilation, service, adoption or business-owner construction. Expected
files must already be fixed by a separately completed Fraction preparation.
Actual native frames come from the original post-exit buffer capture API.
"""
from __future__ import annotations
import hashlib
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
EXPECTED_LIMITS = {
    'wall_trigger_seconds': 620, 'supervisor_seconds': 720,
    'reference_batch_wall_ms': 480000,
    'native_child_wall_ms': 5000, 'native_child_wall_total_ms': 100000,
    'measured_native_calls_total_ns': 5000000000,
    'reference_scalar_steps_per_case': 1000000,
    'reference_buffer_steps_per_case': 10000000,
    'core_heap_bytes': 16777216, 'child_address_space_bytes': 536870912,
    'parent_address_space_bytes': 2147483648,
    'parent_cpu_soft_seconds': 600, 'parent_cpu_hard_seconds': 610,
    'file_bytes': 67108864, 'evidence_bytes': 134217728,
    'runtime_bytes': 67108864, 'closed_payload_bytes': 67108864,
    'minimum_durable_free_bytes': 536870912, 'minimum_runtime_free_bytes': 268435456,
    'durable_free_abort_bytes': 134217728, 'runtime_free_abort_bytes': 67108864,
}
EVIDENCE = RUNTIME = SOURCE = PHASE = None
EXPIRED = SUCCESS = False
EVIDENCE_CREATED = RUNTIME_CREATED = False
PROCESSES, EVENTS, CALLS = [], [], []
COMMUNICATIONS = {}
REFERENCE_OBSERVED = NATIVE_OBSERVED = CAPTURES_OBSERVED = 0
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
        require(not EXPIRED and len(PROCESSES) <= 21, 'child count or expired request')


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
        require(PHASE is not None and len(PROCESSES) < 21, 'unexpected child construction')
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
                write_file(RUNTIME / 'processes' / f"{row['index']:02d}.request.json", data)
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
        require(len(EVENTS) <= 128, 'method event bound')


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


def check_vm_observation(row, case, *, borrowed):
    require(row['status'] == 'returned' and row['values'] == case['expected']['values'],
            'VM result differs from independent exact oracle')
    ledger = row['ledger']
    limit = 10000000 if borrowed else 1000000
    require(ledger['schema'] == 'hepta.hia.program-execution.v1'
            and ledger['status'] == 'returned' and ledger['program_sha256'] == CORE_SHA
            and ledger['function'] == case['function'] and ledger['input_sha256'] == CORE_SHA
            and ledger['values'] == case['expected']['values'] and ledger['word_bits'] == 64
            and ledger['source_used'] is False and type(ledger['steps']) is int
            and 0 < ledger['steps'] <= limit, 'original Core VM ledger binding')
    resources = ledger['resources']
    require(resources['live_owners'] == resources['live_bytes'] == resources['live_local_loans'] == 0
            and resources['allocations'] == resources['frees']
            and resources['owners_created'] == resources['owners_dropped']
            and resources['loans_started'] == resources['loans_ended']
            and resources['peak_bytes'] <= 16 * MIB, 'original VM resources not closed')
    if borrowed:
        require(row['buffers'] == case['expected']['buffers'], 'VM full-buffer digest mismatch')
        require(ledger['external_buffers'] == {
            'profile': BUFFER_PROFILE,
            'byte_length': sum(b['byte_length'] for b in case['expected']['buffers']),
            'distinct_roots': len(case['arguments']), 'included_in_core_heap_ledger': False},
            'original VM external-root extent')
        bound = 2606801 if case['function'] == 'gp_seed' else 7328998
        require(ledger['steps'] <= bound, 'published source-level static bound exceeded')
    return {'function': case['function'], 'steps': ledger['steps'], 'resources': resources,
            'values_decimal': [str(value) for value in row['values']],
            'buffers': row.get('buffers'), 'scope': 'VM exact scalars and original full-buffer digests'}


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


def reference_phase(program, scalar, buffers, api):
    global PHASE, REFERENCE_OBSERVED
    cases = scalar + buffers
    PHASE = {'label': 'reference', 'mode': 'reference', 'timeout_ms': 480000,
             'artifact_sha256': CORE_SHA, 'cases': cases, 'signatures': {}}
    write_json(RUNTIME / 'REFERENCE_INTENT.json', {
        'cases': len(cases), 'scalar_cases': 16, 'borrowed_cases': 20,
        'workload_sha256': digest(canonical(cases)), 'timeout_ms': 480000,
        'scalar_step_limit': 1000000, 'borrowed_step_limit': 10000000,
        'automatic_retry': False})
    call = {'kind': 'reference', 'entered': True, 'returned': False, 'expected_cases': 36}
    CALLS.append(call)
    result = api(program, cases, timeout_ms=480000, memory_bytes=512 * MIB,
                 foreign_buffer_exports=EXPORTS, _temporary_root=RUNTIME / 'scratch')
    call['returned'] = True
    write_json(RUNTIME / 'REFERENCE_RESULT.json', result)
    report = observe_library_result(result, 0)
    require(report['schema'] == 'hepta.hia.agent.reference-observation.v1'
            and report['artifact_sha256'] == CORE_SHA and report['native_code_executed'] is False
            and report['planned_cases'] == report['completed_cases'] == 36
            and len(report['observations']) == 36, 'complete original 36-case reference batch')
    checks = []
    for index, (row, case) in enumerate(zip(report['observations'], cases)):
        checks.append(check_vm_observation(row, case, borrowed=index >= 16))
        REFERENCE_OBSERVED += 1
    write_json(RUNTIME / 'REFERENCE_CHECKS.json', {'checks': checks, 'passed': len(checks)})
    PHASE = None
    return checks


def native_phases(elf, signatures, panel, buffers, contents, api):
    global PHASE, NATIVE_OBSERVED, CAPTURES_OBSERVED, NATIVE_CALL_NS, NATIVE_WALL_NS
    checks = []
    for index, (panel_case, case) in enumerate(zip(panel['buffer_cases'], buffers)):
        monitor()
        require(NATIVE_CALL_NS < 5000000000 and NATIVE_WALL_NS < 100000000000,
                'cumulative native measured-call or subprocess wall budget exhausted')
        PHASE = {'label': 'native_' + panel_case['id'], 'mode': 'native', 'timeout_ms': 5000,
                 'artifact_sha256': ELF_SHA, 'cases': [case], 'signatures': signatures}
        write_json(RUNTIME / f'NATIVE_INTENT_{index:02d}.json', {
            'case': panel_case['id'], 'case_sha256': digest(canonical(case)),
            'image_sha256': ELF_SHA, 'timeout_ms': 5000, 'repetitions': 1, 'warmup': 0,
            'measured_call_ns_remaining': 5000000000 - NATIVE_CALL_NS,
            'subprocess_wall_ns_remaining': 100000000000 - NATIVE_WALL_NS,
            'capture_source': 'original parent backing after confirmed child termination',
            'automatic_retry': False})
        call = {'kind': 'native', 'case': panel_case['id'], 'entered': True,
                'returned': False, 'expected_cases': 1}
        CALLS.append(call)
        result = api(elf, signatures, [case], warmup=0, repetitions=1,
                     timeout_ms=5000, memory_bytes=512 * MIB,
                     foreign_buffer_exports=EXPORTS, capture_buffers=True,
                     _temporary_root=RUNTIME / 'scratch')
        call['returned'] = True
        retained = retained_native_result(index, result)
        report = observe_library_result(result, index + 1)
        require(report['schema'] == 'hepta.hia.agent.native-observation.v1'
                and report['artifact_sha256'] == ELF_SHA
                and report['planned_cases'] == report['completed_cases'] == report['measured_calls'] == 1
                and len(report['observations']) == 1, 'exactly one native call per capture')
        row = report['observations'][0]
        require(row['status'] == 'returned' and row['mismatch'] is False
                and row['values'] == case['expected']['values']
                and row['buffers'] == case['expected']['buffers'], 'native result differs from oracle')
        require(result['buffer_snapshots'] == [{'case': 0, 'buffers': case['expected']['buffers']}],
                'original native post-exit digest equality')
        actual_captures = result['captured_buffers']
        require(len(actual_captures) == len(panel_case['expected_buffers']), 'complete native capture count')
        for position, (actual, expected) in enumerate(zip(actual_captures, panel_case['expected_buffers'])):
            expected_bytes = contents[expected['file']['path']]
            require(actual['argument'] == position and actual['kind'] == expected['kind']
                    and actual['byte_length'] == len(expected_bytes)
                    and actual['sha256'] == digest(actual['data'])
                    and actual['data'] == expected_bytes, 'complete original native byte mismatch')
            CAPTURES_OBSERVED += 1
        ns = int(report['total_native_ns'])
        wall = int(result['wall_ns'])
        require(0 <= ns == int(row['elapsed_ns']) and 0 < wall <= 5000000000,
                'original measured call / entire child wall accounting')
        NATIVE_CALL_NS += ns
        NATIVE_WALL_NS += wall
        require(NATIVE_CALL_NS <= 5000000000 and NATIVE_WALL_NS <= 100000000000,
                'cumulative native measured-call or subprocess wall limit exceeded')
        NATIVE_OBSERVED += 1
        checks.append({'case': panel_case['id'], 'values': row['values'], 'actual_buffers': retained,
                       'all_complete_native_bytes_equal': True, 'measured_call_ns': str(ns),
                       'original_subprocess_wall_ns': str(wall)})
        PHASE = None
    write_json(RUNTIME / 'NATIVE_CHECKS.json', {'checks': checks, 'cases': len(checks),
               'captures': CAPTURES_OBSERVED, 'measured_call_ns': str(NATIVE_CALL_NS),
               'original_subprocess_wall_ns': str(NATIVE_WALL_NS)})
    return checks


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
    require(len(rows) <= 512, 'closed member count')
    originals, members = [], []
    for row in rows:
        data = read_file(RUNTIME / row['path'])
        require(len(data) == row['bytes'], 'closed member changed')
        originals.append((row['path'], data))
        members.append({**row, 'sha256': digest(data)})
    index = canonical({'schema': 'hepta.gaussian-pairwise.original-numeric.closed-members.r0',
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
    require(digest(raw_manifest) == sys.argv[2], 'numeric manifest identity')
    manifest = json.loads(raw_manifest)
    require(manifest['limits'] == EXPECTED_LIMITS, 'numeric limits differ')
    preparation = Path(manifest['preparation'])
    EVIDENCE = Path(manifest['evidence'])
    RUNTIME = Path(manifest['runtime'])
    SOURCE = Path(manifest['compiler_source'])
    require(all(path.is_absolute() and path.parent.resolve() == path.parent
                for path in (preparation, EVIDENCE, RUNTIME, SOURCE)), 'canonical parent paths')
    require(not os.path.lexists(EVIDENCE) and not os.path.lexists(RUNTIME), 'create-only numeric attempt')
    require(sys.platform == 'linux' and sys.byteorder == 'little'
            and platform.machine() == 'x86_64' and platform.python_implementation() == 'CPython'
            and tuple(sys.version_info[:3]) == (3, 14, 4)
            and (sys.flags.isolated, sys.flags.no_site, sys.flags.dont_write_bytecode) == (1, 1, 1),
            'exact isolated numeric Python')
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
    for name in ('scratch', 'processes', 'captured'):
        (RUNTIME / name).mkdir(mode=0o700)
    signal.signal(signal.SIGALRM, monitor)
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    require(os.environ.get('TMPDIR') == str(RUNTIME), 'private temporary-root binding')
    guard_file(Path(__file__), manifest['runner'])
    guard_file(Path(sys.executable).resolve(strict=True), manifest['python'])
    guard_file(Path(sys.argv[1]).parent / 'NUMERIC_PROTOCOL_R0.json', manifest['protocol'])
    before_preparation = assert_preparation(preparation, manifest)
    source_inventory = json.loads(guard_file(manifest['compiler_inventory']['path'], manifest['compiler_inventory']))
    dependency_inventory = json.loads(guard_file(manifest['dependency_inventory']['path'], manifest['dependency_inventory']))
    source_before = source_guard(SOURCE, source_inventory)
    dependencies_before = dependency_guard(dependency_inventory)
    core = guard_file(preparation / 'compiled' / 'CANONICAL_CORE.json', manifest['canonical_core'])
    elf = guard_file(preparation / 'compiled' / 'gaussian_pairwise_r2.so', manifest['elf'])
    require(digest(core) == CORE_SHA and digest(elf) == ELF_SHA, 'original closed Core/image')
    panel, scalar, buffers, contents = load_panel(preparation, manifest)
    write_json(EVIDENCE / 'RUN_INTENT.private.json', {
        'manifest_sha256': digest(raw_manifest), 'source_before': source_before,
        'dependencies_before': dependencies_before, 'panel_manifest': manifest['panel_manifest'],
        'scalar_cases': 16, 'buffer_reference_cases': 20, 'native_capture_cases': 20,
        'native_scalar_division': 0, 'automatic_retry': False,
        'original_affinity': affinity, 'pinned_affinity': [affinity[0]], 'mount': mount,
        'scope': 'finite original library VM/native byte qualification; no business owner or native prefix history',
        'limits': EXPECTED_LIMITS})
    write_file(RUNTIME / 'FROZEN_CORE.json', core)
    write_file(RUNTIME / 'FROZEN_ELF.so', elf)
    write_json(RUNTIME / 'FROZEN_REFERENCE_CASES.json', scalar + buffers)
    write_json(RUNTIME / 'FROZEN_NATIVE_CASES.json', buffers)
    write_file(RUNTIME / 'ORIGINAL_PANEL.json', contents['PANEL.json'])
    sys.addaudithook(audit)
    sys.path.insert(0, manifest['dependency_site_root'])
    sys.path.insert(0, str(SOURCE))
    from hepta.hia_program import verify_program
    from hepta.hia_agent_runner import run_reference_batch, run_native_batch
    program = verify_program(core)
    document = program.as_dict()
    require(program.canonical_bytes == core and program.sha256 == CORE_SHA
            and document['schema'] == 'hepta.hia.program.v9' and len(document['functions']) == 16
            and program.scalar_entrypoints == SCALAR_EXPORTS, 'original official Core verification and exports')
    signatures = {}
    for name, extent in EXPORTS:
        fn = next(fn for fn in document['functions'] if fn['name'] == name)
        params = [param['type'] for param in fn['params']]
        require(params == (['readbuf', 'readbuf', 'mutbuf'] if name == 'gp_seed'
                           else ['readbuf', 'readbuf', 'readbuf', 'mutbuf'])
                and fn['returns'] == ['u32'], 'exact two native buffer ABIs')
        signatures[name] = {'params': params, 'returns': fn['returns'],
                            'abi': BUFFER_PROFILE, 'max_buffer_bytes': extent}
    write_json(RUNTIME / 'VERIFIED_ABI.json', {'Core_schema': document['schema'],
               'Core_scalar_entries': sorted(program.scalar_entrypoints), 'native_signatures': signatures,
               'canonical_sha256': program.sha256, 'native_scalar_division': False})
    loaded_before = runtime_inventory()
    write_json(RUNTIME / 'LOADED_RUNTIME_BEFORE.private.json', loaded_before)
    monitor()
    sys.setprofile(observer)
    try:
        vm_checks = reference_phase(program, scalar, buffers, run_reference_batch)
        native_checks = native_phases(elf, signatures, panel, buffers, contents, run_native_batch)
    finally:
        sys.setprofile(None)
    cleanup = cleanup_children()
    require(len(cleanup) == len(PROCESSES) == len(COMMUNICATIONS) == 21
            and all(row.get('returncode') == 0 and row.get('group_absent') is True for row in cleanup),
            'all original child processes must be terminal')
    require(len(CALLS) == 21 and all(row['returned'] is True for row in CALLS)
            and REFERENCE_OBSERVED == 36 and NATIVE_OBSERVED == 20 and CAPTURES_OBSERVED == 75,
            'complete finite call/capture coverage')
    require(sum(row['method'] == 'run_reference_batch' and row['event'] == 'call' for row in EVENTS) == 1
            and sum(row['method'] == 'run_reference_batch' and row['event'] == 'return' for row in EVENTS) == 1
            and sum(row['method'] == 'run_native_batch' and row['event'] == 'call' for row in EVENTS) == 21
            and sum(row['method'] == 'run_native_batch' and row['event'] == 'return' for row in EVENTS) == 21,
            'original library method event balance')
    require(not list((RUNTIME / 'scratch').iterdir()), 'original temporary execution directory not released')
    require(not any(key.startswith('HEPTA_HIA_') for key in os.environ)
            and os.sched_getaffinity(0) == {affinity[0]}, 'selector or affinity changed')
    source_after = source_guard(SOURCE, source_inventory)
    dependencies_after = dependency_guard(dependency_inventory)
    require(source_after == source_before and dependencies_after == dependencies_before,
            'source/dependency before-after identity')
    require(assert_preparation(preparation, manifest) == before_preparation, 'original preparation changed')
    after_panel, after_scalar, after_buffers, after_contents = load_panel(preparation, manifest)
    require((after_panel, after_scalar, after_buffers, after_contents) == (panel, scalar, buffers, contents),
            'original expected/input bytes changed during qualification')
    require(guard_file(preparation / 'compiled' / 'CANONICAL_CORE.json', manifest['canonical_core']) == core
            and guard_file(preparation / 'compiled' / 'gaussian_pairwise_r2.so', manifest['elf']) == elf,
            'original compiled artifacts changed')
    for row in loaded_before['files']:
        guard_file(row['path'], row)
    loaded_after = runtime_inventory()
    write_json(RUNTIME / 'LOADED_RUNTIME_AFTER.private.json', loaded_after)
    write_json(RUNTIME / 'SOURCE_GUARDS.json', {'source_before': source_before, 'source_after': source_after,
               'dependencies_before': dependencies_before, 'dependencies_after': dependencies_after,
               'all_prepared_input_output_files_unchanged': True,
               'original_compiled_bytes_unchanged': True,
               'scope': 'source guards before and after execution, before closed archive creation'})
    write_json(RUNTIME / 'ORIGINAL_PROCESS_RECORDS.private.json', process_records())
    write_json(RUNTIME / 'ORIGINAL_METHOD_EVENTS.json', EVENTS)
    write_json(RUNTIME / 'CALLS.json', CALLS)
    children_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    parent_usage = resource.getrusage(resource.RUSAGE_SELF)
    cost = {'parent_user_cpu_seconds': parent_usage.ru_utime,
            'parent_system_cpu_seconds': parent_usage.ru_stime,
            'child_user_cpu_seconds': children_usage.ru_utime,
            'child_system_cpu_seconds': children_usage.ru_stime,
            'parent_maxrss_kib_linux': parent_usage.ru_maxrss,
            'children_maxrss_kib_linux_not_sum': children_usage.ru_maxrss,
            'native_measured_call_ns': str(NATIVE_CALL_NS),
            'native_original_child_wall_ns': str(NATIVE_WALL_NS),
            'reference_original_child_wall_ns': str(json.loads(read_file(RUNTIME / 'REFERENCE_RESULT.json'))['wall_ns']),
            'performance_superiority_claim': False}
    write_json(RUNTIME / 'COST_OBSERVATIONS.json', cost)
    closed = {'schema': 'hepta.gaussian-pairwise.original-numeric.closed.r0',
              'all_21_original_children_reaped': True, 'all_original_groups_absent': True,
              'original_scratch_released': True, 'cleanup': cleanup,
              'service_instances': 0, 'compiler_emissions': 0, 'adopt': 0,
              'business_owner_construction': 0, 'native_capture_IS_business_authority': False}
    write_json(RUNTIME / 'CLOSED.json', closed)
    write_json(EVIDENCE / 'CLOSED.json', closed)
    archive = closed_archive(EVIDENCE / 'CLOSED_RAW.zip')
    monitor()
    result = {'schema': 'hepta.gaussian-pairwise.original-numeric.result.r0', 'status': 'passed',
              'manifest_sha256': digest(raw_manifest), 'source_sha256': SOURCE_SHA,
              'canonical_core_sha256': CORE_SHA, 'compiled_elf_sha256': ELF_SHA,
              'panel_sha256': manifest['panel']['sha256'], 'archive': archive,
              'Core_VM_cases': 36, 'Core_VM_scalar_division_cases': 16,
              'Core_VM_borrowed_digest_cases': 20, 'native_calls': 20,
              'native_scalar_division_calls': 0, 'native_complete_captured_buffers': 75,
              'native_positive_cases': 6, 'native_return10_rejections': 13, 'native_return11_rejections': 1,
              'reference_processes': 1, 'native_processes': 20,
              'whole_backend_refinement_proved': False, 'native_prefix_history_established': False,
              'business_owner_or_observation_authority': False, 'post_T64_next_forecast_qualified': False,
              'alias_injection_qualified': False, 'compiler_emissions': 0, 'service_instances': 0, 'adopt': 0,
              'native_capture_IS_business_authority': False,
              'exact_original_VM_step_counts': [row['steps'] for row in vm_checks],
              'measured_native_call_ns': str(NATIVE_CALL_NS), 'original_native_child_wall_ns': str(NATIVE_WALL_NS),
              'elapsed_before_result_seconds': time.monotonic() - START,
              'full_outer_elapsed_includes_bootstrap_and_final_custody': 'take only from original outer receipt',
              'automatic_retry': False}
    write_json(EVIDENCE / 'RUN_RESULT.json', result)
    monitor()
    print(json.dumps({'status': result['status'], 'Core_VM_cases': 36, 'native_calls': 20,
                      'captured_buffers': 75, 'archive': archive, 'service': 0, 'adopt': 0}), flush=True)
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
            failure = {'schema': 'hepta.gaussian-pairwise.original-numeric.failure.r0',
                       'status': 'failed_or_unresolved', 'type': type(exc).__name__, 'message': str(exc),
                       'traceback': traceback.format_exc(), 'elapsed_seconds': time.monotonic() - START,
                       'expired': EXPIRED, 'cleanup': cleanup, 'calls_entered': CALLS,
                       'original_processes': process_records(), 'method_events': EVENTS,
                       'reference_cases_checked_pass': REFERENCE_OBSERVED,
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
