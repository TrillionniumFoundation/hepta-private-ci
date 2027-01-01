"""Frozen direct compiler-only gate. No service, VM, loader, evaluation or owner."""
from __future__ import annotations

import hashlib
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
SELECTION = 'gaussian33-pairwise-rne-r2'
PROFILE = 'hepta.hia.program.direct-linux-x86_64-gaussian33-pairwise-r2'
CORE_SHA = 'a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510'
EXPORTS = (('gp_seed', 17584), ('gp_step', 17584))
EXPECTED_LIMITS = {
    'cpu_seconds': 120, 'cpu_hard_seconds': 130, 'wall_trigger_seconds': 150,
    'address_space_bytes': 2147483648, 'single_file_bytes': 33554432,
    'durable_output_trigger_bytes': 67108864, 'temporary_output_trigger_bytes': 67108864,
    'minimum_durable_free_bytes': 536870912, 'minimum_temporary_free_bytes': 268435456,
    'durable_free_abort_bytes': 134217728, 'temporary_free_abort_bytes': 67108864,
    'monitor_interval_seconds': 1, 'supervisor_seconds': 180,
}
CALLS = []
COMMANDS = []
COUNTS = {}
SUCCESS = False
EXPIRED = False
EVIDENCE = None
RUNTIME = None
MANIFEST = None
ORIGINAL_STDOUT = None
ORIGINAL_STDERR = None


class BudgetStop(BaseException):
    pass


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def read_file(path, maximum=32 * MIB):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
            f'not a bounded ordinary file: {path.name}')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        with os.fdopen(fd, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            data = stream.read(maximum + 1)
            closed = os.fstat(stream.fileno())
    except BaseException:
        raise
    after = path.lstat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(key(before) == key(opened) == key(closed) == key(after)
            and len(data) == before.st_size, f'file changed during read: {path.name}')
    return data


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_file(path, data):
    path = Path(path)
    require(path.parent.is_dir() and len(data) <= 32 * MIB, 'output parent or file bound')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(read_file(path) == data, 'output readback differs: ' + path.name)
    fsync_dir(path.parent)
    return {'bytes': len(data), 'sha256': digest(data)}


def write_json(path, value):
    return write_file(path, canonical(value))


def tree_rows(root, limit=64 * MIB):
    rows = []
    size = 0
    if root is None or not root.exists():
        return rows, size
    for directory, names, files in os.walk(root, followlinks=False):
        for name in names:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'non-directory in private tree')
        for name in files:
            path = Path(directory) / name
            st = path.lstat()
            require(stat.S_ISREG(st.st_mode), 'non-regular private output')
            size += st.st_size
            require(size <= limit and len(rows) < 512, 'private output aggregate or count bound')
            rows.append((path.relative_to(root).as_posix(), st.st_size))
    return sorted(rows), size


def free_bytes(path):
    s = os.statvfs(path)
    return s.f_bavail * s.f_frsize


def monitor(signum=None, frame=None):
    global EXPIRED
    try:
        if time.monotonic() - START >= 150:
            raise RuntimeError('150-second termination trigger')
        for path, floor in ((EVIDENCE, 128 * MIB), (RUNTIME, 64 * MIB)):
            if path is not None:
                tree_rows(path)
                require(free_bytes(path if path.exists() else path.parent) >= floor, 'free-space trigger')
    except BaseException as exc:
        EXPIRED = True
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise BudgetStop(str(exc)) from exc


def safe_rel(value):
    p = Path(value)
    require(type(value) is str and not p.is_absolute() and '..' not in p.parts
            and p.as_posix() == value, 'non-canonical relative path')
    return p


def guarded_inventory(root, spec, *, exact_names):
    names = set()
    total = 0
    for row in spec['files']:
        path = safe_rel(row['path'])
        require(row['path'] not in names and row.get('kind', 'file') == 'file', 'source inventory duplicate/kind')
        names.add(row['path'])
        data = read_file(root / path)
        require(len(data) == row['bytes'] and digest(data) == row['sha256'], 'source identity: ' + row['path'])
        total += len(data)
    if exact_names:
        actual = set()
        for directory, dirs, files in os.walk(root, followlinks=False):
            for name in dirs:
                require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), 'source symlink directory')
            for name in files:
                actual.add((Path(directory) / name).relative_to(root).as_posix())
        require(actual == names, 'source namespace differs')
    return {'files': len(names), 'bytes': total}


def dependency_guards(spec):
    present = absent = 0
    for row in spec['files']:
        p = Path(row['path'])
        require(p.is_absolute(), 'dependency path must be absolute')
        if row.get('present', True):
            b = read_file(p)
            require(len(b) == row['bytes'] and digest(b) == row['sha256'], 'dependency identity: ' + p.name)
            present += 1
        else:
            require(not os.path.lexists(p), 'expected absent dependency exists')
            absent += 1
    return {'present': present, 'expected_absent': absent}


def assert_tmpfs(parent):
    parent = str(parent.resolve())
    entries = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, sep, right = line.partition(' - ')
        require(bool(sep), 'mount metadata format')
        fields = left.split()
        mount = fields[4].replace('\\040', ' ').replace('\\011', '\t').replace('\\134', '\\')
        if parent == mount or parent.startswith(mount.rstrip('/') + '/'):
            entries.append((len(mount), mount, fields[2], right.split()[0]))
    require(entries, 'temporary mount not observed')
    _, mount, device, kind = max(entries)
    require(kind == 'tmpfs', 'private compiler intermediates require observed tmpfs')
    return {'mount': mount, 'device': device, 'filesystem': kind}


def closed_archive(root, destination):
    rows, total = tree_rows(root, 32 * MIB)
    require(len(rows) <= 128, 'closed archive member bound')
    members = []
    payload = []
    for name, size in rows:
        data = read_file(root / name)
        require(len(data) == size, 'closed tree changed')
        members.append({'path': name, 'bytes': size, 'sha256': digest(data)})
        payload.append((name, data))
    index = canonical({'schema': 'gaussian-pairwise.compile-closed-members.r2', 'files': members})
    with destination.open('xb') as raw:
        os.chmod(destination, 0o600)
        with zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in payload + [('CLOSED_MEMBER_INDEX.json', index)]:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100600 << 16
                z.writestr(info, data, compresslevel=6)
        raw.flush()
        os.fsync(raw.fileno())
    archive = read_file(destination)
    require(len(archive) <= 32 * MIB, 'archive file bound')
    with zipfile.ZipFile(destination) as z:
        require(z.testzip() is None, 'archive CRC')
        require(z.namelist() == [n for n, _ in payload] + ['CLOSED_MEMBER_INDEX.json'], 'archive namespace')
        for name, data in payload + [('CLOSED_MEMBER_INDEX.json', index)]:
            require(z.read(name) == data, 'archive full member readback: ' + name)
    after, total_after = tree_rows(root, 32 * MIB)
    require(after == rows and total_after == total, 'closed tree namespace changed after archive')
    for row in members:
        require(digest(read_file(root / row['path'])) == row['sha256'], 'closed tree bytes changed')
    fsync_dir(destination.parent)
    return {'members': len(members) + 1, 'payload_files': len(members), 'payload_bytes': total,
            'bytes': len(archive), 'sha256': digest(archive), 'full_readback_crc_and_member_equality': True}


def record_function_calls(methods):
    codes = {fn.__code__: name for name, fn in methods.items()}

    def observe(frame, event, value):
        name = codes.get(frame.f_code)
        if name is None or event not in ('call', 'return'):
            return
        require(len(CALLS) < 512, 'compiler observation record bound')
        row = {'method': name, 'event': event, 'elapsed_seconds': time.monotonic() - START}
        if event == 'call':
            COUNTS[name + '_entered'] = COUNTS.get(name + '_entered', 0) + 1
        else:
            # These four APIs have non-None successful results. An exception
            # unwind reports None; it is not counted as a successful return.
            row['result_type'] = type(value).__name__
            if value is not None:
                COUNTS[name + '_returned'] = COUNTS.get(name + '_returned', 0) + 1
        CALLS.append(row)
    return observe


def tool_guards(spec):
    result = {}
    for name, row in spec.items():
        p = Path(row['path']).resolve(strict=True)
        data = read_file(p)
        require(len(data) == row['bytes'] and digest(data) == row['sha256'], 'execution tool changed: ' + name)
        result[name] = {'resolved_path': str(p), 'bytes': len(data), 'sha256': digest(data)}
    return result


def input_guards(preparation, files):
    result = {}
    for name, row in files.items():
        data = read_file(preparation / safe_rel(name))
        require(len(data) == row['bytes'] and digest(data) == row['sha256'], 'frozen input changed: ' + name)
        result[name] = {'bytes': len(data), 'sha256': digest(data)}
    return result


def run():
    global EVIDENCE, RUNTIME, MANIFEST, ORIGINAL_STDOUT, ORIGINAL_STDERR, SUCCESS
    resource.setrlimit(resource.RLIMIT_CPU, (120, 130))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * MIB, 2 * 1024 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 * MIB, 32 * MIB))
    signal.signal(signal.SIGALRM, monitor)
    signal.setitimer(signal.ITIMER_REAL, 1, 1)
    require(len(sys.argv) == 4 and sys.argv[1] == '--execute', 'exact compiler-only invocation required')
    preparation = Path(__file__).resolve().parent
    manifest_raw = read_file(preparation / 'GAUSSIAN_PAIRWISE_BUILD_MANIFEST.private.json', 512 * 1024)
    require(digest(manifest_raw) == sys.argv[2], 'manifest digest differs')
    m = json.loads(manifest_raw)
    MANIFEST = m
    require(m['schema'] == 'hepta.gaussian-pairwise.direct-build-manifest.r2', 'manifest schema')
    require(m['limits'] == EXPECTED_LIMITS, 'frozen execution limits differ')
    require(m['selection'] == SELECTION and m['core_source_sha256'] == CORE_SHA, 'profile source binding')
    require(m['status'] == 'materialized_root_review_required', 'unmaterialized manifest')
    require(str(preparation) == m['paths']['preparation'], 'preparation path differs')
    require(str(Path(sys.argv[3])) == m['paths']['evidence'], 'evidence path differs')
    EVIDENCE = Path(m['paths']['evidence'])
    RUNTIME = Path(m['paths']['temporary'])
    require(EVIDENCE.is_absolute() and RUNTIME.is_absolute(), 'absolute private output roots')
    require(not os.path.lexists(EVIDENCE) and not os.path.lexists(RUNTIME), 'create-only attempt already exists; reconcile original job')
    require(EVIDENCE.parent.is_dir() and RUNTIME.parent.is_dir(), 'output parent absent')
    require(platform.python_version() == '3.14.4' and sys.platform == 'linux'
            and platform.machine() == 'x86_64' and sys.byteorder == 'little', 'execution platform differs')
    require(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
            'isolated no-site no-bytecode interpreter required')
    require(not any(k.startswith('HEPTA_HIA_') for k in os.environ), 'inherited HIA selector refused')
    require(not os.environ.get('LD_PRELOAD') and not os.environ.get('LD_LIBRARY_PATH'), 'dynamic-loader override refused')
    require(not any(k == 'hepta' or k.startswith('hepta.') for k in sys.modules), 'Hepta imported before guarded preflight')
    require(sys.getprofile() is None and sys.gettrace() is None, 'prior tracing state refused')
    require(free_bytes(EVIDENCE.parent) >= 512 * MIB and free_bytes(RUNTIME.parent) >= 256 * MIB, 'preflight free space')
    mount = assert_tmpfs(RUNTIME.parent)
    affinity = sorted(os.sched_getaffinity(0))
    require(bool(affinity), 'empty CPU affinity')
    os.sched_setaffinity(0, {affinity[0]})
    require(os.sched_getaffinity(0) == {affinity[0]}, 'CPU affinity pin failed')
    EVIDENCE.mkdir(mode=0o700)
    RUNTIME.mkdir(mode=0o700)
    ORIGINAL_STDOUT = os.dup(1)
    ORIGINAL_STDERR = os.dup(2)
    for fd, name in ((1, 'STDOUT.log'), (2, 'STDERR.log')):
        log = os.open(EVIDENCE / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        os.dup2(log, fd)
        os.close(log)
    write_json(EVIDENCE / 'RUN_INTENT.private.json', {
        'schema': 'hepta.gaussian-pairwise.direct-build-intent.r2', 'manifest_sha256': digest(manifest_raw),
        'selection': SELECTION, 'core_source_sha256': CORE_SHA, 'mount': mount,
        'original_affinity': affinity, 'pinned_affinity': [affinity[0]],
        'limits': m['limits'], 'automatic_retry': False,
        'no_service_vm_native_evaluation_adoption_or_owner': True})
    monitor()
    inputs_before = input_guards(preparation, m['frozen_files'])
    tools_before = tool_guards(m['tools'])
    require(Path(sys.executable).resolve() == Path(tools_before['python']['resolved_path']), 'actual interpreter path')
    base_spec = json.loads(read_file(preparation / 'COMPILER_BASE_SOURCE_INVENTORY.json'))
    candidate_spec = json.loads(read_file(preparation / 'COMPILER_CANDIDATE_SOURCE_INVENTORY.json'))
    dependency_spec = json.loads(read_file(preparation / 'PYTHON_DEPENDENCY_INVENTORY.private.json'))
    base = Path(m['paths']['base_source'])
    source = Path(m['paths']['candidate_source'])
    require(base != source and base.is_dir() and source.is_dir()
            and not base.is_symlink() and not source.is_symlink(), 'independent candidate source missing')
    base_before = guarded_inventory(base, base_spec, exact_names=False)
    candidate_before = guarded_inventory(source, candidate_spec, exact_names=True)
    require(base_before == {'files': 6341, 'bytes': 213797314}, 'base source inventory counts')
    require(candidate_before == {'files': 6343, 'bytes': 213870433}, 'derived source inventory counts')
    deps_before = dependency_guards(dependency_spec)
    require(deps_before == {'present': 1025, 'expected_absent': 47}, 'dependency inventory counts')
    raw_source = read_file(source / 'hepta/hia_binary64_gaussian_pairwise_reference.hepta')
    require(len(raw_source) == 62859 and digest(raw_source) == CORE_SHA, 'complete new Core identity')
    require(os.environ.get('TMPDIR') == str(RUNTIME), 'private compiler capture TMPDIR differs')
    # The no-site interpreter adds only the frozen distribution root and the
    # independent complete candidate copy after their full preflight guards.
    require(m['dependency_site_root'] == '/usr/lib/python3/dist-packages', 'distribution root differs')
    sys.path.insert(0, m['dependency_site_root'])
    sys.path.insert(0, str(source))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import VerifiedProgram, verify_program
    from hepta.hia_program_native import HIAProgramMachine, compile_program_machine, emit_program_machine
    from hepta import hia_binary64_gaussian_pairwise as profile
    require(profile.SELECTION == SELECTION and profile.PROFILE == PROFILE
            and profile.REFERENCE_SHA256 == CORE_SHA and profile.BUFFER_EXPORTS == EXPORTS,
            'actual imported closed profile differs')
    require(Path(profile.__file__).resolve() == (source / 'hepta/hia_binary64_gaussian_pairwise.py').resolve(),
            'profile loaded from unexpected source')
    methods = {'assemble_program': assemble_program, 'verify_program': verify_program,
               'emit_program_machine': emit_program_machine,
               'compile_program_machine': compile_program_machine}
    sys.setprofile(record_function_calls(methods))
    try:
        program = assemble_program(raw_source, source_name='hia_binary64_gaussian_pairwise_reference.hepta')
        require(type(program) is VerifiedProgram, 'official immutable Core type')
        verified = verify_program(program)
        require(verified.canonical_bytes == program.canonical_bytes
                and verified.input_sha256 == program.input_sha256, 'official re-verification differs')
        doc = program.as_dict()
        require(doc['schema'] == 'hepta.hia.program.v9'
                and doc['module'] == 'gaussian_fixed_pairwise_r2', 'actual Core schema/module')
        require([f['name'] for f in doc['functions']] == m['functions'], 'complete function set/order')
        blocks = sum(len(f['blocks']) for f in doc['functions'])
        instructions = sum(len(b['ops']) + 1 for f in doc['functions'] for b in f['blocks'])
        require(len(doc['functions']) == 16 and blocks == 147 and instructions == 1159, 'canonical graph shape')
        require('exports' not in doc, 'unexpected public scalar export declaration')
        write_file(RUNTIME / 'CANONICAL_CORE.json', program.canonical_bytes)
        report = program.report()
        require(report['ok'] is True and report['claims']['linear_resources_and_loan_provenance_checked'] is True,
                'official Core/loan report')
        write_json(RUNTIME / 'VERIFICATION_RECEIPT.json', report)
        image = emit_program_machine(program, foreign_buffer_exports=EXPORTS, binary64_sse2=SELECTION)
        require(type(image) is HIAProgramMachine and image.profile == PROFILE
                and image.exports == ('gp_seed', 'gp_step') and image.foreign_buffer_exports == EXPORTS,
                'actual machine image/profile/exports')
        require(image.sha256 == digest(image.object_bytes) and image.core_sha256 == program.sha256,
                'object/Core byte identity')
        write_file(RUNTIME / 'MACHINE_OBJECT.o', image.object_bytes)
        write_file(RUNTIME / 'MACHINE_TEXT.bin', image.text_bytes)
        write_json(RUNTIME / 'MACHINE_IMAGE.json', {
            'schema': 'hepta.gaussian-pairwise.actual-emitted-image.r2',
            'profile': image.profile, 'target': image.target, 'exports': list(image.exports),
            'foreign_buffer_exports': [list(x) for x in image.foreign_buffer_exports],
            'object_sha256': image.sha256, 'object_bytes': len(image.object_bytes),
            'machine_text_sha256': digest(image.text_bytes), 'machine_text_bytes': len(image.text_bytes),
            'core_sha256': image.core_sha256, 'input_sha256': image.input_sha256,
            'implementation_sha256': image.implementation_sha256,
            'function_frames': dict(image.function_frames), 'machine_plan_sha256': image.machine_plan_sha256})
        monitor()
        remaining = min(90.0, 145.0 - (time.monotonic() - START))
        require(remaining > 0, 'no linkage deadline remains')
        build = compile_program_machine(image, program=program,
            output=RUNTIME / 'gaussian_pairwise_r2.so', kind='shared',
            linker='/usr/bin/ld', command_log=COMMANDS, parent_death_guard=True,
            timeout_seconds=remaining, binary64_sse2=SELECTION)
        write_json(RUNTIME / 'LINKED_BUILD_RECEIPT.json', build)
        require(build['ok'] is True and build['status'] == 'native_emitted_not_executed'
                and build['claims']['native_execution_qualified'] is False,
                'compiler receipt scope')
        require(build['core_sha256'] == program.sha256 and build['object_sha256'] == image.sha256
                and build['exports'] == ['gp_seed', 'gp_step'] and build['profile'] == PROFILE,
                'compiler receipt identity')
        elf = read_file(RUNTIME / 'gaussian_pairwise_r2.so')
        require(digest(elf) == build['artifact_sha256'] and len(elf) == build['artifact_bytes'],
                'actual linked ELF identity')
        require(elf[:6] == b'\x7fELF\x02\x01'
                and int.from_bytes(elf[16:18], 'little') == 3
                and int.from_bytes(elf[18:20], 'little') == 62, 'actual ELF64 little x86-64 shared object')
    finally:
        sys.setprofile(None)
    require(COUNTS.get('emit_program_machine_entered') == COUNTS.get('emit_program_machine_returned') == 2,
            'exact explicit emit plus original compiler re-emission count')
    require(COUNTS.get('compile_program_machine_entered') == COUNTS.get('compile_program_machine_returned') == 1,
            'exact official build count')
    require(len(COMMANDS) == 2 and all(r['status'] == 'completed' and r['returncode'] == 0 for r in COMMANDS),
            'original linker version/link processes did not both complete')
    require(all(r.get('process_guard', {}).get('profile') == 'linux-pdeathsig-sigkill-exec-v1' for r in COMMANDS),
            'original linker parent-death guard absent')
    require(COMMANDS[0]['argv'][1:] == ['--version'], 'unexpected linker identification command')
    require(build['toolchain']['sha256'] == m['tools']['linker']['sha256'], 'actual linker digest differs')
    inputs_after = input_guards(preparation, m['frozen_files'])
    tools_after = tool_guards(m['tools'])
    base_after = guarded_inventory(base, base_spec, exact_names=False)
    candidate_after = guarded_inventory(source, candidate_spec, exact_names=True)
    deps_after = dependency_guards(dependency_spec)
    require((inputs_before, tools_before, base_before, candidate_before, deps_before) ==
            (inputs_after, tools_after, base_after, candidate_after, deps_after), 'post-build identity guards changed')
    require(digest(read_file(preparation / 'GAUSSIAN_PAIRWISE_BUILD_MANIFEST.private.json')) == sys.argv[2],
            'manifest changed during build')
    require(not any(k.startswith('HEPTA_HIA_') for k in os.environ), 'HIA selection environment changed')
    require(os.sched_getaffinity(0) == {affinity[0]}, 'affinity changed')
    write_json(RUNTIME / 'CALL_TRACE.json', {'schema': 'compiler-call-observation.r2',
        'counts': COUNTS, 'events': CALLS,
        'scope': 'Python code-object entry/return observations, not execution of emitted HIA code'})
    write_json(RUNTIME / 'TOOL_COMMANDS.json', COMMANDS)
    write_json(RUNTIME / 'SOURCE_GUARDS.json', {
        'base': base_after, 'candidate': candidate_after, 'dependencies': deps_after,
        'inputs': inputs_after, 'tools': tools_after, 'all_pre_post_equal': True})
    write_file(RUNTIME / 'REFERENCE_SOURCE.hepta', raw_source)
    write_json(RUNTIME / 'CLOSED.json', {
        'schema': 'hepta.gaussian-pairwise.direct-build-closed.r2', 'status': 'closed',
        'source_guards_complete': True, 'original_linker_calls_completed': 2,
        'original_capture_cleanup': 'Both official run_bounded calls returned successfully after their own cleanup.',
        'service_constructed': False, 'service_close_required': False,
        'candidate_image_loaded': False, 'vm': 0, 'native_candidate_calls': 0,
        'evaluation': 0, 'adoption': 0, 'code_owner': 0, 'business_owner': 0,
        'temporary_state_restart_qualification': False})
    monitor()
    archive = closed_archive(RUNTIME, EVIDENCE / 'CLOSED_RAW.zip')
    monitor()
    result = {'schema': 'hepta.gaussian-pairwise.direct-build-result.r2', 'status': 'passed',
        'manifest_sha256': sys.argv[2], 'core_source_sha256': CORE_SHA,
        'canonical_core_sha256': program.sha256, 'implementation_sha256': image.implementation_sha256,
        'profile': PROFILE, 'selection': SELECTION, 'exports': ['gp_seed', 'gp_step'],
        'artifact': {'bytes': len(elf), 'sha256': digest(elf)},
        'function_count': 16, 'blocks': 147, 'instructions_and_terminators': 1159,
        'method_observations': COUNTS, 'linker_processes': 2, 'closed_archive': archive,
        'service': 0, 'vm': 0, 'native': 0, 'model_packing': 0, 'model_forward': 0,
        'evaluation': 0, 'adoption': 0, 'owner': 0, 'automatic_retry': False,
        'elapsed_before_result_seconds': time.monotonic() - START,
        'acceptance': 'original outer exit 0 AND RESULT AND CLOSED/archive full readback AND no FAILURE',
        'claims': 'Official parse/verification/emission/linkage only; no numerical, native or owner qualification.'}
    write_json(EVIDENCE / 'RUN_RESULT.private.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
    sys.stderr.flush()
    os.fsync(1)
    os.fsync(2)
    fsync_dir(EVIDENCE)
    os.write(ORIGINAL_STDOUT, canonical({'status': 'compiler_only_passed_pending_outer',
        'result_sha256': digest(read_file(EVIDENCE / 'RUN_RESULT.private.json')),
        'artifact_sha256': digest(elf), 'native': 0, 'vm': 0}))
    monitor()
    signal.setitimer(signal.ITIMER_REAL, 0)
    SUCCESS = True


def failure(exc):
    # The original bounded capture owns cleanup of its linker process group.
    # This wrapper never retries a numeric child pid or process-group identity.
    sys.setprofile(None)
    signal.setitimer(signal.ITIMER_REAL, 0)
    item = {'schema': 'hepta.gaussian-pairwise.direct-build-failure.r2',
            'status': 'failed', 'type': type(exc).__name__, 'message': str(exc)[:8192],
            'exception_notes': list(getattr(exc, '__notes__', ())),
            'traceback': traceback.format_exc()[:65536],
            'elapsed_seconds': time.monotonic() - START, 'termination_trigger_seen': EXPIRED,
            'method_observations': COUNTS, 'command_count': len(COMMANDS),
            'service_constructed': False, 'vm': 0, 'native_candidate_calls': 0,
            'evaluation': 0, 'adoption': 0, 'owner': 0, 'automatic_retry': False,
            'cleanup': 'Original capture cleanup records/exception notes are authoritative; no inferred process closure.',
            'acceptance': False}
    custody = []
    if EVIDENCE is not None and EVIDENCE.is_dir():
        for name, value in [('FAILED_TOOL_COMMANDS.json', COMMANDS),
                            ('FAILED_CALL_TRACE.json', CALLS), ('FAILURE.json', item)]:
            try:
                data = canonical(value)
                require(tree_rows(EVIDENCE)[1] + len(data) <= 64 * MIB, 'failure custody aggregate bound')
                write_file(EVIDENCE / name, data)
                custody.append(name)
            except BaseException as error:
                item.setdefault('custody_errors', []).append({'file': name, 'type': type(error).__name__})
        try:
            sys.stdout.flush()
            sys.stderr.flush()
            os.fsync(1)
            os.fsync(2)
            fsync_dir(EVIDENCE)
        except BaseException as error:
            item.setdefault('custody_errors', []).append({'file': 'standard_streams', 'type': type(error).__name__})
    summary = canonical({'status': 'compiler_only_failed', 'type': type(exc).__name__,
                         'message': str(exc)[:4096], 'custody_files': custody,
                         'method_observations': COUNTS, 'native': 0, 'vm': 0})
    try:
        os.write(ORIGINAL_STDERR if ORIGINAL_STDERR is not None else 2, summary)
    except BaseException:
        pass


if __name__ == '__main__':
    code = 1
    try:
        run()
        code = 0
    except BaseException as exc:
        failure(exc)
    finally:
        sys.setprofile(None)
        signal.setitimer(signal.ITIMER_REAL, 0)
        # Successful custody precedes the end of monitoring. Failure cleanup
        # remains bounded by the original 180-second h process supervisor.
        for fd in (ORIGINAL_STDOUT, ORIGINAL_STDERR):
            if fd is not None:
                os.close(fd)
    raise SystemExit(code)
