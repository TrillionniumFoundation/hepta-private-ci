"""One bounded currentness read of existing state and small checkpoint files."""
import datetime
import hashlib
import json
import os
from pathlib import PurePosixPath
import re
import resource
import signal
import stat
import sys
import time
import selectors
import subprocess

EVENT = 'wsp0b80-pocket4-final-readonly-refresh-once-v1'
ROOT = '/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533'
ARTIFACT = ROOT + '/candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact'
BASE = '/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67'
FILES = (
    ('control', ROOT + '/control/status.json', 131072, '1be7ac989fcb6bc2b16ce55ef595d715df8acd70959b26075ba3292468d77125'),
    ('input', ROOT + '/input/status.json', 16384, 'f47ef63bf468be5cf9321737cf84a76518f99154acd41e824494c465ab3d7219'),
    ('candidate', ARTIFACT + '/candidate.json', 262144, '4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9'),
    ('base_manifest', BASE + '/base-manifest.json', 4096, '3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701'),
    ('adapter', ARTIFACT + '/adapter.safetensors', 16384, '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'),
)
TOTAL_READ_CAP = 446464
OUTPUT_CAP = 32768
OLD_CANDIDATE = '8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a'
OLD_PARENT = '76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6'
read_bytes = emitted_bytes = 0


class Rejected(Exception):
    pass


def need(value, code):
    if not value:
        raise Rejected(code)


def emit(value):
    global emitted_bytes
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + '\n').encode()
    need(emitted_bytes + len(raw) <= OUTPUT_CAP, 'STDOUT_CAP')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    emitted_bytes += len(raw)


def metadata(s):
    return dict(dev=s.st_dev, ino=s.st_ino, bytes=s.st_size, uid=s.st_uid,
                gid=s.st_gid, mode=stat.S_IMODE(s.st_mode), nlink=s.st_nlink,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def fixed_open(path, flags):
    parts = PurePosixPath(path).parts
    need(parts[0] == '/' and '..' not in parts and len(parts) <= 24, 'FIXED_ABSOLUTE_PATH')
    parent = os.open('/', os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts[1:-1]:
            child = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                            dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(parts[-1], flags | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
    finally:
        os.close(parent)


def read_fixed(path, cap):
    global read_bytes
    fd = fixed_open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOATIME)
    try:
        before = metadata(os.fstat(fd))
        need(stat.S_ISREG(os.fstat(fd).st_mode) and before['uid'] == 1000
             and before['nlink'] == 1 and not before['mode'] & 2, 'OWNED_REGULAR_FILE')
        need(0 <= before['bytes'] <= cap, 'FILE_EXTENT_CAP')
        remaining = before['bytes']
        chunks = []
        while remaining:
            chunk = os.read(fd, min(remaining, 65536))
            read_bytes += len(chunk)
            need(read_bytes <= TOTAL_READ_CAP and bool(chunk), 'BOUNDED_COMPLETE_READ')
            chunks.append(chunk)
            remaining -= len(chunk)
        after = metadata(os.fstat(fd))
        need(before == after, 'DESCRIPTOR_CHANGED')
        return b''.join(chunks), before
    finally:
        os.close(fd)


def json_object(raw):
    def unique(items):
        result = {}
        for k, v in items:
            need(k not in result, 'DUPLICATE_JSON_KEY')
            result[k] = v
        return result
    value = json.loads(raw, object_pairs_hook=unique,
                       parse_constant=lambda _: need(False, 'NONFINITE_JSON'))
    need(type(value) is dict, 'JSON_OBJECT_REQUIRED')
    return value


def select(obj, specification):
    """Copy only explicit scalar fields. Unknown strings and fields never leave."""
    result = {}
    if type(obj) is not dict:
        return result
    for name, kind in specification.items():
        if name not in obj:
            continue
        value = obj[name]
        if kind == 'integer' and type(value) is int and abs(value) < 1 << 63:
            result[name] = value
        elif kind == 'bool' and type(value) is bool:
            result[name] = value
        elif kind == 'id' and type(value) is str and re.fullmatch('[0-9a-f]{64}', value):
            result[name] = value
        elif kind == 'code' and type(value) is str and re.fullmatch('[A-Z][A-Z0-9_]{0,95}', value):
            result[name] = value
    return result


def project(role, obj):
    if role == 'control':
        out = select(obj, {'at_ms':'integer', 'state':'code', 'last_candidate_id':'id',
            'worker_lease_acquired':'bool', 'old_mlp_training_enabled':'bool',
            'automatic_trading':'bool', 'broker_orders_sent':'integer',
            'training_data_refresh_performed':'bool'})
        out['job_counts'] = select(obj.get('job_counts'),
            {k:'integer' for k in ('ADMITTED','RUNNING','COMPLETED','FAILED')})
        out['latest_candidate_registration'] = select(obj.get('latest_candidate_registration'),
            {'checked_at_ms':'integer','candidate_id':'id','parent_id':'id','state':'code',
             'future_observations':'integer','trial_allocated':'bool','registration_is_performance_result':'bool'})
        out['training_lineage'] = select(obj.get('training_lineage'),
            {'completed_jobs_are_cumulative_updates':'bool','optimizer_reset_each_job':'bool',
             'optimizer_reset_between_epochs':'bool'})
        blockers = obj.get('current_blockers', [])
        need(type(blockers) is list and len(blockers) <= 32, 'BLOCKER_LIST_BOUND')
        out['current_blockers'] = [x for x in blockers if type(x) is str and
                                  re.fullmatch('[A-Z][A-Z0-9_]{0,95}', x)]
        out['redacted_blocker_entries'] = len(blockers) - len(out['current_blockers'])
        return out
    if role == 'input':
        out = select(obj, {'at_ms':'integer','child_pid':'integer','child_exit':'integer',
                          'process_state':'code','broker_orders_sent':'integer','source_data_deleted':'bool'})
        health = obj.get('data_health', {})
        out['data_health'] = select(health, {'at_ms':'integer','data_state':'code',
            'quote_age_ms':'integer','quote_fresh_now':'bool','last_valid_quote_unknown':'bool',
            'prior_regular_session_outage_unrecovered':'bool'})
        if type(health) is dict:
            out['current_segment_counts'] = select(health.get('current_segment_counts'),
                {k:'integer' for k in ('FAILURE','QUOTE')})
            out['collector_progress'] = select(health.get('collector_progress'),
                {'at_ms':'integer','capture_records':'integer','consecutive_failures':'integer',
                 'completed':'bool','quote_fresh_at_snapshot':'bool'})
        return out
    if role == 'candidate':
        out = select(obj, {'candidate_id':'id','parent_id':'id','adapter_sha256':'id','base_id':'id'})
        out['window'] = select(obj.get('window'), {k:'integer' for k in
            ('training_end_ms','validation_start_ms','validation_end_ms')})
        out['objective'] = select(obj.get('objective'),
            {'max_rows':'integer','max_steps':'integer','optimizer_reset_each_job':'bool',
             'optimizer_reset_between_epochs':'bool','primary_horizon_seconds':'integer'})
        out['candidate_id_equal_previous'] = obj.get('candidate_id') == OLD_CANDIDATE
        out['parent_id_equal_previous'] = obj.get('parent_id') == OLD_PARENT
        return out
    return {'projection':'hash_and_metadata_only'}


def alarm_handler(_signum, _frame):
    raise Rejected('WALL_ALARM')


"""Bounded additions to the previously reviewed currentness probe; no target import."""

UNITS = ('heptatrader-execution.service', 'heptatrader-gateway.service')
SERVICE_FIELDS = ('Id', 'LoadState', 'ActiveState', 'SubState', 'Result',
                  'MainPID', 'ExecMainCode', 'ExecMainStatus', 'NRestarts')
COLLECTOR_SHA = 'd129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6'
command_calls = command_bytes = 0

def failcode(exc):
    if isinstance(exc, OSError):
        return 'OS_ERROR_' + str(exc.errno)
    value = str(exc)
    return value if re.fullmatch('[A-Z][A-Z0-9_]{0,95}', value) else type(exc).__name__

def command_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (1, 2))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))

def bounded_command(argv):
    global command_calls, command_bytes
    command_calls += 1
    need(command_calls <= 3 and argv[0] in ('/usr/bin/systemctl', '/usr/bin/journalctl'), 'COMMAND_ALLOWLIST')
    child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, close_fds=True, preexec_fn=command_limits)
    selector = selectors.DefaultSelector()
    data = {'stdout': bytearray(), 'stderr': bytearray()}
    consumed = 0
    started = time.monotonic()
    try:
        for label, stream in (('stdout', child.stdout), ('stderr', child.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, label)
        while selector.get_map():
            need(time.monotonic() - started < 2, 'COMMAND_WALL_BOUND')
            for key, _ in selector.select(0.05):
                raw = os.read(key.fileobj.fileno(), min(4096, 32768 - consumed + 1))
                consumed += len(raw)
                command_bytes += len(raw)
                need(consumed <= 32768, 'COMMAND_OUTPUT_BOUND')
                if raw:
                    data[key.data].extend(raw)
                else:
                    selector.unregister(key.fileobj)
        remaining = 2 - (time.monotonic() - started)
        need(remaining > 0, 'COMMAND_WALL_BOUND')
        exit_code = child.wait(timeout=remaining)
        observation = {'argv': argv, 'exit_code': exit_code, 'read_bytes': consumed,
            'stdout_sha256': hashlib.sha256(data['stdout']).hexdigest(),
            'stderr_sha256': hashlib.sha256(data['stderr']).hexdigest(),
            'stdout_bytes': len(data['stdout']), 'stderr_bytes': len(data['stderr']),
            'raw_command_output_exported': False}
        need(exit_code == 0, 'READONLY_COMMAND_EXIT')
        return bytes(data['stdout']), observation
    finally:
        selector.close()
        if child.poll() is None:
            child.kill()  # Only this Popen child; no foreign PID or process group.
        child.wait(timeout=1)
        child.stdout.close()
        child.stderr.close()

def service_projection(raw):
    text = raw.decode('utf-8')
    blocks = [b for b in text.strip().split('\n\n') if b]
    need(len(blocks) == 2, 'TWO_SERVICE_BLOCKS')
    output = []
    for block in blocks:
        row = {}
        for line in block.splitlines():
            name, separator, value = line.partition('=')
            need(separator and name in SERVICE_FIELDS and name not in row, 'SERVICE_FIELD')
            if name in ('MainPID', 'ExecMainCode', 'ExecMainStatus', 'NRestarts'):
                need(re.fullmatch('[0-9]{1,18}', value) is not None, 'SERVICE_INTEGER')
                row[name] = int(value)
            elif name == 'Id':
                need(value in UNITS, 'SERVICE_ID')
                row[name] = value
            else:
                need(re.fullmatch('[a-z0-9_-]{0,48}', value) is not None, 'SERVICE_CODE')
                row[name] = value
        need(set(row) == set(SERVICE_FIELDS), 'SERVICE_FIELDS_COMPLETE')
        output.append(row)
    need({x['Id'] for x in output} == set(UNITS), 'SERVICE_AXIS')
    return output

def journal_projection(raw, unit):
    lines = raw.splitlines()
    need(len(lines) <= 6, 'JOURNAL_ROW_BOUND')
    rows = []
    markers = ('IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID',
        'TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT', 'SOCKET_CONNECT_FAILED')
    for line in lines:
        obj = json_object(line)
        timestamp = obj.get('__REALTIME_TIMESTAMP')
        need(type(timestamp) is str and re.fullmatch('[0-9]{1,20}', timestamp), 'JOURNAL_TIMESTAMP')
        message = obj.get('MESSAGE')
        need(type(message) is str and len(message) <= 16384, 'JOURNAL_MESSAGE')
        found = [x for x in markers if x in message]
        row = {'requested_unit': unit, 'at_us': int(timestamp), 'known_error_codes': found}
        status = re.search(r'Main process exited, code=([a-z-]+), status=([0-9]{1,3})/', message)
        if status:
            row['exit_kind'], row['exit_status'] = status.group(1), int(status.group(2))
        restart = re.search(r'Scheduled restart job, restart counter is at ([0-9]{1,12})\.', message)
        if restart:
            row['restart_counter'] = int(restart.group(1))
        row['message_body_redacted'] = True
        rows.append(row)
    return rows

def capture_projection(input_obj):
    global read_bytes
    health = input_obj.get('data_health', {})
    need(type(health) is dict, 'HEALTH_OBJECT')
    progress = health.get('collector_progress', {})
    need(type(progress) is dict, 'COLLECTOR_OBJECT')
    reasons = progress.get('failure_reasons', {})
    need(type(reasons) is dict and len(reasons) <= 32, 'FAILURE_REASON_BOUND')
    filtered = {key: value for key, value in reasons.items()
        if type(key) is str and re.fullmatch('[A-Z][A-Z0-9_]{0,95}', key)
        and type(value) is int and 0 <= value < 1 << 63}
    source = progress.get('source_path')
    need(type(source) is str and re.fullmatch(re.escape(ROOT + '/input') +
        r'/segment-[0-9]{15,22}-[0-9a-f]{8}/quotes\.jsonl', source), 'RECORDED_SOURCE_PATH')
    fd = fixed_open(source, os.O_RDONLY | os.O_NONBLOCK | os.O_NOATIME)
    try:
        s = os.fstat(fd)
        before = metadata(s)
        need(stat.S_ISREG(s.st_mode) and s.st_uid == 1000 and s.st_nlink == 1
             and not s.st_mode & 2 and 0 < s.st_size <= 64 << 20, 'CAPTURE_FILE_BOUND')
        parts = []
        offset = max(0, s.st_size - 8192)
        for position, length in ((0, min(s.st_size, 8192)), (offset, s.st_size - offset)):
            need(read_bytes + length <= TOTAL_READ_CAP, 'TOTAL_READ_BOUND')
            raw = os.pread(fd, length, position)
            read_bytes += len(raw)
            need(len(raw) == length, 'CAPTURE_SHORT_READ')
            parts.append(raw)
        need(before == metadata(os.fstat(fd)), 'CAPTURE_DESCRIPTOR_CHANGED')
    finally:
        os.close(fd)
    prefix, tail = parts
    need(b'\n' in prefix, 'CAPTURE_COMPLETE_HEADER')
    header = json_object(prefix.split(b'\n', 1)[0])
    content = header.get('data', {})
    need(header.get('kind') == 'HEADER' and header.get('sequence') == 0
        and type(content) is dict and content.get('source') == 'IB_TOOL_GATEWAY'
        and content.get('execution_domain') == 'PAPER'
        and content.get('collector_sha256') == COLLECTOR_SHA, 'COLLECTOR_SOURCE_BINDING')
    lines = tail.split(b'\n')[1 if offset else 0:-1]
    need(len(lines) <= 128, 'CAPTURE_TAIL_ROWS')
    failures = []
    for line in lines:
        if not line:
            continue
        obj = json_object(line)
        if obj.get('kind') != 'FAILURE':
            continue
        data = obj.get('data', {})
        need(type(data) is dict, 'FAILURE_OBJECT')
        row = select(obj, {'at_ms': 'integer', 'sequence': 'integer'})
        row.update(select(data, {'reason': 'code'}))
        row['tool_diagnostic'] = select(data.get('tool_diagnostic'),
            {'exit_code': 'integer', 'reason_code': 'code', 'reason_origin': 'code',
             'stdout_chars': 'integer', 'stderr_chars': 'integer'})
        failures.append(row)
    return {'source_path': source, 'source_identity': before,
        'collector_sha256': COLLECTOR_SHA, 'failure_reasons': filtered,
        'redacted_reason_entries': len(reasons) - len(filtered),
        'prefix_bytes': len(prefix), 'tail_bytes': len(tail), 'tail_offset': offset,
        'prefix_sha256': hashlib.sha256(prefix).hexdigest(), 'tail_sha256': hashlib.sha256(tail).hexdigest(),
        'complete_tail_records': len(lines), 'last_failure_diagnostics': failures[-3:],
        'full_capture_or_chain_read': False, 'quote_records_exported': 0}

def main():
    started, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(10)
    output = {'schema': 'hepta.pocket-final-readonly-refresh.v1', 'event': EVENT,
        'observed_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'files': [], 'failures': [], 'commands': [], 'atomic_across_files': False,
        'base_content_bytes': 0, 'new_memory_or_proc_probe': False,
        'model_or_training_calls': 0, 'new_quote_or_broker_requests': 0,
        'production_writes': 0, 'service_mutations': 0, 'systemd_read_only_IPC': True}
    protocol = None
    try:
        protocol = json.loads(sys.argv[1])
        command_index = sys.orig_argv.index('-c')
        source = sys.orig_argv[command_index + 1].encode()
        need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_APPROVED_ONCE'
            and protocol['execution_authorized'] is True
            and protocol['source_sha256'] == hashlib.sha256(source).hexdigest()
            and protocol['source_bytes'] == len(source), 'SOURCE_AND_AUTHORIZATION')
        need(os.getuid() == os.geteuid() == 1000 and sys.platform == 'linux', 'OPERATOR_IDENTITY')
        emit({'event': EVENT, 'kind': 'START', 'source_sha256': hashlib.sha256(source).hexdigest()})
        input_obj = None
        for role, path, cap, old_sha in FILES:
            row = {'role': role, 'path': path, 'read_cap': cap}
            try:
                raw, before = read_fixed(path, cap)
                digest = hashlib.sha256(raw).hexdigest()
                row.update(identity=before, sha256=digest, previous_sha256=old_sha,
                    same_bytes_as_1540=digest == old_sha, descriptor_stable=True,
                    derived_stat_version=':'.join(str(before[k]) for k in ('dev', 'ino', 'bytes', 'mtime_ns', 'ctime_ns')))
                if role != 'adapter':
                    obj = json_object(raw)
                    row['projection'] = project(role, obj)
                    if role == 'input':
                        input_obj = obj
            except Exception as exc:
                if type(exc) is Rejected and str(exc) == 'WALL_ALARM':
                    raise
                row['failure'] = failcode(exc)
                output['failures'].append(role)
            output['files'].append(row)
        need(not output['failures'], 'FIXED_STATE_READ_INCOMPLETE')
        by_role = {r['role']: r for r in output['files']}
        latest = by_role.get('control', {}).get('projection', {}).get('last_candidate_id')
        candidate = by_role.get('candidate', {}).get('projection', {}).get('candidate_id')
        output['fixed_candidate_matches_latest_recorded_id'] = latest == candidate if latest and candidate else None
        fd = fixed_open(BASE + '/model.safetensors', os.O_PATH)
        try:
            s = os.fstat(fd)
            need(stat.S_ISREG(s.st_mode), 'BASE_REGULAR_STAT_ONLY')
            identity = metadata(s)
            output['base_stat_only'] = {'path': BASE + '/model.safetensors', 'identity': identity,
                'same_metadata_as_1540': identity == protocol['previous_base_identity'],
                'content_bytes': 0, 'new_base_digest_computed': False}
        finally:
            os.close(fd)
        try:
            need(type(input_obj) is dict, 'INPUT_STATUS_REQUIRED')
            output['capture'] = capture_projection(input_obj)
        except Exception as exc:
            output['capture'] = {'failure': failcode(exc)}
            output['failures'].append('capture')
            if type(exc) is Rejected and str(exc) == 'WALL_ALARM':
                raise
        jobs = [('/usr/bin/systemctl', '--user', 'show', *UNITS,
                 '--no-pager', '--property=' + ','.join(SERVICE_FIELDS))]
        jobs += [('/usr/bin/journalctl', '--user', '-u', unit, '-n', '6', '--no-pager',
            '-o', 'json', '--output-fields=MESSAGE,__REALTIME_TIMESTAMP,_SYSTEMD_USER_UNIT') for unit in UNITS]
        for i, argv in enumerate(jobs):
            try:
                raw, observation = bounded_command(list(argv))
                observation['projection'] = service_projection(raw) if i == 0 else journal_projection(raw, UNITS[i-1])
                output['commands'].append(observation)
            except Exception as exc:
                output['commands'].append({'argv': list(argv), 'failure': failcode(exc)})
                output['failures'].append('command_' + str(i))
                if type(exc) is Rejected and str(exc) == 'WALL_ALARM':
                    raise
        output['retained_weight_identity_evidence'] = {
            'candidate_adapter_base_manifest_all_same_bytes_as_1540': all(by_role.get(k, {}).get('same_bytes_as_1540') is True for k in ('candidate', 'adapter', 'base_manifest')),
            'base_metadata_same_as_1540': output['base_stat_only']['same_metadata_as_1540'],
            'base_identity_is_prior_full_hash_plus_current_metadata_only': True,
            'current_base_full_digest_reverified': False}
    except BaseException as exc:
        output['failures'].append('EVENT')
        output['failure_code'] = failcode(exc)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    output.update(complete=not output['failures'], read_bytes=read_bytes,
        command_calls=command_calls, command_read_bytes=command_bytes,
        self_cpu_before_result=time.process_time()-cpu,
        waited_children_cpu=children.ru_utime+children.ru_stime,
        wall_before_result=time.monotonic()-started)
    emit(output)
    emit({'event': EVENT, 'kind': 'TERMINAL', 'complete': output['complete'],
        'read_bytes': read_bytes, 'command_read_bytes': command_bytes,
        'stdout_bytes_before_terminal': emitted_bytes, 'after_result_flush': True,
        'self_cpu_seconds': time.process_time()-cpu,
        'waited_children_cpu_seconds': children.ru_utime+children.ru_stime,
        'wall_seconds': time.monotonic()-started})
    need(time.monotonic()-started < 10 and time.process_time()-cpu <= 3
        and time.process_time()-cpu+children.ru_utime+children.ru_stime <= 6, 'POST_TERMINAL_FLUSH_BUDGET')
    return 0 if output['complete'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
