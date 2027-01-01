"""Read only a bounded projection of the currently recorded collector failure."""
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

EVENT = 'wsp0b80-pocket-capture-failure-origin-read-once-v1'
ROOT = '/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533/input'
STATUS = ROOT + '/status.json'
COLLECTOR_SHA = 'd129a9520bbd9779e51d1174668e9dc949aa4ee4f48cd2e724c926596c3621c6'
read_bytes = 0


def need(value, code):
    if not value:
        raise ValueError(code)


def metadata(s):
    return dict(dev=s.st_dev, ino=s.st_ino, bytes=s.st_size, uid=s.st_uid,
                mode=stat.S_IMODE(s.st_mode), nlink=s.st_nlink,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def opened(path):
    parts = PurePosixPath(path).parts
    need(parts[0] == '/' and '..' not in parts and len(parts) <= 24, 'ABSOLUTE_FIXED_PATH')
    fd = os.open('/', os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts[1:-1]:
            child = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                            dir_fd=fd)
            os.close(fd)
            fd = child
        result = os.open(parts[-1], os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW |
                         os.O_NOATIME | os.O_CLOEXEC, dir_fd=fd)
    finally:
        os.close(fd)
    before = os.fstat(result)
    if not (stat.S_ISREG(before.st_mode) and before.st_uid == 1000 and
            before.st_nlink == 1 and not before.st_mode & 2):
        os.close(result)
        raise ValueError('OWNED_REGULAR_FILE')
    return result, metadata(before)


def chunk(fd, offset, length):
    global read_bytes
    need(0 <= length <= 16384 and read_bytes + length <= 32768, 'READ_BUDGET')
    raw = os.pread(fd, length, offset)
    read_bytes += len(raw)
    need(len(raw) == length, 'SHORT_READ')
    return raw


def strict(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, 'DUPLICATE_FIELD')
            result[key] = value
        return result
    def bad_constant(_):
        raise ValueError('NONFINITE_JSON')
    value = json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)
    need(type(value) is dict, 'JSON_OBJECT')
    return value


def code(value):
    return value if type(value) is str and re.fullmatch('[A-Z][A-Z0-9_]{0,95}', value) else None


def small_integer(value):
    return value if type(value) is int and abs(value) < 1 << 63 else None


def digest(value):
    return value if type(value) is str and re.fullmatch('[0-9a-f]{64}', value) else None


def read_projection():
    fd, before = opened(STATUS)
    try:
        need(0 < before['bytes'] <= 16384, 'STATUS_EXTENT')
        raw = chunk(fd, 0, before['bytes'])
        need(before == metadata(os.fstat(fd)), 'STATUS_CHANGED')
    finally:
        os.close(fd)
    state = strict(raw)
    progress = state.get('data_health', {}).get('collector_progress', {})
    source = progress.get('source_path')
    need(type(source) is str and re.fullmatch(re.escape(ROOT) +
         r'/segment-[0-9]{15,22}-[0-9a-f]{8}/quotes\.jsonl', source), 'RECORDED_SOURCE_PATH')
    fd, source_before = opened(source)
    try:
        size = source_before['bytes']
        need(0 < size <= 64 * 1024 * 1024, 'SOURCE_EXTENT')
        prefix = chunk(fd, 0, min(size, 8192))
        offset = max(0, size - 8192)
        tail = chunk(fd, offset, size - offset)
        need(source_before == metadata(os.fstat(fd)), 'SOURCE_CHANGED')
    finally:
        os.close(fd)
    need(b'\n' in prefix, 'COMPLETE_HEADER')
    header = strict(prefix.split(b'\n', 1)[0])
    need(header.get('kind') == 'HEADER' and header.get('sequence') == 0, 'SOURCE_HEADER')
    hdata = header.get('data', {})
    need(hdata.get('source') == 'IB_TOOL_GATEWAY' and hdata.get('execution_domain') == 'PAPER'
         and hdata.get('collector_sha256') == COLLECTOR_SHA, 'ACTUAL_COLLECTOR_SOURCE_BINDING')
    lines = tail.split(b'\n')
    if offset:
        lines = lines[1:]
    lines = lines[:-1]  # Never consume an unfinished last record.
    need(len(lines) <= 128, 'TAIL_RECORD_BOUND')
    failures = []
    for line in lines:
        if not line:
            continue
        record = strict(line)
        if record.get('kind') != 'FAILURE':
            continue
        data = record.get('data', {})
        diagnostic = data.get('tool_diagnostic', {})
        failures.append(dict(sequence=small_integer(record.get('sequence')),
            at_ms=small_integer(record.get('at_ms')), reason=code(data.get('reason')),
            record_sha256=digest(record.get('sha256')),
            tool_diagnostic=dict(exit_code=small_integer(diagnostic.get('exit_code')),
                reason_code=code(diagnostic.get('reason_code')),
                reason_origin=code(diagnostic.get('reason_origin')),
                stdout_chars=small_integer(diagnostic.get('stdout_chars')),
                stderr_chars=small_integer(diagnostic.get('stderr_chars')),
                stdout_text_sha256=digest(diagnostic.get('stdout_text_sha256')),
                stderr_text_sha256=digest(diagnostic.get('stderr_text_sha256')))))
    return dict(status_identity=before, status_sha256=hashlib.sha256(raw).hexdigest(),
        status_at_ms=small_integer(state.get('at_ms')), child_pid=small_integer(state.get('child_pid')),
        source_path=source, source_identity=source_before, collector_sha256=COLLECTOR_SHA,
        source_prefix_bytes=len(prefix), source_tail_offset=offset, source_tail_bytes=len(tail),
        source_prefix_sha256=hashlib.sha256(prefix).hexdigest(),
        source_tail_sha256=hashlib.sha256(tail).hexdigest(), complete_tail_records=len(lines),
        last_failure_diagnostics=failures[-3:], full_source_read=False,
        full_chain_verified=False, cross_file_atomic=False)


def main():
    started, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(ValueError('WALL_ALARM')))
    signal.alarm(5)
    result = dict(event=EVENT, observed_at_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  complete=False, model_calls=0, new_quote_requests=0, network_calls=0,
                  production_writes=0, service_actions=0)
    try:
        need(os.getuid() == os.geteuid() == 1000, 'USER_IDENTITY')
        result['projection'] = read_projection()
        result['complete'] = True
    except Exception as exc:
        result['failure_code'] = ('OS_ERROR_' + str(exc.errno) if isinstance(exc, OSError)
                                  else code(str(exc)) or type(exc).__name__)
    result.update(read_bytes=read_bytes, cpu_before_result=time.process_time()-cpu,
                  wall_before_result=time.monotonic()-started)
    raw = (json.dumps(result, sort_keys=True, allow_nan=False)+'\n').encode()
    need(len(raw) <= 8192, 'OUTPUT_BUDGET')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    return 0 if result['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
