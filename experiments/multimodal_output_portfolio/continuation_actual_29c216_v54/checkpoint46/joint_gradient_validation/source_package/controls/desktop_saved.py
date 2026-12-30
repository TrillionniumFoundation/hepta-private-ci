"""Bounded source, archive and H-original joins; no mathematical module imports."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import zipfile
import desktop_contract as C
import iv_io as I


def same(a, b):
    return I.encoded(a) == I.encoded(b)


def sha(value):
    I.need(type(value) is str and len(value) == 64 and
           all(c in '0123456789abcdef' for c in value), 'Exact lowercase SHA256')
    return value


def descriptor(value, cap):
    I.need(type(value) is dict and set(value) == {'bytes', 'sha256'} and
           type(value['bytes']) is int and 0 <= value['bytes'] <= cap,
           'Complete bounded byte descriptor')
    sha(value['sha256'])
    return value


def selected_file(value, expected_path, cap, check):
    I.need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'} and
           value['path'] == str(expected_path), 'Only the fixed original path')
    d = descriptor({k: value[k] for k in ('bytes', 'sha256')}, cap)
    return I.read(expected_path, cap, check, d)


def relative(name):
    I.need(type(name) is str and name.isascii() and len(name) <= 240,
           'Bounded ASCII member name')
    p = Path(name)
    I.need(not p.is_absolute() and str(p) == name and
           all(x not in ('', '.', '..') for x in p.parts), 'Canonical relative member')
    return name


def source_snapshot(mf_sha, check):
    """Full namespace and every byte; no imports from the source being measured."""
    sha(mf_sha)
    raw = I.read(C.SOURCE / 'SOURCE_MANIFEST.json', 32 << 10, check)
    I.need(I.pin(raw)['sha256'] == mf_sha, 'Exact desktop source identity from normal')
    mf = I.parse(raw)
    I.need(type(mf) is dict and mf.get('schema') == 'ndu.joint-validation.desktop.source-manifest.v1'
           and mf.get('profile') == C.PROFILE and mf.get('math_parent_manifest') == C.PARENT_MF
           and mf.get('actual') is None, 'Frozen source-only manifest identity')
    files = mf.get('files')
    I.need(type(files) is dict and 1 <= len(files) < C.SOURCE_FILES_CAP,
           'Complete finite source inventory')
    names = set(files) | {'SOURCE_MANIFEST.json'}
    expected_dirs = {'.'}
    for n, d in files.items():
        relative(n); descriptor(d, C.SOURCE_FILE_CAP)
        I.need(n != 'SOURCE_MANIFEST.json', 'Manifest is not self-hashed')
        expected_dirs.update(str(p) for p in Path(n).parents if str(p) != '.')
    found_files, directories = set(), {}
    todo = [(C.SOURCE, '.')]
    while todo:
        check(); path, rel = todo.pop()
        st = os.lstat(path)
        I.need(stat.S_ISDIR(st.st_mode), 'Real source directories only')
        directories[rel] = list(I.token(st))
        with os.scandir(path) as scan:
            entries = sorted(scan, key=lambda e: e.name)
        for entry in entries:
            child = entry.name if rel == '.' else rel + '/' + entry.name
            relative(child); s = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(s.st_mode):
                I.need(child in expected_dirs, 'No extra source directory')
                todo.append((Path(entry.path), child))
            else:
                I.need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and child in names,
                       'No extra, linked or special source file')
                found_files.add(child)
    I.need(found_files == names and set(directories) == expected_dirs,
           'Exact source namespace, no omission')
    originals, entries = {}, {}
    total = 0
    for n in sorted(names):
        check(); path = C.SOURCE / n
        before = list(I.token(os.lstat(path)))
        b = I.read(path, C.SOURCE_FILE_CAP, check,
                   None if n == 'SOURCE_MANIFEST.json' else files[n])
        total += len(b)
        I.need(total <= C.SOURCE_CAP, 'Full source byte budget')
        originals[n] = b
        entries[n] = {'pin': I.pin(b), 'token': before}
    I.need(originals['SOURCE_MANIFEST.json'] == raw, 'Manifest stable throughout source read')
    for rel, before in directories.items():
        I.need(list(I.token(os.lstat(C.SOURCE if rel == '.' else C.SOURCE / rel))) == before,
               'Source directory identity unchanged')
    parent_raw = originals['provenance/joint_gradient/SOURCE_MANIFEST.json']
    I.need(I.pin(parent_raw)['sha256'] == C.PARENT_MF, 'Full original mathematical manifest')
    parent = I.parse(parent_raw)
    I.need(parent.get('schema') == 'ndu.joint-encoder-actor-gradient.source-manifest.v1'
           and parent.get('actual') is None and parent.get('payload_count') == 26
           and type(parent.get('files')) is list and len(parent['files']) == 26,
           'Original source-only manifest schema and complete list ABI')
    parent_files = {}
    for row in parent['files']:
        I.need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256', 'role'}
               and type(row['role']) is str, 'Full original payload descriptor')
        name = relative(row['path'])
        I.need(name not in parent_files, 'Unique original manifest payload')
        parent_files[name] = descriptor({k: row[k] for k in ('bytes', 'sha256')}, C.SOURCE_FILE_CAP)
    packed_parent = originals['provenance/joint_gradient/SOURCE_ORIGINALS.original.zip']
    I.need(I.pin(packed_parent) == C.PARENT_ZIP, 'Exact entire frozen mathematical package')
    parent_members, expanded = {}, 0
    with zipfile.ZipFile(io.BytesIO(packed_parent)) as z:
        infos = z.infolist()
        I.need(len(infos) == 27 and not z.comment, 'Complete original 27-member parent ZIP')
        for row in infos:
            check(); n = relative(row.filename)
            I.need(n not in parent_members and not row.is_dir() and row.flag_bits == 0
                   and not row.extra and not row.comment and stat.S_ISREG(row.external_attr >> 16)
                   and row.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                   and 0 <= row.file_size <= C.SOURCE_FILE_CAP, 'Bounded parent original member')
            expanded += row.file_size
            I.need(expanded <= 1 << 20, 'Bounded complete parent source expansion')
            body = z.read(row)
            I.need(len(body) == row.file_size, 'Parent complete raw CRC/EOF')
            parent_members[n] = body
    I.need(set(parent_members) == set(parent_files) | {'SOURCE_MANIFEST.json'}
           and parent_members['SOURCE_MANIFEST.json'] == parent_raw
           and all(I.pin(parent_members[n]) == d for n, d in parent_files.items()),
           'Whole parent source bytes, no reconstructed dependencies')
    bridge = {}
    for new, (old, size, digest) in C.EXACT_MATH.items():
        d = {'bytes': size, 'sha256': digest}
        I.need(I.pin(originals[new]) == d and same(parent_files[old], d)
               and originals[new] == parent_members[old], 'All four original math modules byte equal')
        bridge[new] = {'original_path': old, 'pin': d}
    I.need(I.pin(originals['data/REFERENCE_INPUT.json']) == C.SPEC_PIN
           and originals['data/REFERENCE_INPUT.json'] == parent_members['REFERENCE_INPUT.json']
           and I.pin(originals['data/LOCAL_INTERFACE_SPEC.json']) == C.LOCAL_PIN,
           'Same complete original graph and explicit bounded auxiliary data')
    old_mf_raw = originals['provenance/desktop_carrier/SOURCE_MANIFEST.original.json']
    I.need(I.pin(old_mf_raw)['sha256'] == 'ebd65033322428840ea4910409d4661a01bf715b529abab0b1500f0e0b53419c',
           'Exact earlier desktop I/O source identity, not its actual process identity')
    old_mf = I.parse(old_mf_raw)
    carrier = {}
    for name in ('HOST_RUN.py', 'controls/desktop_contract.py', 'controls/desktop_budget.py',
                 'controls/desktop_saved.py', 'controls/iv_io.py', 'controls/INSTALL_SOURCE.py'):
        d = I.pin(originals['provenance/desktop_carrier/' + name])
        I.need(same(d, old_mf['files'][name]), 'Exact preserved desktop carrier readset')
        carrier[name] = d
    return {'schema': 'ndu.joint-validation.desktop.source-snapshot.v1',
            'source_manifest': mf_sha, 'math_parent_manifest': C.PARENT_MF,
            'files': entries, 'directories': directories, 'bytes': total,
            'exact_math_bridge': bridge, 'carrier_control_provenance': carrier,
            'whole_parent_source_zip': C.PARENT_ZIP, 'source_path': str(C.SOURCE)}, originals


def check_input(value, role, mf_sha):
    expected = {'schema', 'profile', 'key', 'role', 'source_manifest',
                'math_parent_manifest', 'root_review',
                'producer_actual', 'actual', 'root_final_admission'}
    I.need(type(value) is dict and set(value) == expected,
           'Complete explicit desktop input, no hidden options')
    I.need(value['schema'] == 'ndu.joint-validation.desktop.input.v1' and value['profile'] == C.PROFILE
           and value['key'] == C.KEY and value['role'] == role
           and value['source_manifest'] == mf_sha and value['math_parent_manifest'] == C.PARENT_MF
           and value['actual'] is None and value['root_final_admission'] is None,
           'Exact new input/source/role; future actual stays unset')
    if role == 'producer':
        I.need(value['producer_actual'] is None, 'Producer input never inherits old actual success')
    else:
        I.need(type(value['producer_actual']) is dict
               and set(value['producer_actual']) == set(C.actual_paths()) | {'job_id'},
               'Only complete new desktop producer actual can be consumed')


def check_review(raw, role, mf_sha, input_value):
    value = I.parse(raw)
    keys = {'schema', 'profile', 'role', 'source_manifest', 'math_parent_manifest',
            'approved', 'flags', 'resource_spec', 'producer_actual', 'actual', 'root_final_admission'}
    I.need(type(value) is dict and set(value) == keys and
           value['schema'] == 'ndu.joint-validation.desktop.root-source-review.v1'
           and value['profile'] == C.PROFILE and value['role'] == role
           and value['source_manifest'] == mf_sha and value['math_parent_manifest'] == C.PARENT_MF,
           'Exact root source review identity')
    I.need(value['approved'] is True and type(value['flags']) is dict and
           set(value['flags']) == set(C.ROOT_FLAGS) and
           all(value['flags'][k] is True for k in C.ROOT_FLAGS) and
           same(value['resource_spec'], C.RESOURCE_SPEC), 'All concrete source/resource root gates')
    I.need(same(value['producer_actual'], input_value['producer_actual']) and
           value['actual'] is None and value['root_final_admission'] is None,
           'Root source review does not predeclare this phase actual')
    return value


def check_resources(v):
    limits = {'CPU': [90, 120], 'AS': [512 << 20, 512 << 20],
              'FSIZE': [64 << 20, 64 << 20], 'NOFILE': [64, 64], 'CORE': [0, 0]}
    I.need(type(v) is dict and v.get('schema') == 'ndu.joint-validation.desktop.resources.v1'
           and same(v.get('actual_rlimits'), limits)
           and type(v.get('affinity')) is list and len(v['affinity']) == 1
           and type(v['affinity'][0]) is int and v['affinity'][0] >= 0
           and type(v.get('nice')) is int and v['nice'] >= 15
           and v.get('work_close_absolute') == [120, 60, 180]
           and v.get('host_kind') == 'desktop' and v.get('Colab_attestation_claimed') is False
           and v.get('cgroup_limits_claimed_by_this_process') is False,
           'Actual desktop limits; no substituted cloud attestation')


def archive_bytes(members, role, mf_sha, check):
    """Canonical STORED complete prefix; exact index, local headers, CRC and EOF."""
    I.need(type(members) is dict and 1 <= len(members) < 128 and 'FILE_INDEX.json' not in members,
           'Finite archive namespace')
    for n, b in members.items():
        relative(n); I.need(type(b) is bytes and len(b) <= C.ARCHIVE_CAPS[role], 'Bounded archive member')
    index = {'schema': 'ndu.joint-validation.desktop.file-index.v1', 'profile': C.PROFILE,
             'role': role, 'source_manifest': mf_sha, 'math_parent_manifest': C.PARENT_MF,
             'members': {n: I.pin(b) for n, b in sorted(members.items())}}
    all_members = dict(members)
    all_members['FILE_INDEX.json'] = I.encoded(index)
    exact_size = 22 + sum(76 + 2 * len(n.encode('ascii')) + len(b) for n, b in all_members.items())
    I.need(len(all_members) <= 128 and exact_size <= C.ARCHIVE_CAPS[role], 'Archive full physical size cap')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for n, b in sorted(all_members.items()):
            check(); info = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3; info.external_attr = (stat.S_IFREG | 0o600) << 16
            info.compress_type = zipfile.ZIP_STORED
            z.writestr(info, b)
    raw = buffer.getvalue()
    I.need(len(raw) == exact_size, 'Exact ZIP physical size')
    observed = read_archive(raw, role, mf_sha, check)
    I.need(observed == all_members, 'Whole archive readback exact member bytes')
    return raw, {n: I.pin(b) for n, b in sorted(all_members.items())}


def read_archive(raw, role, mf_sha, check):
    I.need(type(raw) is bytes and 22 <= len(raw) <= C.ARCHIVE_CAPS[role], 'Complete bounded original ZIP')
    end = struct.unpack('<4s4H2LH', raw[-22:])
    I.need(end[0] == b'PK\x05\x06' and end[1] == end[2] == end[7] == 0
           and 1 <= end[3] == end[4] <= 128 and end[6] + end[5] == len(raw) - 22,
           'Exact one-disk central directory and EOF')
    members, cursor = {}, 0
    with zipfile.ZipFile(io.BytesIO(raw), 'r') as z:
        infos = z.infolist()
        I.need(len(infos) == end[4] and not z.comment, 'Complete ZIP member count')
        for entry in infos:
            check(); n = relative(entry.filename)
            I.need(n not in members and not entry.is_dir() and entry.header_offset == cursor
                   and entry.compress_type == zipfile.ZIP_STORED and entry.flag_bits == 0
                   and not entry.extra and not entry.comment
                   and stat.S_ISREG((entry.external_attr >> 16) & 0xffff)
                   and 0 <= entry.file_size == entry.compress_size <= C.ARCHIVE_CAPS[role],
                   'Original member type, count, physical order, compression and size')
            I.need(cursor + 30 <= end[6], 'Complete local ZIP header')
            local = struct.unpack('<4s5H3L2H', raw[cursor:cursor + 30])
            name = n.encode('ascii')
            I.need(local[0] == b'PK\x03\x04' and local[2] == local[3] == local[10] == 0
                   and local[6] == entry.CRC and local[7] == local[8] == entry.file_size
                   and local[9] == len(name) and raw[cursor + 30:cursor + 30 + len(name)] == name,
                   'Local header matches central original')
            begin = cursor + 30 + len(name); finish = begin + entry.file_size
            I.need(finish <= end[6], 'Member does not overlap central directory')
            chunks, size = [], 0
            with z.open(entry, 'r') as f:
                while True:
                    check(); part = f.read(65536)
                    if not part:
                        break
                    size += len(part); I.need(size <= entry.file_size, 'Complete member finite length')
                    chunks.append(part)
            b = b''.join(chunks)
            I.need(size == entry.file_size and b == raw[begin:finish], 'Whole member CRC/bytes/EOF')
            members[n] = b; cursor = finish
    I.need(cursor == end[6] and 'FILE_INDEX.json' in members, 'No physical gaps or hidden ZIP prefix')
    index = I.parse(members['FILE_INDEX.json'])
    expected = {'schema': 'ndu.joint-validation.desktop.file-index.v1', 'profile': C.PROFILE,
                'role': role, 'source_manifest': mf_sha, 'math_parent_manifest': C.PARENT_MF,
                'members': {n: I.pin(b) for n, b in sorted(members.items()) if n != 'FILE_INDEX.json'}}
    I.need(same(index, expected), 'Complete original file index, not self-hashed')
    return members


def original_object(raw):
    """Read unrounded content text, retaining the whole original envelope elsewhere."""
    v = I.parse(raw)
    if type(v) is dict and set(v) == {'request', 'response'}:
        v = v['response']
    if type(v) is dict and set(v) == {'status', 'value'} and v['status'] == 'fulfilled':
        v = v['value']
    if type(v) is dict and 'content' in v:
        I.need(v.get('isError') is not True and type(v['content']) is list, 'Successful original H content')
        text = [x['text'] for x in v['content'] if type(x) is dict and x.get('type') == 'text']
        I.need(len(text) == 1 and type(text[0]) is str, 'Exactly one original JSON text')
        v = I.parse(text[0])
    I.need(type(v) is dict, 'Original H object')
    return v


def lifecycle(originals, input_raw, source_manifest, job_id, receipt_raw):
    request = I.parse(originals['normal'])
    expected = C.normal('producer', source_manifest, input_raw.decode('utf-8'))
    I.need(same(request, expected), 'Producer exact normal including complete stdin')
    start, status, logs = (original_object(originals[n]) for n in ('start', 'status', 'logs'))
    I.need(type(job_id) is str and 1 <= len(job_id) <= 128 and type(start.get('job')) is dict,
           'Actual producer job identity required')
    job = start['job']
    I.need(job.get('id') == status.get('job_id') == logs.get('job_id') == job_id,
           'Start/status/logs belong to one actual producer job')
    for k in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
        I.need(same(job.get(k), request[k]), 'Original launched normal field: ' + k)
    I.need(job.get('env_keys') == [] and job.get('launch_state') == 'launched'
           and start.get('reused') is False, 'Fresh desktop process, no replay')
    for k in ('output_complete', 'output_durable'):
        I.need(status.get(k) is True, 'Complete durable H result: ' + k)
    for k in ('timed_out', 'cancelled', 'automatic_retry'):
        I.need(status.get(k) is False, 'No timeout/cancel/automatic retry: ' + k)
    I.need(status.get('state') == 'succeeded' and type(status.get('exit_code')) is int
           and status['exit_code'] == 0, 'Actual zero-exit producer, not an inner passed flag')
    bodies = {}
    for name in ('stdout', 'stderr'):
        item = logs.get(name)
        I.need(type(item) is dict and type(item.get('bytes_hex')) is str
               and len(item['bytes_hex']) <= 2 * C.LOG_CAP, 'Bounded full original log hex')
        body = bytes.fromhex(item['bytes_hex'])
        I.need(item.get('offset') == 0 and item.get('eof') is True
               and item.get('size') == item.get('next_offset') == len(body)
               and same(status['log_bytes'][name], {'seen': len(body), 'stored': len(body)})
               and status['log_truncated'][name] is False and status['log_synced'][name] is True
               and status['log_errors'][name] is None, 'Full durable original log: ' + name)
        bodies[name] = body
    I.need(bodies['stderr'] == b'' and bodies['stdout'] == receipt_raw,
           'Exact single producer receipt bytes on stdout and empty stderr')
    return {'job_id': job_id, 'normal': I.pin(originals['normal']),
            'start': I.pin(originals['start']), 'status': I.pin(originals['status']),
            'logs': I.pin(originals['logs']), 'stdout': I.pin(bodies['stdout']),
            'stderr': I.pin(bodies['stderr']), 'exit_code': 0, 'host': C.HOST}


def admit_producer(actual, source_manifest, current_snapshot, current_source, check, preserve):
    """No math function: admit all producer bytes before the independent math read."""
    I.need(type(actual) is dict and set(actual) == set(C.actual_paths()) | {'job_id'},
           'Complete producer actual roles')
    originals = {}
    for name, path in C.actual_paths().items():
        cap = C.ARCHIVE_CAPS['producer'] if name == 'archive' else C.ACTUAL_CAPS[name]
        originals[name] = selected_file(actual[name], path, cap, check)
        preserve(name, originals[name])
    members = read_archive(originals['archive'], 'producer', source_manifest, check)
    source_names = {'source/' + n for n in current_source}
    required_run = {'INPUT.original.json', 'ROOT_REVIEW.original.json', 'REQUEST.json', 'RESOURCES.json', 'SOURCE_BEFORE.json',
                    'SOURCE_AFTER.json', 'STDOUT.txt', 'STDERR.txt', 'PROCESS.json', 'STATE.json'} | set(C.MATH_NAMES)
    I.need(set(members) == source_names | {'run/' + n for n in required_run} | {'FILE_INDEX.json'},
           'Whole successful producer namespace, every original role')
    for n, raw in current_source.items():
        I.need(members['source/' + n] == raw, 'Current reader and archived producer source byte equality')
    run = {n: members['run/' + n] for n in required_run}
    inp = I.parse(run['INPUT.original.json']); check_input(inp, 'producer', source_manifest)
    review_desc = inp['root_review']
    I.need(type(review_desc) is dict and review_desc.get('path') == str(C.INPUTS / 'ROOT_PRODUCER_REVIEW.json')
           and same({k: review_desc.get(k) for k in ('bytes', 'sha256')}, I.pin(run['ROOT_REVIEW.original.json'])),
           'Archived producer root review exact input binding')
    check_review(run['ROOT_REVIEW.original.json'], 'producer', source_manifest, inp)
    request = C.normal('producer', source_manifest, run['INPUT.original.json'].decode('utf-8'))
    I.need(same(I.parse(run['REQUEST.json']), request), 'Archived producer request exact normal')
    before, after = (I.parse(run[n]) for n in ('SOURCE_BEFORE.json', 'SOURCE_AFTER.json'))
    I.need(same(before, after) and same(before, current_snapshot), 'Full source before/after/current unchanged')
    check_resources(I.parse(run['RESOURCES.json']))
    process, state = I.parse(run['PROCESS.json']), I.parse(run['STATE.json'])
    process_fields = {'schema', 'profile', 'role', 'pid', 'host_kind', 'elapsed_wall_seconds',
        'function_invocations', 'function_returned', 'primary_error', 'preservation_errors',
        'source_after_verified', 'math_imports', 'other_phase_math_imports', 'source_manifest',
        'math_parent_manifest', 'own_process_only', 'new_runtime_allocation_or_cloud_release'}
    I.need(type(process) is dict and set(process) == process_fields
           and type(process.get('pid')) is int and process['pid'] > 0
           and type(process.get('elapsed_wall_seconds')) in (int, float)
           and 0 <= process['elapsed_wall_seconds'] < 180
           and process.get('host_kind') == 'desktop'
           and process.get('source_manifest') == source_manifest and process.get('math_parent_manifest') == C.PARENT_MF
           and process.get('own_process_only') is True
           and process.get('new_runtime_allocation_or_cloud_release') is False,
           'Complete bounded own-process metadata, exact source and no cloud identity substitution')
    I.need(process.get('schema') == 'ndu.joint-validation.desktop.process.v1' and process.get('role') == 'producer'
           and process.get('profile') == C.PROFILE and type(process.get('function_invocations')) is int
           and process['function_invocations'] == 1
           and process.get('function_returned') is True and process.get('primary_error') is None
           and process.get('source_after_verified') is True and process.get('preservation_errors') == []
           and process.get('math_imports') == sorted(C.PRODUCER_IMPORTS)
           and process.get('other_phase_math_imports') == [], 'Complete producer process/function/source closure')
    I.need(state.get('schema') == 'ndu.joint-validation.desktop.state.v1' and state.get('role') == 'producer'
           and state.get('profile') == C.PROFILE and state.get('source_manifest') == source_manifest
           and state.get('phase_work_complete') is True and state.get('source_after_verified') is True
           and state.get('primary_error') is None and state.get('preservation_errors') == []
           and state.get('passed') is None and state.get('root_admission') is None,
           'State is a complete pre-archive observation, not self-approval')
    I.need(set(state) == {'schema', 'profile', 'role', 'source_manifest', 'math_parent_manifest',
            'phase_work_complete', 'source_after_verified', 'primary_error', 'preservation_errors',
            'passed', 'root_admission', 'archive_not_yet_written', 'final_status_requires_receipt_and_H_exit'}
           and state['math_parent_manifest'] == C.PARENT_MF and state['archive_not_yet_written'] is True
           and state['final_status_requires_receipt_and_H_exit'] is True,
           'State has exact pre-archive role, never an incomplete self-approved PASS')
    I.need(run['STDOUT.txt'] == run['STDERR.txt'] == b'', 'Mathematical function emitted no hidden log output')
    for n in C.MATH_NAMES:
        I.need(0 < len(run[n]) <= C.MATH_CAPS[n], 'Complete original math byte cap')
    I.need(sum(len(run[n]) for n in C.MATH_NAMES) <= C.MATH_TOTAL_CAP, 'Complete original math total cap')
    report = I.parse(originals['report'])
    report_expected = {'schema': 'ndu.joint-validation.desktop.archive-report.v1', 'profile': C.PROFILE,
        'role': 'producer', 'source_manifest': source_manifest, 'math_parent_manifest': C.PARENT_MF,
        'archive': I.pin(originals['archive']),
        'members': {n: I.pin(b) for n, b in sorted(members.items())},
        'complete_success_candidate': True, 'preservation_errors': [], 'root_admission': None}
    I.need(same(report, report_expected), 'Full archive report to actual CRC/SHA inventory')
    receipt = I.parse(originals['receipt'])
    expected_receipt = {'schema': 'ndu.joint-validation.desktop.receipt.v1', 'profile': C.PROFILE,
        'role': 'producer', 'host_kind': 'desktop', 'source_manifest': source_manifest,
        'math_parent_manifest': C.PARENT_MF, 'passed': True, 'primary_error': None,
        'preservation_errors': [], 'archive': I.pin(originals['archive']), 'report': I.pin(originals['report']),
        'process': I.pin(run['PROCESS.json']), 'state': I.pin(run['STATE.json']),
        'function_invocations': 1, 'function_returned': True,
        'actual_job': None, 'root_admission': None, 'cloud_runtime_identity': None}
    I.need(same(receipt, expected_receipt), 'Exact final durable producer receipt')
    life = lifecycle(originals, run['INPUT.original.json'], source_manifest, actual['job_id'], originals['receipt'])
    root = I.parse(originals['root_admission'])
    wanted = {'schema': 'ndu.joint-validation.desktop.root-producer-collection.v1', 'passed': True,
              'profile': C.PROFILE, 'source_manifest': source_manifest,
              'math_parent_manifest': C.PARENT_MF, 'job_id': actual['job_id'], 'host': C.HOST,
              'originals': {n: I.pin(b) for n, b in originals.items() if n != 'root_admission'},
              'complete_source_archive_and_lifecycle_reviewed': True,
              'original_parent_source_not_treated_as_actual': True,
              'independent_saved_reader_actual': None}
    I.need(same(root, wanted), 'Root full producer original collection admission, before saved math')
    return originals, {n: run[n] for n in C.MATH_NAMES}, {
        'schema': 'ndu.joint-validation.desktop.producer-join.v1', 'producer_actual_complete': True,
        'source_manifest': source_manifest, 'math_parent_manifest': C.PARENT_MF,
        'actual_lifecycle': life, 'producer_archive': I.pin(originals['archive']),
        'archive_members': len(members), 'root_collection_admission': I.pin(originals['root_admission']),
        'math_pins': {n: I.pin(run[n]) for n in C.MATH_NAMES},
        'producer_functions_called_by_this_join': 0, 'root_saved_actual_admission': None}
