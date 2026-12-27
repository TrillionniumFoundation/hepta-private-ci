"""One stdio MCP process; reconcile the same completed typed value-owner request."""
import hashlib
import importlib.util
import json
import os
import platform
import resource
import signal
import stat
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True
KEY = 'wsp601614-real24-value-owner-mcp-stdio-reconcile-20261221-v1'
ROOT = Path('/home/qian-qi/.local/state/hepta-research/wsp601614-real24-value-owner-mcp-reconcile-20261221-v1')
CONTROL = ROOT / 'wire_run_v1'
CLAIM = ROOT / 'WIRE_CLAIM_V1.json'
IMPLEMENTATION = '9573c412241ad341b166d24a754659de182bcd1bbcbedba56a6bd9a10309e27a'
EXPECTED_PARENT_PID = os.getpid()
OWNER_TREES = ('weight-artifacts-v1', 'weight-cohort-journal-v1')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate JSON key')
        value[key] = item
    return value


def parse(data):
    def invalid(token):
        raise ValueError('non-finite JSON token: ' + token)
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            stat.S_IMODE(s.st_mode), s.st_uid, s.st_nlink]


def pinned(pin, capture=False):
    p = Path(pin['path'])
    s = p.lstat()
    require(p.is_absolute() and p.resolve() == p and stat.S_ISREG(s.st_mode) and
            s.st_nlink == pin.get('link_count', 1) and s.st_size == pin['bytes'], 'pinned regular path/extent')
    require(s.st_uid == pin.get('uid', os.getuid()) and
            stat.S_IMODE(s.st_mode) == pin.get('mode', 0o600), 'pinned ownership/mode')
    h = hashlib.sha256()
    chunks = [] if capture else None
    with p.open('rb') as f:
        require(identity(os.fstat(f.fileno())) == identity(s), 'opened identity')
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
            if capture:
                chunks.append(chunk)
        require(identity(os.fstat(f.fileno())) == identity(s), 'pinned descriptor changed')
    require(identity(p.stat()) == identity(s) and h.hexdigest() == pin['sha256'], 'complete pinned bytes')
    record = {'path': str(p), 'bytes': s.st_size, 'sha256': h.hexdigest(), 'identity': identity(s)}
    return (b''.join(chunks) if capture else None), record


def write(name, value, cap=262144):
    require('/' not in name, 'flat metadata name')
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'
    require(len(data) <= cap, 'bounded metadata ' + name)
    with (CONTROL / name).open('xb') as f:
        require(f.write(data) == len(data), 'complete metadata write')
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(CONTROL, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'path': str(CONTROL / name), 'bytes': len(data), 'sha256': sha(data)}


def private_dir(path):
    s = path.lstat()
    require(path.is_absolute() and path.resolve() == path and stat.S_ISDIR(s.st_mode) and
            s.st_uid == os.getuid() and stat.S_IMODE(s.st_mode) == 0o700, 'existing owned private directory')
    return {'path': str(path), 'device': s.st_dev, 'inode': s.st_ino, 'uid': s.st_uid, 'mode': 0o700}


def inventory(root, max_files=512, max_bytes=8 << 20, max_directories=2048):
    # Files are completely hashed. No symlink or special-file traversal.
    files, directories, queue, total = [], [], [root], 0
    while queue:
        current = queue.pop()
        directories.append(private_dir(current))
        require(len(directories) <= max_directories, 'directory inventory cap')
        for p in sorted(current.iterdir()):
            s = p.lstat()
            if stat.S_ISDIR(s.st_mode):
                queue.append(p)
                continue
            require(stat.S_ISREG(s.st_mode) and not p.is_symlink() and p.resolve() == p and
                    s.st_uid == os.getuid() and s.st_nlink == 1 and stat.S_IMODE(s.st_mode) == 0o600,
                    'private bounded regular inventory file')
            total += s.st_size
            require(s.st_size <= 4 << 20 and total <= max_bytes and len(files) < max_files, 'file inventory cap')
            before = identity(s)
            with p.open('rb') as f:
                require(identity(os.fstat(f.fileno())) == before, 'inventory opened identity')
                data = f.read((4 << 20) + 1)
                require(identity(os.fstat(f.fileno())) == before, 'inventory descriptor unchanged')
            require(identity(p.stat()) == before and len(data) == s.st_size, 'inventory complete bytes')
            files.append({'path': str(p), 'relative_path': str(p.relative_to(root)),
                          'bytes': len(data), 'sha256': sha(data), 'identity': before})
    return {'root': str(root), 'files': sorted(files, key=lambda x: x['path']),
            'directories': sorted(directories, key=lambda x: x['path']), 'bytes': total}


def owner_records(tree):
    return [x for x in tree['files'] if Path(x['relative_path']).parts[0] in OWNER_TREES]


def owner_counts(records):
    return {'native_intents': sum(Path(x['path']).name == 'native.intent.json' for x in records),
            'native_returns': sum(Path(x['path']).name == 'native.returned.json' for x in records),
            'files': len(records)}


def proc_identity(pid):
    try:
        text = Path('/proc', str(pid), 'stat').read_text()
        fields = text[text.rfind(')') + 2:].split()
        return [pid, int(fields[19])]
    except FileNotFoundError:
        return None


def cgroup():
    line = next(x for x in Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
    base = Path('/sys/fs/cgroup') / line[3:].lstrip('/')
    out = {'path': str(base)}
    for name in ('cpu.max', 'cpu.stat', 'memory.max', 'memory.current', 'memory.peak', 'memory.events'):
        out[name] = (base / name).read_text()
    out['process_identities'] = [v for p in (base / 'cgroup.procs').read_text().split()
                                 if (v := proc_identity(int(p))) is not None]
    return out


def cg_cpu(before, after):
    require(before['path'] == after['path'], 'same execution cgroup')
    def usage(x):
        return int(dict(y.split() for y in x['cpu.stat'].splitlines())['usage_usec'])
    return (usage(after) - usage(before)) / 1000000


def child_setup():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    # Startup needs 258 archive pins + 8 roots + 32 transient descriptors.
    # The earlier test process's 256 hard limit cannot host this real MCP.
    resource.setrlimit(resource.RLIMIT_NOFILE, (1024, 1024))
    os.sched_setaffinity(0, {0, 1})
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != EXPECTED_PARENT_PID:
        os._exit(125)


def alarm(signum, frame):
    raise TimeoutError('frozen 90-second driver alarm')


def load_helper(pin, module_name):
    pinned(pin)
    spec = importlib.util.spec_from_file_location(module_name, pin['path'])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_session(protocol, check, wire_module, original_outcome, cg_before):
    argv, env = protocol['mcp_argv'], protocol['mcp_environment']
    write('MCP_INTENT.json', {'key': KEY, 'argv': argv, 'environment': env,
          'one_child_only': True, 'rpc_plan': protocol['rpc_plan'], 'new_native_patch_budget': 0,
          'same_completed_request_only': True, 'automatic_retry': False})
    started = time.monotonic()
    process = transport = None
    status = usage = None
    error = None
    drain_error = None
    checks = {}
    wire_result = None

    def check_budget():
        require(time.monotonic() - started <= 60, 'child wall 60 seconds')
        now = cgroup()
        require(cg_cpu(cg_before, now) <= 40, 'sampled cgroup CPU 40 seconds')
        allowed = cg_before['process_identities'] + ([child_identity] if process is not None else [])
        require(all(x in allowed for x in now['process_identities']), 'unexpected cgroup child process')

    try:
        process = subprocess.Popen(argv, cwd=str(CONTROL), env=env, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=True, preexec_fn=child_setup, close_fds=True)
        child_identity = proc_identity(process.pid)
        require(child_identity is not None, 'original child identity observed')
        write('MCP_STARTED.json', {'pid': process.pid, 'identity': child_identity,
              'argv': argv, 'Popen_returned': True, 'monotonic': started})
        transport = wire_module.Wire(process, CONTROL, write, check_budget)
        initialized = transport.request(1, 'initialize', protocol['initialize_params'], 0)
        checks['initialize'] = check.initialized(initialized, protocol['initialize_params']['protocolVersion'])
        transport.send({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, 1, notification=True)
        listed = transport.request(2, 'tools/list', {}, 2)
        checks['catalog'] = check.catalog(listed)
        result = transport.request(3, 'tools/call', {'name': check.TOOL,
                                   'arguments': protocol['transaction_request']}, 3)
        checks['transaction'] = check.transaction_response(result, protocol, original_outcome)
        write('TRANSACTION_WIRE_CHECK.json', checks['transaction'])
        observed = transport.request(4, 'tools/call', {'name': 'request_history', 'arguments': {'limit': 2}}, 4)
        checks['audit'] = check.history(observed)
        write('AUDIT_WIRE_CHECK.json', checks['audit'])
        transport.close_stdin()
        write('NORMAL_EOF_INTENT.json', {'stdin_closed': True, 'all_four_responses_validated': True,
              'actual_crash_recovery_claimed': False})
        while transport.selector.get_map() or status is None:
            transport.pump()
            if status is None:
                pid, ws, ru = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    status, usage = ws, ru
                    process.returncode = os.waitstatus_to_exitcode(ws)
        require(not transport.buffer and not transport.messages and transport.received_ids == {1, 2, 3, 4},
                'complete exact response sequence and no unread suffix')
    except BaseException as caught:
        error = type(caught).__name__ + ': ' + str(caught)
        if process is not None and status is None:
            wire_module.stop_original_group(process)
        if transport is not None:
            drain_error = transport.drain_killed_original()
        if process is not None and status is None:
            until = time.monotonic() + 3
            while status is None and time.monotonic() < until:
                try:
                    pid, ws, ru = os.wait4(process.pid, os.WNOHANG)
                except ChildProcessError:
                    error += '; original wait4 unavailable'
                    break
                if pid:
                    status, usage = ws, ru
                    process.returncode = os.waitstatus_to_exitcode(ws)
                else:
                    time.sleep(0.05)
    finally:
        if transport is not None:
            try:
                wire_result = transport.finalize()
            except BaseException as caught:
                error = (error or '') + '; transport finalization: ' + str(caught)
        if process is not None:
            for pipe in (process.stdin, process.stdout, process.stderr):
                if pipe is not None and not pipe.closed:
                    pipe.close()
    result = {'Popen_returned': process is not None,
              'pid': process.pid if process is not None else None,
              'exit_code': process.returncode if process is not None else None,
              'supervision_error': error, 'drain_error': drain_error,
              'wall_seconds': time.monotonic() - started, 'wire': wire_result, 'checks': checks,
              'wait4': None if usage is None else {'user_seconds': usage.ru_utime,
                  'system_seconds': usage.ru_stime, 'CPU_seconds': usage.ru_utime + usage.ru_stime,
                  'maxrss_KiB': usage.ru_maxrss}}
    write('MCP_PROCESS_RESULT.json', result)
    return result


def archive_prefix(state_tree):
    files = []
    for p in sorted(CONTROL.iterdir()):
        if p.is_file() and p.name not in ('OUTPUTS.zip', 'COMPLETION.json'):
            s = p.lstat()
            require(p.resolve() == p and s.st_uid == os.getuid() and s.st_nlink == 1 and
                    stat.S_IMODE(s.st_mode) == 0o600 and s.st_size <= 4 << 20, 'bounded control artifact')
            data = p.read_bytes()
            require(len(data) == s.st_size and identity(p.stat()) == identity(s), 'control file stable')
            files.append(('control/' + p.name, p, len(data), sha(data)))
    if state_tree is not None:
        for row in state_tree['files']:
            files.append(('state/' + row['relative_path'], Path(row['path']), row['bytes'], row['sha256']))
    claim = CLAIM.read_bytes()
    files.append(('claim/WIRE_CLAIM_V1.json', CLAIM, len(claim), sha(claim)))
    require(len(files) <= 640 and sum(x[2] for x in files) <= 16 << 20, 'complete raw snapshot envelope')
    manifest = {'schema': 'hepta.real24-owner.mcp-wire-snapshot.v1', 'snapshot_not_functional_qualification': True,
                'files': [{'path': n, 'bytes': size, 'sha256': digest} for n, _, size, digest in files]}
    archive = CONTROL / 'OUTPUTS.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED) as z:
        for name, path, size, digest in files:
            data = path.read_bytes()
            require(len(data) == size and sha(data) == digest, 'unchanged complete collection member')
            z.writestr(name, data)
        z.writestr('MANIFEST.json', json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode() + b'\n')
    require(archive.stat().st_size <= 24 << 20, '24 MiB archive envelope independent of compression')
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and len(z.infolist()) == len(files) + 1, 'complete snapshot CRC and member count')
        for row in manifest['files']:
            data = z.read(row['path'])
            require(len(data) == row['bytes'] and sha(data) == row['sha256'], 'complete archive readback')
    return {'path': str(archive), 'bytes': archive.stat().st_size, 'sha256': sha(archive.read_bytes()),
            'members': len(files) + 1, 'complete_snapshot_readback': True}


def main():
    os.umask(0o077)
    require(len(sys.argv) == 3, 'exact protocol path and SHA arguments')
    path = Path(sys.argv[1])
    require(path == ROOT / 'WIRE_PROTOCOL_V2.json' and path.resolve() == path, 'frozen protocol location')
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid() and
            stat.S_IMODE(st.st_mode) == 0o600 and st.st_size <= 131072, 'private bounded protocol')
    raw = path.read_bytes()
    require(sha(raw) == sys.argv[2], 'complete frozen protocol bytes')
    protocol = parse(raw)
    require(protocol['schema'] == 'hepta.real24-owner.mcp-stdio-protocol.v1' and protocol['key'] == KEY,
            'frozen scope and key')
    require(Path(__file__).resolve() == Path(protocol['driver']['path']), 'frozen driver location')
    pinned(protocol['driver'])
    require(ROOT.resolve() == ROOT and ROOT.stat().st_uid == os.getuid(), 'owned research preparation root')
    require(not CLAIM.exists() and not CONTROL.exists(), 'create-only original execution')
    with CLAIM.open('xb') as f:
        claim = json.dumps({'key': KEY, 'protocol_sha256': sys.argv[2],
            'driver_sha256': protocol['driver']['sha256'], 'one_child_max': 1, 'MCP_requests_max': 4,
            'initialized_notifications_max': 1, 'tool_calls_max': 2, 'new_native_patch_budget': 0,
            'automatic_retry': False}, sort_keys=True).encode() + b'\n'
        require(f.write(claim) == len(claim), 'complete durable claim')
        f.flush()
        os.fsync(f.fileno())
    CONTROL.mkdir(mode=0o700)
    parent_fd = os.open(ROOT, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(90)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 41))
    before = cgroup()
    before_tree = after_tree = None
    fixed = protocol['fixed_pins']
    fixed_before = None
    outcome = {'schema': 'hepta.real24-owner.mcp-stdio-launch.v1', 'key': KEY, 'passed': False,
        'errors': [], 'MCP_dispatch_intents': 0, 'MCP_transport_exercised': False,
        'new_native_patch_budget': 0, 'actual_native_patch_calls_this_invocation': None,
        'new_Cargo_or_test_calls': 0, 'new_value_Actor_DP_training_or_candidate_selection_calls': 0,
        'automatic_retry': False, 'same_completed_request_only': True,
        'installed_provider_modified': False, 'active_incumbent_pointer_modified': False,
        'model_quality_admitted': False, 'NDU_quality_admitted': False, 'production_eligible': False,
        'actual_crash_recovery_claimed': False, 'authenticated_chatgpt_caller_isolation': False}
    try:
        require(sys.platform == 'linux' and platform.machine() == 'x86_64' and sys.byteorder == 'little'
                and struct.calcsize('P') == 8 and sys.version_info[:2] == (3, 12), 'supported actual host')
        require({0, 1}.issubset(os.sched_getaffinity(0)), 'frozen child affinity available')
        require(int(before['memory.max']) <= 1 << 30, 'actual systemd memory envelope')
        quota, period = before['cpu.max'].split()
        require(quota != 'max' and int(quota) <= int(period), 'actual systemd one-CPU quota')
        require(resource.getrlimit(resource.RLIMIT_NOFILE)[1] >= 1024, 'inherited descriptor hard limit')
        fixed_before = [pinned(x)[1] for x in fixed]
        build = parse(pinned(protocol['build_result'], True)[0])
        require(build['passed'] is True and build['cargo_exit_code'] == 0 and build['cargo_dispatch_intents'] == 1
                and build['new_test_native_model_DP'] == 0 and build['produced_main_executions'] == 0
                and build['main_binary']['retained'] == protocol['binary']
                and build['source_before'] == build['source_after']
                and build['source_after']['implementation_sha256'] == IMPLEMENTATION,
                'actual same-source main-only build binding')
        source = b''.join(pinned(x, True)[0] for x in protocol['owner_source_pins'])
        require(sha(source) == IMPLEMENTATION, 'actual complete 12-source owner digest')
        adapter = b''.join(pinned(x, True)[0] for x in protocol['adapter_source_pins'])
        require(sha(adapter) == protocol['adapter_source_sha256'], 'actual complete adapter digest')
        original = parse(pinned(protocol['original_functional_result'], True)[0])
        original_completion = parse(pinned(protocol['original_functional_completion'], True)[0])
        require(original['passed'] is True and original['observed_completed_patch_calls'] == 5 and
                original['MCP_transport_exercised'] is False and
                original['all_original_inputs_complete_readback_equal'] is True and
                original_completion['passed'] is True and original_completion['functional_passed'] is True and
                original_completion['collection_complete'] is True, 'completed original direct qualification')
        config = parse(pinned(protocol['runtime_config'], True)[0])
        require(config == protocol['runtime_config_expected'] and config['state_dir'] == protocol['owner_state']
                and config['controller_workspace_roots'] == protocol['ordered_owner_roots'], 'fixed isolated runtime configuration')
        before_tree = inventory(Path(protocol['owner_state']))
        expected = sorted((x['path'], x['bytes'], x['sha256']) for x in protocol['owner_file_pins'])
        require(sorted((x['path'], x['bytes'], x['sha256']) for x in before_tree['files']) == expected,
                'exact original owner namespace; no prior controller session')
        require(owner_counts(before_tree['files']) == {'native_intents': 2, 'native_returns': 2, 'files': 25},
                'completed known-loss journal prefix only')
        check = load_helper(protocol['checker'], 'mcp_saved_check')
        wire_module = load_helper(protocol['wire'], 'mcp_wire')
        request_raw = pinned(protocol['transaction_request_record'], True)[0]
        original_outcome_raw = pinned(protocol['transaction_outcome_record'], True)[0]
        _, original_outcome = check.completed_original(protocol, request_raw, original_outcome_raw,
            pinned(protocol['original_gzip'], True)[0], pinned(protocol['restored_gzip'], True)[0])
        write('OWNER_PREFLIGHT.json', before_tree)
        write('INPUT_PREFLIGHT.json', {'complete_fixed_pins': fixed_before,
              'owner_implementation_sha256': IMPLEMENTATION, 'all_original_completed_records_bound': True})
        expected_argv = [protocol['binary']['path'], 'mcp', '--path', protocol['ordered_owner_roots'][1],
                         '--runtime-config', protocol['runtime_config']['path']]
        require(protocol['mcp_argv'] == expected_argv and protocol['mcp_environment'] == {
                'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
                'TOKIO_WORKER_THREADS': '2', 'RUST_LOG': 'warn'}, 'exact stdio argv and explicit environment')
        outcome['MCP_dispatch_intents'] = 1
        process = run_session(protocol, check, wire_module, original_outcome, before)
        outcome['process'] = process
        outcome['MCP_transport_exercised'] = bool(process['wire'] is not None and
            process['wire']['sent_bytes'] > 0 and process['wire']['response_frames'] > 0)
        require(process['exit_code'] == 0 and process['supervision_error'] is None and
                process['drain_error'] is None and process['wait4']['CPU_seconds'] <= 30 and
                process['wall_seconds'] <= 60, 'one normal successful bounded MCP process')
        wire = process['wire']
        require(wire['requests_issued'] == 4 and wire['notifications_issued'] == 1 and
                wire['pending_messages'] == 0 and wire['pending_stdout_bytes'] == 0 and
                not wire['poisoned'] and not wire['sync_errors'] and
                all(wire[n]['eof'] and wire[n]['seen'] == wire[n]['stored'] and wire[n]['error'] is None
                    for n in ('stdout', 'stderr')), 'complete lossless original transport')
        outcome['complete_transport_sequence_qualified'] = True
        outcome['normal_EOF_shutdown_observed'] = True
        outcome['reported_native_patch_calls_this_invocation'] = 0
        outcome['passed'] = True
    except BaseException as error:
        outcome['errors'].append(type(error).__name__ + ': ' + str(error))
        outcome['effect_status_if_incomplete'] = 'retain original prefix; unknown is not permission to replay'
    finally:
        signal.alarm(0)
        try:
            after_tree = inventory(Path(protocol['owner_state']))
            write('OWNER_POSTCHECK.json', after_tree)
            require(before_tree is not None and owner_records(after_tree) == owner_records(before_tree),
                    'entire 25-file owner set and bytes unchanged')
            require(owner_counts(owner_records(after_tree)) == {'native_intents': 2, 'native_returns': 2, 'files': 25},
                    'no new native intent, native return or artifact')
            original_bytes = pinned(protocol['original_gzip'], True)[0]
            require(pinned(protocol['restored_gzip'], True)[0] == original_bytes, 'complete original R3 gzip retained')
            fixed_after = [pinned(x)[1] for x in fixed]
            require(fixed_before is not None and fixed_after == fixed_before, 'complete input and source identities preserved')
            write('INPUT_POSTCHECK.json', {'complete_fixed_pins': fixed_after, 'all_complete_bytes_unchanged': True})
            outcome['all_25_owner_files_complete_bytes_unchanged'] = True
            outcome['independent_native_journal_prefix'] = owner_counts(owner_records(after_tree))
            outcome['new_controller_metadata_files'] = [x['relative_path'] for x in after_tree['files']
                if Path(x['relative_path']).parts[0] not in OWNER_TREES]
            if outcome['passed']:
                outcome['actual_native_patch_calls_this_invocation'] = 0
        except BaseException as error:
            outcome['passed'] = False
            outcome['errors'].append('final byte preservation: ' + type(error).__name__ + ': ' + str(error))
        after = cgroup()
        remaining = [x for x in after['process_identities'] if x not in before['process_identities']]
        if remaining or cg_cpu(before, after) > 40:
            outcome['passed'] = False
            outcome['errors'].append('new cgroup process remains or total sampled CPU gate exceeded')
        outcome.update(driver_CPU_seconds=time.process_time() - started_cpu,
            driver_wall_seconds=time.monotonic() - started_wall, cgroup_before=before, cgroup_after=after,
            cgroup_CPU_seconds=cg_cpu(before, after), cgroup_memory_peak_bytes=int(after['memory.peak']),
            new_cgroup_processes_remaining=remaining,
            collection_scope='alarm cancelled after original process; bounded collection and outer 100-second runtime envelope remain')
        launch_pin = write('LAUNCH_RESULT.json', outcome)
    completion = {'schema': 'hepta.real24-owner.mcp-stdio-completion.v1', 'passed': False,
        'launch_result': launch_pin, 'functional_passed': outcome['passed'], 'collection_complete': False,
        'automatic_retry': False, 'ELF_full_bytes_in_archive': False}
    try:
        completion['archive'] = archive_prefix(after_tree)
        completion['collection_complete'] = True
        final = cgroup()
        require(cg_cpu(before, final) <= 40 and time.monotonic() - started_wall <= 90,
                'actual complete collection resource gate')
        completion.update(cgroup_final=final, complete_cgroup_CPU_seconds=cg_cpu(before, final),
            complete_driver_CPU_seconds=time.process_time() - started_cpu,
            complete_driver_wall_seconds=time.monotonic() - started_wall, passed=outcome['passed'])
    except BaseException as error:
        completion['collection_error'] = type(error).__name__ + ': ' + str(error)
    pin = write('COMPLETION.json', completion)
    print(json.dumps({'passed': completion['passed'], 'MCP_transport_exercised': outcome['MCP_transport_exercised'],
        'completion': pin, 'archive': completion.get('archive'), 'automatic_retry': False}), flush=True)
    return 0 if completion['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
