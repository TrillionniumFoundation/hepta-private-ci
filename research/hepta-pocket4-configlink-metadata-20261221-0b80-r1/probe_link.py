"""Once-only fixed-reference metadata; never open a symlink target or config body."""
import base64
import datetime
import hashlib
import json
import os
import posixpath
import re
import resource
import signal
import stat
import sys
import time

EVENT = 'wsp0b80-pocket4-configlink-meta-v1'
SEED_SHA = '602414fc516edca3adb34895bcc558363df7b38a7c65f605f47a1c6f2d63fed4'
ABI_TABLE_SHA = 'ae37c49896f869681c077b14a4722b7ea3909c1906de31a2e273eacdd496102b'
ROLES = ['fragment'] + ['dropin_' + str(i) for i in range(6)] + ['execution_environment']
OUTPUT_CAP = 65536
INPUT_CAP = 16384
out_bytes = 0
guard_start = time.monotonic()
counts = dict(component_opens_attempted=0, component_opens_returned=0,
              metadata_endpoints_attempted=0, metadata_endpoints_returned=0,
              readlinkat_attempted=0, readlinkat_returned=0,
              symlink_bytes_requested=0, symlink_bytes_returned=0,
              target_opens=0, config_body_bytes=0, HFX_OMS_journal_proc_bytes=0,
              systemctl=0, child_processes=0, broker_requests=0, model_calls=0,
              explicit_production_writes=0)


class Refusal(Exception):
    def __init__(self, code):
        self.code = code


def need(ok, code):
    if not ok:
        raise Refusal(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, 'DUPLICATE_JSON_KEY')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'NONFINITE_JSON'))


def emit(value):
    global out_bytes
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False) + '\n').encode()
    need(out_bytes + len(raw) <= OUTPUT_CAP, 'OUTPUT_CAP')
    out_bytes += len(raw)
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def wall_guard():
    need(time.monotonic() - guard_start < 4, 'WALL_LIMIT')


def cpu_usage():
    self_usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(self_cpu_seconds=self_usage.ru_utime + self_usage.ru_stime,
                waited_child_cpu_seconds=children.ru_utime + children.ru_stime,
                self_max_rss_kib=self_usage.ru_maxrss)


def finish_budget():
    wall_guard()
    use = cpu_usage()
    need(use['self_cpu_seconds'] <= 2 and use['waited_child_cpu_seconds'] == 0,
         'OBSERVED_CPU_LIMIT')


def bounds():
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_NPROC, (1, 1))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    need(os.getuid() == os.geteuid() == 1000, 'UID_SCOPE')
    need(sys.platform == 'linux' and os.uname().machine == 'x86_64' and
         sys.maxsize == (1 << 63) - 1 and sys.byteorder == 'little', 'ABI_SCOPE')


def identity():
    control_raw = sys.stdin.buffer.read(INPUT_CAP + 1)
    need(len(control_raw) <= INPUT_CAP, 'CONTROL_INPUT_CAP')
    control = unique(control_raw)
    need(set(control) == {'protocol_b64', 'protocol_sha256', 'seed_b64', 'abi_b64'},
         'CONTROL_FIELDS')
    raw = base64.b64decode(control['protocol_b64'], validate=True)
    need(sha(raw) == control['protocol_sha256'], 'PROTOCOL_PIN')
    protocol = unique(raw)
    indices = [i for i, arg in enumerate(sys.orig_argv) if arg == '-c']
    need(len(indices) == 1 and indices[0] + 1 < len(sys.orig_argv), 'SOURCE_ARGV_SCOPE')
    source = sys.orig_argv[indices[0] + 1].encode('utf-8')
    need(sha(source) == protocol['source_sha256'] and
         len(source) == protocol['source_bytes'], 'ACTUAL_SOURCE_PIN')
    seed_raw = base64.b64decode(control['seed_b64'], validate=True)
    need(sha(seed_raw) == SEED_SHA == protocol['seed_sha256'] and
         len(seed_raw) == protocol['seed_bytes'], 'SEED_PIN')
    seed = unique(seed_raw)
    abi_raw = base64.b64decode(control['abi_b64'], validate=True)
    need(sha(abi_raw) == protocol['abi_binding_sha256'] and
         len(abi_raw) == protocol['abi_binding_bytes'], 'ABI_BINDING_PIN')
    abi = unique(abi_raw)
    need(abi['sha256'] == ABI_TABLE_SHA and abi['readlinkat_syscall_number'] == 267 and
         abi['original_row'].split() == ['267', 'common', 'readlinkat', 'sys_readlinkat'] and
         abi['libc_wrapper_fallback_used'] is False, 'ABI_TABLE_ROW')
    need(protocol['event'] == EVENT and protocol['status'] == 'FROZEN_APPROVED_ONCE' and
         protocol['body_or_target_read_authorized'] is False and
         protocol['current_service_snapshot_claimed'] is False, 'PROTOCOL_SCOPE')
    refs = seed['references']
    need(len(refs) == 8 and [x['role'] for x in refs] == ROLES and
         len({x['path'] for x in refs}) == 8, 'REFERENCE_AXIS')
    return protocol, control['protocol_sha256'], refs


def path_parts(path):
    need(type(path) is str and path.startswith('/home/alex/') and
         re.fullmatch(r'/[A-Za-z0-9._/-]+', path) is not None, 'FIXED_PATH_SCOPE')
    parts = path.split('/')[1:]
    need(1 <= len(parts) <= 12 and all(p not in ('', '.', '..') for p in parts),
         'FIXED_PATH_COMPONENTS')
    return parts


def component(name, flags, parent=None):
    wall_guard()
    counts['component_opens_attempted'] += 1
    need(counts['component_opens_attempted'] <= 256, 'COMPONENT_LIMIT')
    fd = os.open(name, flags, dir_fd=parent)
    counts['component_opens_returned'] += 1
    return fd


def open_fixed(path):
    parts = path_parts(path)
    directory = component('/', os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for name in parts[:-1]:
            after = component(name, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                              directory)
            os.close(directory)
            directory = after
        fd = component(parts[-1], os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, directory)
        return fd
    finally:
        os.close(directory)


def fingerprint(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_uid, s.st_gid, s.st_mtime_ns, s.st_ctime_ns)


def metadata(s):
    kind = 'regular' if stat.S_ISREG(s.st_mode) else 'symlink' if stat.S_ISLNK(s.st_mode) else 'other'
    return dict(kind=kind, device=s.st_dev, inode=s.st_ino, size_bytes=s.st_size,
                uid=s.st_uid, gid=s.st_gid, mode=oct(stat.S_IMODE(s.st_mode)),
                nlink=s.st_nlink, mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def target_projection(raw, role, fixed_path):
    projection = dict(bytes=len(raw), sha256=sha(raw), complete=True,
                      absolute=raw.startswith(b'/'), target_opened=False,
                      raw_target_exported=False)
    safe_ascii = bool(raw) and re.fullmatch(rb'[A-Za-z0-9._/-]+', raw) is not None
    projection['safe_ascii_path_format'] = safe_ascii
    if role != 'fragment':
        projection['path_projection_permitted'] = False
        return projection
    if not safe_ascii:
        projection['path_projection_permitted'] = False
        return projection
    value = raw.decode('ascii')
    normalized = posixpath.normpath(value if value.startswith('/') else
                                    posixpath.join(posixpath.dirname(fixed_path), value))
    permitted = (any(normalized.startswith(p) for p in
                     ('/home/alex/', '/etc/systemd/', '/usr/lib/systemd/')) and
                 posixpath.basename(normalized).endswith('.service'))
    projection['path_projection_permitted'] = permitted
    if permitted:
        projection['lexically_normalized_service_path'] = normalized
        projection['filesystem_resolution_performed'] = False
    return projection


def inspect(ref, row, syscall, ct):
    counts['metadata_endpoints_attempted'] += 1
    need(counts['metadata_endpoints_attempted'] <= 8, 'ENDPOINT_LIMIT')
    fd = open_fixed(ref['path'])
    try:
        before = os.fstat(fd)
        row['metadata'] = metadata(before)
        need(stat.S_ISREG(before.st_mode) or stat.S_ISLNK(before.st_mode), 'ENDPOINT_TYPE')
        if stat.S_ISLNK(before.st_mode):
            need(0 <= before.st_size <= 4096, 'SYMLINK_STAT_SIZE_LIMIT')
            wall_guard()
            counts['readlinkat_attempted'] += 1
            need(counts['readlinkat_attempted'] <= 8, 'READLINK_COUNT_LIMIT')
            counts['symlink_bytes_requested'] += 4097
            need(counts['symlink_bytes_requested'] <= 32776, 'READLINK_REQUEST_LIMIT')
            buf = ct.create_string_buffer(4097)
            ct.set_errno(0)
            length = syscall(267, fd, b'', ct.cast(buf, ct.c_void_p), 4097)
            if length < 0:
                row['readlink_errno'] = int(ct.get_errno())
                raise Refusal('READLINK_SYSCALL_ERROR_NO_FALLBACK')
            counts['readlinkat_returned'] += 1
            need(length <= 4097, 'READLINK_RETURN_DOMAIN')
            counts['symlink_bytes_returned'] += length
            row['readlink_returned_bytes'] = length
            need(length < 4097, 'READLINK_POSSIBLY_TRUNCATED')
            raw = bytes(buf.raw[:length])
            row['target_projection'] = target_projection(raw, ref['role'], ref['path'])
            if ref['role'] == 'fragment':
                need(row['target_projection']['path_projection_permitted'], 'FRAGMENT_TARGET_POLICY')
        after = os.fstat(fd)
        need(fingerprint(before) == fingerprint(after), 'OBJECT_IDENTITY_CHANGED')
        row['same_fd_identity_stable'] = True
        counts['metadata_endpoints_returned'] += 1
    finally:
        os.close(fd)


def main():
    global guard_start
    guard_start = time.monotonic()
    def timeout(_signum, _frame):
        raise Refusal('WALL_ALARM')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(4)
    result = dict(schema='wsp.pocket4.configlink-meta.result.v1', event=EVENT,
                  files=[], current_service_snapshot_claimed=False,
                  prior_reference_snapshot='2026-12-21 23:38:46 America/New_York',
                  target_body_read_authorized=False, phase_B_authorized=False,
                  kernel_atime_or_cache_updates_not_excluded=True,
                  cgroup_actual_verified=False, requires_original_durable_exit0=True)
    failed = False
    try:
        bounds()
        protocol, protocol_sha, references = identity()
        result.update(source_sha256=protocol['source_sha256'], protocol_sha256=protocol_sha,
                      seed_sha256=SEED_SHA, abi_table_sha256=ABI_TABLE_SHA,
                      observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      profile=dict(python=sys.version, uid=os.getuid(), machine=os.uname().machine,
                                   affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0)))
        import ctypes as ct
        need(ct.sizeof(ct.c_void_p) == ct.sizeof(ct.c_long) == 8, 'SYSCALL_ABI_WIDTH')
        syscall = ct.CDLL(None, use_errno=True).syscall
        syscall.restype = ct.c_long
        syscall.argtypes = [ct.c_long, ct.c_int, ct.c_char_p, ct.c_void_p, ct.c_size_t]
        emit(dict(kind='EVENT_STARTED', event=EVENT, protocol_sha256=protocol_sha,
                  source_sha256=protocol['source_sha256'], seed_sha256=SEED_SHA))
        for ref in references:
            wall_guard()
            row = dict(role=ref['role'], known_input_path_exported=False, body_bytes=0)
            result['files'].append(row)
            inspect(ref, row, syscall, ct)
        need(counts['metadata_endpoints_returned'] == 8, 'COMPLETE_EIGHT_AXIS')
        finish_budget()
    except Refusal as exc:
        failed = True
        result['failure_code'] = exc.code
    except OSError as exc:
        failed = True
        result['failure_code'] = 'OS_ERROR_REDACTED'
        result['errno'] = exc.errno
    except BaseException:
        failed = True
        result['failure_code'] = 'UNEXPECTED_EXCEPTION_REDACTED'
    result.update(status='FAILED' if failed else 'METADATA_COMPLETE', counts=counts,
                  cpu_before_result=cpu_usage(), guarded_wall_before_result=time.monotonic()-guard_start)
    try:
        emit(dict(kind='RESULT', result=result))
        finish_budget()
        emit(dict(kind='TERMINAL', event=EVENT, passed=not failed,
                  cpu_before_terminal=cpu_usage(), guarded_wall_before_terminal=time.monotonic()-guard_start,
                  stdout_bytes_before_terminal=out_bytes, raw_unknown_target_exported=False))
        finish_budget()
    except BaseException:
        return 1
    finally:
        signal.alarm(0)
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
