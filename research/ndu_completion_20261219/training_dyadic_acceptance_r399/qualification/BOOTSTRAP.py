"""Create-only AI395 staging for fixed27 observed-terminal gate; no candidate import."""
import gzip
import hashlib
import io
import json
import os
import resource
import signal
import stat
import sys
import tarfile
import traceback

ROOT = '/home/qq/ndu-training-dyadic-27-282018-r399-ai395-v1'
OPERATION = 'ndu-training-dyadic-27-282018-r399-ai395-v1'
LAUNCHER_PIN = {'bytes': 9148, 'sha256': '2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777'}
PEER_PIN = {"bytes":75560,"sha256":"eab3bf52d908390c94f67b82bbb258a0fb883bcaa1959e50927ebf355f537fac"}
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
          'st_size', 'st_mtime_ns', 'st_ctime_ns')
MODULES = ('joint_moment_state.py', 'risk_interval.py', 'global_ndu_embedding.py',
           'training_dyadic_gate.py', 'qualify_training_dyadic_gate.py')
SOURCE_MAP = {
    "joint_moment_state.py": "source/joint_moment_state.py",
    "risk_interval.py": "source/risk_interval.py",
    "global_ndu_embedding.py": "source/global_ndu_embedding.py",
    "training_dyadic_gate.py": "source/training_dyadic_gate.py",
    "qualify_training_dyadic_gate.py": "source/qualify_training_dyadic_gate.py",
    "FIXED27_SPEC_ZH.md": "spec/FIXED27_SPEC_ZH.md",
    "OUTPUT_RESOURCE_BOUND_ZH.md": "contracts/OUTPUT_RESOURCE_BOUND_ZH.md",
    "RUN_OWNER.py": "owner/RUN_OWNER.py"
}
INPUT_NAMES = set(SOURCE_MAP) | {'RUN_ONCE.py'}
MAX_ENVELOPE, MAX_READ, MAX_WRITE, MAX_TAR = 1 << 20, 96 << 20, 8 << 20, 4 << 20
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.umask(0o077)
FDS, DIRECTORIES = set(), {}
R = {'schema': 'hepta.training-dyadic.fixed27.ai395-stage-actual.v1', 'passed': False,
     'destination': ROOT, 'operation_key': OPERATION, 'stage_complete': False,
     'primary_error': None, 'secondary_errors': [], 'artifacts': {},
     'ancestors': [], 'unaccepted_outputs': [], 'pending_sink': None,
     'bytes_read': 0, 'bytes_written': 0, 'candidate_imports': 0,
     'candidate_calls': 0, 'subprocesses': 0, 'network_requests': 0,
     'provider_calls': 0, 'model_calls': 0, 'old_candidate_replays': 0,
     'scope': 'Staged bytes and sampled identities only. No candidate import/run, no concurrent-writer exclusion or standard-library closure proof.'}
ROOTFD = STAGEFD = None


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def enc(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')


def nine(value):
    return [getattr(value, name) for name in FIELDS]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def issue(error):
    message = str(error).encode('utf-8', 'backslashreplace')
    trace = ''.join(traceback.format_exception(type(error), error, error.__traceback__)).encode('utf-8', 'backslashreplace')
    def saved(raw, cap):
        prefix = raw[:cap]
        return {**pin(raw), 'prefix': prefix.decode('utf-8', 'replace'),
                'retained_prefix_bytes': len(prefix), 'prefix_complete': len(raw) <= cap}
    return {'type': type(error).__name__, 'message': saved(message, 4096),
            'traceback': saved(trace, 16384)}


def close(fd, where):
    if fd in FDS:
        FDS.remove(fd)
        try:
            os.close(fd)
        except BaseException as error:
            R['secondary_errors'].append({'where': where, **issue(error)})


def opened(name, flags, parent=None):
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
    FDS.add(fd)
    return fd


def guard(st):
    return st.st_uid in (0, 1000) and not st.st_mode & 0o022


def ancestors(path):
    held, parent, current = [], None, ''
    for name in ['/'] + path.strip('/').split('/'):
        current = '/' if name == '/' else current.rstrip('/') + '/' + name
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        need(stat.S_ISDIR(before.st_mode) and guard(before), 'strict real ancestor: ' + current)
        fd = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent)
        need(nine(os.fstat(fd)) == nine(before), 'opened ancestor identity: ' + current)
        row = {'path': current, 'before': nine(before), 'opened': nine(os.fstat(fd))}
        R['ancestors'].append(row)
        held.append((fd, parent, name, row))
        parent = fd
    return held


def finish_ancestors(held):
    for fd, parent, name, row in held:
        row['fd_after'] = nine(os.fstat(fd))
        row['named_after'] = nine(os.stat(name, dir_fd=parent, follow_symlinks=False))
        need(row['before'][:5] == row['fd_after'][:5] == row['named_after'][:5],
             'ancestor core changed: ' + row['path'])
    for fd, _, _, row in reversed(held):
        close(fd, 'ancestor ' + row['path'])


def read_whole(parent, name, cap, expected=None, retain=True):
    before = os.stat(name, dir_fd=parent, follow_symlinks=False)
    need(stat.S_ISREG(before.st_mode) and guard(before), 'guarded regular input: ' + name)
    need(0 <= before.st_size <= cap, 'single whole-input cap: ' + name)
    need(R['bytes_read'] + before.st_size + 1 <= MAX_READ, 'shared whole-read cap')
    fd = opened(name, os.O_RDONLY, parent)
    count, digest, pieces = 0, hashlib.sha256(), []
    try:
        need(nine(os.fstat(fd)) == nine(before), 'opened input identity: ' + name)
        while count < before.st_size:
            data = os.read(fd, min(65536, before.st_size - count))
            need(bool(data), 'short whole input: ' + name)
            count += len(data)
            R['bytes_read'] += len(data)
            digest.update(data)
            if retain:
                pieces.append(data)
        extra = os.read(fd, 1)
        R['bytes_read'] += len(extra)
        need(not extra, 'long whole input: ' + name)
        need(nine(before) == nine(os.fstat(fd)) == nine(os.stat(name, dir_fd=parent, follow_symlinks=False)),
             'input sampled nine fields changed: ' + name)
        observed = {'bytes': count, 'sha256': digest.hexdigest()}
        need(expected is None or observed == expected, 'input complete pin: ' + name)
        return (b''.join(pieces) if retain else None), observed, nine(before)
    finally:
        close(fd, 'read ' + name)


def directory(parent, name, relative):
    os.mkdir(name, 0o700, dir_fd=parent)
    fd = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent)
    metadata = nine(os.fstat(fd))
    need(metadata[0] == 66306 and metadata[2:5] == [stat.S_IFDIR | 0o700, 1000, 1000],
         'new directory mode/owner/device')
    need(metadata == nine(os.stat(name, dir_fd=parent, follow_symlinks=False)), 'new directory named identity')
    DIRECTORIES[relative] = {'fd': fd, 'parent': parent, 'name': name, 'initial': metadata}
    os.fsync(fd)
    os.fsync(parent)
    return fd


def put(relative, raw, cap=1 << 20):
    need(type(raw) is bytes and len(raw) <= cap, 'fixed output size: ' + relative)
    prefix, name = relative.rsplit('/', 1) if '/' in relative else ('', relative)
    need(prefix in DIRECTORIES and '/' not in name and name not in ('', '.', '..'), 'fixed output parent')
    parent = DIRECTORIES[prefix]['fd']
    fd, complete = None, False
    written, digest = 0, hashlib.sha256()
    R['pending_sink'] = {'path': ROOT + '/' + relative, 'acknowledged_bytes_written': 0,
                         'acknowledged_prefix_sha256': digest.hexdigest(), 'phase': 'OPEN'}
    try:
        fd = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, parent)
        R['pending_sink']['phase'] = 'WRITE'
        while written < len(raw):
            room = MAX_WRITE - R['bytes_written']
            need(room > 0, 'shared write cap')
            n = os.write(fd, memoryview(raw)[written:written + min(room, 65536)])
            need(n > 0, 'zero output write')
            digest.update(memoryview(raw)[written:written + n])
            written += n
            R['bytes_written'] += n
            R['pending_sink'].update(acknowledged_bytes_written=written,
                                     acknowledged_prefix_sha256=digest.hexdigest())
        R['pending_sink']['phase'] = 'FSYNC'
        os.fsync(fd)
        metadata = nine(os.fstat(fd))
        need(metadata[2:6] == [stat.S_IFREG | 0o600, 1000, 1000, 1] and metadata[6] == len(raw),
             'new regular private output')
        close(fd, 'write ' + relative)
        fd = None
        R['pending_sink']['phase'] = 'READBACK'
        _, observed, reopened = read_whole(parent, name, cap, pin(raw), False)
        need(metadata == reopened, 'complete output reopen identity')
        os.fsync(parent)
        R['artifacts'][relative] = {**observed, 'metadata': metadata}
        complete = True
    finally:
        close(fd, 'partial output ' + relative)
        if not complete:
            R['unaccepted_outputs'].append(dict(R['pending_sink']))
        R['pending_sink'] = None


def exact_names(fd, expected):
    names, iterator = [], os.scandir(fd)
    try:
        for item in iterator:
            need(len(names) < len(expected), 'extra namespace entry')
            names.append(item.name)
    finally:
        try:
            iterator.close()
        except BaseException as error:
            R['secondary_errors'].append({'where': 'scandir close', **issue(error)})
    need(set(names) == set(expected), 'complete namespace mismatch')


class BoundedTar(io.BytesIO):
    def write(self, raw):
        need(self.tell() + len(raw) <= MAX_TAR, 'tar memory bound')
        return super().write(raw)


def stopped(signum, frame):
    raise TimeoutError('fixed source-only stage deadline')


signal.signal(signal.SIGALRM, stopped)
signal.signal(signal.SIGXCPU, stopped)
signal.alarm(45)
try:
    need(os.geteuid() == os.getegid() == 1000, 'fixed native user')
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode, 'isolated Python flags')
    need(len(sys.argv) == 4, 'exact owner/config/peer pin arguments')
    envelope_raw = sys.stdin.buffer.read(MAX_ENVELOPE + 1)
    need(len(envelope_raw) <= MAX_ENVELOPE, 'stdin envelope cap')
    envelope = json.loads(envelope_raw)
    need(set(envelope) == {'owner', 'config_text', 'peer_text', 'launcher_text'}, 'exact envelope fields')
    source, config_raw, peer_raw = (envelope[key].encode('utf-8') for key in ('owner', 'config_text', 'peer_text'))
    need(pin(source)['sha256'] == sys.argv[1] and pin(config_raw)['sha256'] == sys.argv[2],
         'source/config execution binding')
    need(pin(peer_raw) == PEER_PIN and sys.argv[3] == PEER_PIN['sha256'], 'whole original peer packet')
    cfg = json.loads(config_raw)
    need(cfg['root'] == ROOT and cfg['operation_key'] == OPERATION, 'new physical identity')
    need(cfg['owner_pin'] == pin(source) and cfg['peer_pin'] == PEER_PIN, 'configuration source pins')
    R['source_pin'], R['config_pin'], R['peer_pin'] = pin(source), pin(config_raw), pin(peer_raw)
    launcher_raw = envelope['launcher_text'].encode('utf-8')
    need(pin(launcher_raw) == LAUNCHER_PIN == cfg['launcher_pin'],
         'whole unchanged reviewed launcher')
    peer = json.loads(peer_raw)
    need(peer['schema'] == 'hepta.training-dyadic.fixed27.runtime-source.v2'
         and peer['status'] == 'SOURCE_ONLY'
         and peer['mathematical_execution_performed'] is False
         and peer['models_executed'] == 0
         and len(peer['members']) == 8, 'reviewed exact eight-member runtime source packet')
    members = {}
    for item in peer['members']:
        name = item['name']
        need(type(name) is str and name not in members and not name.startswith('/') and
             all(part not in ('', '.', '..') for part in name.split('/')), 'unique complete peer path')
        raw = item['content'].encode('utf-8')
        need(pin(raw) == {key: item[key] for key in ('bytes', 'sha256')}, 'whole peer member: ' + name)
        members[name] = raw
    buffers, new_inputs = {}, {}
    for name in sorted(INPUT_NAMES):
        raw = launcher_raw if name == 'RUN_ONCE.py' else members[SOURCE_MAP[name]]
        need(len(raw) <= 1 << 20, 'complete reviewed frozen input')
        new_inputs[name] = pin(raw)
        buffers[('source/' if name in MODULES else '') + name] = raw
    need(new_inputs == cfg['new_input_pins'] and len(new_inputs) == 9,
         'all nine reviewed source/owner/launcher/document pins')
    need(new_inputs['RUN_OWNER.py'] == cfg['normal_owner_pin'],
         'normal owner used byte-for-byte without further replacement')
    # This is a derived index of original reviewed bytes, not an original lock file.
    expected = dict(new_inputs)
    source_lock = enc(expected)
    home_held = ancestors('/home/qq')
    home_fd = home_held[-1][0]
    need(nine(os.fstat(home_fd))[:5] == [66306, 46006274, 16872, 1000, 1000], 'observed home core')
    free = os.fstatvfs(home_fd)
    R['initial_free_bytes'] = free.f_bavail * free.f_frsize
    need(R['initial_free_bytes'] >= (256 << 20) + MAX_WRITE, 'original 256MiB floor plus stage headroom')
    bin_held = ancestors('/usr/bin')
    bin_fd = bin_held[-1][0]
    executable = os.path.realpath(sys.executable)
    need(sys.executable == '/usr/bin/python3' and os.path.dirname(executable) == '/usr/bin' and
         os.path.basename(executable).startswith('python3.'), 'native Python real path')
    link_before = nine(os.stat('python3', dir_fd=bin_fd, follow_symlinks=False))
    link_target = os.readlink('python3', dir_fd=bin_fd) if stat.S_ISLNK(link_before[2]) else None
    need(link_target is None or len(link_target.encode('utf-8')) <= 256, 'interpreter link bound')
    _, interpreter_pin, interpreter_metadata = read_whole(bin_fd, os.path.basename(executable), 32 << 20, retain=False)
    R['interpreter'] = {'path': executable, 'pin': interpreter_pin, 'metadata': interpreter_metadata,
                        'invoked_path': sys.executable, 'link_metadata': link_before, 'link_target': link_target,
                        'version': sys.version, 'standard_library_closure_pinned': False}
    ROOTFD = directory(home_fd, ROOT.rsplit('/', 1)[1], '')
    directory(ROOTFD, 'source', 'source')
    STAGEFD = directory(ROOTFD, 'stage_v1', 'stage_v1')
    put('stage_v1/BOOTSTRAP.py', source)
    put('stage_v1/CONFIG.json', config_raw)
    put('stage_v1/PEER.complete.json', peer_raw)
    put('stage_v1/SOURCE_INPUTS.derived.json', source_lock)
    put('stage_v1/SOURCE_INPUTS.ai395.json', enc(new_inputs))
    for relative, raw in buffers.items():
        put(relative, raw)
    freeze = {'schema': 'hepta.training-dyadic.fixed27.ai395-freeze.v1', 'operation_key': OPERATION,
              'execution_root': ROOT, 'host': 'ai395',
              'interpreter': {'path': executable, 'pin': interpreter_pin},
              'files': {name: pin(raw) for name, raw in buffers.items()},
              'qualification_rows': 27, 'real_comparison_entries': 25, 'direct_returns': 10,
              'expected_refusals': 13, 'wrapper_arithmetic_returns': 2,
              'injected_comparison_entries': 2, 'candidate_risk_roots': 12,
              'independent_atomwise_references': 10, 'successful_checked_operations_bound': 11208,
              'qualifier_return_contract': 'new json_evidence dict; original and returned COMPLETE',
              'cpu_soft_hard_seconds': [10, 15],
              'address_space_bytes': 256 << 20, 'child_alarm_seconds': 30,
              'parent_wall_seconds': 45, 'cleanup_wait_seconds': 5, 'result_cap_bytes': 4 << 20,
              'cloud_tasks': 0, 'real_model_calls': 0, 'old_candidate_replays': 0,
              'derived_source_input_lock': pin(source_lock), 'ai395_source_input_lock': pin(enc(new_inputs)),
              'prior_fixed27_execution': False, 'peer_packet': PEER_PIN,
              'staging_scope': 'Five pure stdlib modules, new owner, unchanged launcher and two documents; no full133 replay, model or training execution.'}
    freeze_raw = enc(freeze)
    need(len(freeze_raw) <= 65536, 'unchanged freeze-read cap')
    put('RUN_FREEZE.json', freeze_raw)
    request = {'host': 'ai395', 'executable': executable,
               'args': ['-I', '-S', '-B', ROOT + '/RUN_ONCE.py', pin(freeze_raw)['sha256']],
               'cwd': ROOT, 'env': {}, 'idempotency_key': OPERATION,
               'timeout_seconds': 70, 'cpu_quota_percent': 100,
               'memory_max_bytes': 512 << 20, 'nice': 15}
    put('stage_v1/H_REQUEST.RUN_ONCE.json', enc(request))
    _, after_pin, after_meta = read_whole(bin_fd, os.path.basename(executable), 32 << 20, interpreter_pin, False)
    need(after_meta == interpreter_metadata and nine(os.stat('python3', dir_fd=bin_fd, follow_symlinks=False)) == link_before,
         'interpreter full sampled identity stable')
    if link_target is not None:
        need(os.readlink('python3', dir_fd=bin_fd) == link_target, 'interpreter link unchanged')
    R['interpreter']['after_pin'], R['interpreter']['after_metadata'] = after_pin, after_meta
    put('stage_v1/INTERPRETER.json', enc(R['interpreter']))
    exact_names(ROOTFD, ['source', 'stage_v1', 'RUN_OWNER.py', 'RUN_ONCE.py',
                         'FIXED27_SPEC_ZH.md', 'OUTPUT_RESOURCE_BOUND_ZH.md', 'RUN_FREEZE.json'])
    exact_names(DIRECTORIES['source']['fd'], list(MODULES))
    for name, row in DIRECTORIES.items():
        fd = row['fd']
        os.fsync(fd)
        need(nine(os.fstat(fd))[:5] == row['initial'][:5] ==
             nine(os.stat(row['name'], dir_fd=row['parent'], follow_symlinks=False))[:5], 'private directory core')
    finish_ancestors(bin_held)
    finish_ancestors(home_held)
    R['freeze_pin'], R['normal_request_pin'] = pin(freeze_raw), pin(enc(request))
    R['derived_nine_input_pins'], R['new_nine_input_pins'] = expected, new_inputs
    R['final_free_bytes'] = os.fstatvfs(ROOTFD).f_bavail * os.fstatvfs(ROOTFD).f_frsize
    need(R['final_free_bytes'] >= (256 << 20) + MAX_TAR, 'original free floor plus retention')
    need(not R['secondary_errors'], 'no cleanup errors before stage completion')
    R['stage_complete'] = True
except BaseException as error:
    R['primary_error'] = issue(error)
finally:
    if STAGEFD is not None:
        try:
            R['passed'] = R['stage_complete'] and R['primary_error'] is None and not R['secondary_errors']
            put('stage_v1/RESULT.json', enc(R))
            buffer = BoundedTar()
            archive = tarfile.open(fileobj=buffer, mode='w', format=tarfile.USTAR_FORMAT)
            first = None
            try:
                for relative, record in sorted(R['artifacts'].items()):
                    prefix, leaf = relative.rsplit('/', 1) if '/' in relative else ('', relative)
                    data, observed, metadata = read_whole(DIRECTORIES[prefix]['fd'], leaf, 1 << 20,
                                                         {key: record[key] for key in ('bytes', 'sha256')})
                    need(metadata == record['metadata'], 'archive source metadata')
                    member = tarfile.TarInfo(relative)
                    member.size, member.mode, member.mtime = len(data), 0o600, 0
                    archive.addfile(member, io.BytesIO(data))
            except BaseException as error:
                first = error
                raise
            finally:
                try:
                    archive.close()
                except BaseException as error:
                    if first is None:
                        raise
                    R['secondary_errors'].append({'where': 'tar close', **issue(error)})
            packed = gzip.compress(buffer.getvalue(), compresslevel=6, mtime=0)
            put('stage_v1/EVIDENCE.tar.gz', packed, MAX_TAR)
            os.fsync(STAGEFD)
        except BaseException as error:
            if R['primary_error'] is None:
                R['primary_error'] = issue(error)
            else:
                R['secondary_errors'].append({'where': 'stage retention', **issue(error)})
    for fd in list(FDS):
        close(fd, 'final directory/input cleanup')
    R['passed'] = R['stage_complete'] and R['primary_error'] is None and not R['secondary_errors']
    signal.alarm(0)
    summary = {key: R[key] for key in ('schema', 'passed', 'destination', 'operation_key',
               'stage_complete', 'primary_error', 'secondary_errors', 'artifacts',
               'unaccepted_outputs', 'candidate_imports', 'candidate_calls', 'subprocesses',
               'bytes_read', 'bytes_written', 'scope')}
    summary['freeze_pin'] = R.get('freeze_pin')
    summary['normal_request_pin'] = R.get('normal_request_pin')
    output = enc(summary)
    need(len(output) <= 65536, 'bounded complete stage summary')
    offset = 0
    while offset < len(output):
        count = os.write(sys.stdout.fileno(), output[offset:offset + 16384])
        need(count > 0, 'zero stdout write')
        offset += count
    sys.exit(0 if R['passed'] else 1)
