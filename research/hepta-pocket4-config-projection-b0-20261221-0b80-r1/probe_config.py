"""Bounded configuration projection only. Never opens state, credentials or broker."""
import base64
import datetime
import hashlib
import json
import math
import os
import re
import resource
import signal
import stat
import sys
import time

EVENT = 'wsp0b80-pocket4-config-projection-v1'
OUTPUT_CAP, CONTROL_CAP, BODY_CAP = 65536, 32768, 18525
EXPECTED_EXE = '/home/alex/.local/share/heptatrader/execution-candidates/sdk-9682cca-20261027/payload/bin/hepta-ib-executiond'
ENV_FILE = '/home/alex/.config/heptatrader/execution.env'
KEYS = (
    'HEPTA_IB_EXECUTION_MODE', 'HEPTA_IB_PAPER_OBSERVATION_ONLY', 'HEPTA_IB_PAPER_USER_SCOPE',
    'HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID', 'HEPTA_IB_EXECUTION_DOMAIN_ID', 'HEPTA_IB_PAPER_ACCOUNT',
    'HEPTA_IB_PAPER_CLIENT_ID', 'HEPTA_IB_PAPER_MAX_GROSS_POSITION', 'HEPTA_IB_PAPER_QUOTE_CONTRACTS',
    'HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY', 'HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY',
    'STATE_DIRECTORY', 'CREDENTIALS_DIRECTORY', 'HEPTA_OMS_REPLAY_MAX_BYTES',
    'HEPTA_OMS_REPLAY_MAX_RECORDS', 'HEPTA_OMS_REPLAY_MAX_RECORD_BYTES')
KNOWN_DIRECTIVES = ('Environment', 'EnvironmentFile', 'PassEnvironment', 'UnsetEnvironment',
                    'ExecStart', 'WorkingDirectory', 'StateDirectory', 'RuntimeDirectory',
                    'LoadCredential', 'LoadCredentialEncrypted', 'SetCredential', 'SetCredentialEncrypted')
guard_start = time.monotonic()
out_bytes = 0
counts = dict(component_open_attempts=0, component_open_returns=0, endpoints_opened=0,
              readlink_calls=0, readlink_request_bytes=0, readlink_return_bytes=0,
              config_files_read=0, config_body_bytes=0, body_read_calls=0,
              state_or_credential_or_OMS_or_HFX_or_journal_or_proc_bytes=0,
              systemctl_calls=0, child_processes=0, broker_requests=0,
              model_calls=0, production_writes=0)


class Refusal(Exception):
    def __init__(self, code): self.code = code


def need(ok, code):
    if not ok: raise Refusal(code)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def unique(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'DUPLICATE_JSON_KEY')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'NONFINITE_JSON'))


def emit(value):
    global out_bytes
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    need(out_bytes + len(raw) <= OUTPUT_CAP, 'OUTPUT_CAP')
    out_bytes += len(raw)
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def wall_guard(): need(time.monotonic() - guard_start < 5, 'WALL_LIMIT')


def usage():
    r = resource.getrusage(resource.RUSAGE_SELF)
    c = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(self_cpu_seconds=r.ru_utime + r.ru_stime, self_max_rss_kib=r.ru_maxrss,
                waited_child_cpu_seconds=c.ru_utime + c.ru_stime)


def finish_budget():
    wall_guard()
    r = usage()
    need(r['self_cpu_seconds'] <= 3 and r['waited_child_cpu_seconds'] == 0, 'CPU_LIMIT')


def bounds():
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_CAP, OUTPUT_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_NPROC, (1, 1))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15: os.nice(15 - os.nice(0))
    need(os.getuid() == os.geteuid() == 1000, 'UID_SCOPE')
    need(sys.platform == 'linux' and os.uname().machine == 'x86_64' and
         sys.maxsize == (1 << 63) - 1 and sys.byteorder == 'little', 'ABI_SCOPE')


def identity():
    raw = sys.stdin.buffer.read(CONTROL_CAP + 1)
    need(len(raw) <= CONTROL_CAP, 'CONTROL_CAP')
    control = unique(raw)
    need(set(control) == {'protocol_b64', 'protocol_sha256', 'binding_b64', 'abi_b64'}, 'CONTROL_FIELDS')
    protocol_raw = base64.b64decode(control['protocol_b64'], validate=True)
    need(sha(protocol_raw) == control['protocol_sha256'], 'PROTOCOL_PIN')
    p = unique(protocol_raw)
    index = [i for i, a in enumerate(sys.orig_argv) if a == '-c']
    need(len(index) == 1 and index[0] + 1 < len(sys.orig_argv), 'SOURCE_ARGV')
    source = sys.orig_argv[index[0] + 1].encode('utf-8')
    need(sha(source) == p['source_sha256'] and len(source) == p['source_bytes'], 'ACTUAL_SOURCE_PIN')
    binding_raw = base64.b64decode(control['binding_b64'], validate=True)
    need(sha(binding_raw) == p['input_binding_sha256'] and len(binding_raw) == p['input_binding_bytes'], 'BINDING_PIN')
    binding = unique(binding_raw)
    abi_raw = base64.b64decode(control['abi_b64'], validate=True)
    need(sha(abi_raw) == p['abi_binding_sha256'] and len(abi_raw) == p['abi_binding_bytes'], 'ABI_PIN')
    abi = unique(abi_raw)
    need(abi['readlinkat_syscall_number'] == 267 and
         abi['sha256'] == 'ae37c49896f869681c077b14a4722b7ea3909c1906de31a2e273eacdd496102b' and
         abi['libc_wrapper_fallback_used'] is False, 'ABI_TABLE')
    need(p['event'] == EVENT and p['status'] == 'FROZEN_APPROVED_ONCE' and
         p['journal_HFX_state_or_credential_body_authorized'] is False and
         p['full_effective_process_environment_claimed'] is False, 'PROTOCOL_SCOPE')
    roles = ['fragment'] + ['dropin_' + str(i) for i in range(6)] + ['execution_environment']
    refs = binding['references']
    need(len(refs) == 8 and [r['role'] for r in refs] == roles and
         len({r['path'] for r in refs}) == 8 and refs[-1]['path'] == ENV_FILE, 'FIXED_REFERENCE_AXIS')
    need(binding['origin_job_id'] == '1a29c27df81-d253-7e98' and
         binding['fragment_target']['size_cap_bytes'] == 16384 and
         binding['stable_body_bytes_upper_bound'] == 18517, 'FIXED_ORIGIN_SCOPE')
    return p, control['protocol_sha256'], binding


def metadata(s):
    return dict(kind='regular' if stat.S_ISREG(s.st_mode) else 'symlink' if stat.S_ISLNK(s.st_mode) else 'other',
                device=s.st_dev, inode=s.st_ino, size_bytes=s.st_size, uid=s.st_uid, gid=s.st_gid,
                mode=oct(stat.S_IMODE(s.st_mode)), nlink=s.st_nlink,
                mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)


def open_component(name, flags, parent=None):
    wall_guard()
    counts['component_open_attempts'] += 1
    need(counts['component_open_attempts'] <= 256, 'COMPONENT_CAP')
    fd = os.open(name, flags, dir_fd=parent)
    counts['component_open_returns'] += 1
    return fd


def open_path(path, body):
    need(type(path) is str and path.startswith('/home/alex/') and
         re.fullmatch(r'/[A-Za-z0-9._/-]+', path) is not None, 'FIXED_PATH_SCOPE')
    parts = path.split('/')[1:]
    need(1 <= len(parts) <= 14 and all(x not in ('', '.', '..') for x in parts), 'PATH_COMPONENTS')
    parent = open_component('/', os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        for part in parts[:-1]:
            new = open_component(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, parent)
            os.close(parent)
            parent = new
        flags = (os.O_RDONLY | os.O_NOATIME | os.O_NONBLOCK) if body else os.O_PATH
        return open_component(parts[-1], flags | os.O_NOFOLLOW | os.O_CLOEXEC, parent)
    finally:
        os.close(parent)


def take_bytes(fd, size):
    chunks, total = [], 0
    while total <= size:
        wall_guard()
        requested = min(4096, size + 1 - total)
        need(counts['config_body_bytes'] + requested <= BODY_CAP, 'TOTAL_BODY_CAP')
        counts['body_read_calls'] += 1
        need(counts['body_read_calls'] <= 32, 'BODY_READ_CALL_CAP')
        block = os.read(fd, requested)
        counts['config_body_bytes'] += len(block)
        if not block: break
        chunks.append(block)
        total += len(block)
    need(total == size, 'CONTENT_LENGTH_CHANGED')
    counts['config_files_read'] += 1
    return b''.join(chunks)


def capture(binding, result, syscall, ct):
    held, content = [], {}
    try:
        link = binding['references'][0]
        linkfd = open_path(link['path'], False)
        counts['endpoints_opened'] += 1
        held.append((linkfd, None, 'fragment_link'))
        held[-1] = (linkfd, metadata(os.fstat(linkfd)), 'fragment_link')
        need(held[-1][1] == link['metadata'] and held[-1][1]['kind'] == 'symlink', 'LINK_METADATA_CHANGED')
        buf = ct.create_string_buffer(4097)
        counts['readlink_calls'] += 1
        counts['readlink_request_bytes'] += 4097
        ct.set_errno(0)
        length = syscall(267, linkfd, b'', ct.cast(buf, ct.c_void_p), 4097)
        need(0 <= length < 4097, 'READLINK_ERROR_OR_TRUNCATION')
        counts['readlink_return_bytes'] += length
        raw = bytes(buf.raw[:length])
        target = binding['fragment_target']
        need(len(raw) == link['metadata']['size_bytes'] and sha(raw) == target['link_bytes_sha256'] and
             raw == target['path'].encode('ascii'), 'FRAGMENT_TARGET_CHANGED')
        files = [dict(role='fragment_target', path=target['path'], cap=16384, expected=None)]
        files += [dict(role=r['role'], path=r['path'], cap=r['metadata']['size_bytes'], expected=r['metadata'])
                  for r in binding['references'][1:]]
        for row in files:
            fd = open_path(row['path'], True)
            counts['endpoints_opened'] += 1
            held.append((fd, None, row['role']))
            before = metadata(os.fstat(fd))
            held[-1] = (fd, before, row['role'])
            need(before['kind'] == 'regular' and before['nlink'] == 1 and
                 0 <= before['size_bytes'] <= row['cap'], 'REGULAR_FILE_SCOPE')
            if row['expected'] is not None:
                need(before == row['expected'], 'KNOWN_METADATA_CHANGED')
            else:
                need(before['uid'] in (0, 1000) and not (int(before['mode'], 8) & 0o022), 'TARGET_OWNER_OR_MODE')
        need(counts['endpoints_opened'] == 9, 'ENDPOINT_AXIS')
        for fd, before, role in held[1:]:
            raw = take_bytes(fd, before['size_bytes'])
            content[role] = raw
            result['content_digests'].append(dict(role=role, metadata=before, bytes=len(raw), sha256=sha(raw)))
        for fd, before, role in held:
            need(metadata(os.fstat(fd)) == before, 'SAME_FD_IDENTITY_CHANGED')
        need(counts['config_files_read'] == 8, 'BODY_FILE_AXIS')
        result['same_fd_metadata_stable'] = True
        emit(dict(kind='CONTENT_DIGESTS', event=EVENT, files=result['content_digests'],
                  body_contents_exported=False, effective_configuration_claimed=False))
        return content
    finally:
        errors = False
        for fd, _, _ in reversed(held):
            try: os.close(fd)
            except OSError: errors = True
        need(not errors, 'FD_CLOSE_FAILURE')


def lines(raw):
    text = raw.decode('utf-8', 'strict')
    need('\0' not in text and all(ord(c) >= 32 or c in '\n\r\t' for c in text), 'TEXT_CONTROL_CHARACTER')
    rows = text.splitlines()
    need(len(rows) <= 256 and all(len(x) <= 8192 for x in rows), 'TEXT_LINE_CAP')
    return rows


def literal_words(text):
    """Strict subset: whole-word quotes or bare words, no escapes/specifiers/expansion."""
    need(not any(c in text for c in ('\\', '`', '$', '%', '\0')), 'LITERAL_SYNTAX_UNSUPPORTED')
    words, i = [], 0
    while i < len(text):
        while i < len(text) and text[i] in ' \t': i += 1
        if i == len(text): break
        if text[i] in ('\"', "'"):
            quote = text[i]
            end = text.find(quote, i + 1)
            need(end >= 0 and (end + 1 == len(text) or text[end + 1] in ' \t'), 'LITERAL_QUOTE_UNSUPPORTED')
            words.append(text[i + 1:end])
            i = end + 1
        else:
            end = i
            while end < len(text) and text[end] not in ' \t': end += 1
            word = text[i:end]
            need(not any(c in word for c in ('\"', "'")), 'LITERAL_QUOTE_UNSUPPORTED')
            words.append(word)
            i = end
        need(len(words) <= 64, 'LITERAL_WORD_COUNT')
    return words


def assignment(word):
    key, sep, value = word.partition('=')
    need(sep and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', key) is not None, 'ASSIGNMENT_SYNTAX')
    return key, value


def parse_env(raw):
    values, duplicate_keys, unknown = {}, set(), 0
    for row in lines(raw):
        row = row.strip()
        if not row or row.startswith(('#', ';')): continue
        need(not row.endswith('\\'), 'ENV_CONTINUATION_UNSUPPORTED')
        key, sep, tail = row.partition('=')
        key = key.strip()
        need(sep and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', key) is not None, 'ENV_LINE_UNSUPPORTED')
        words = literal_words(tail.strip())
        need(len(words) <= 1, 'ENV_VALUE_WHITESPACE_UNSUPPORTED')
        value = words[0] if words else ''
        if key not in KEYS:
            unknown += 1
            continue
        if key in values: duplicate_keys.add(key)
        values[key] = value
    return values, dict(whitelist_duplicates=[k for k in KEYS if k in duplicate_keys], unknown_assignments_omitted=unknown)


def executable_projection(value):
    words = literal_words(value)
    if not words: return dict(reset=True)
    executable = words[0]
    if executable[:1] in ('-', '@', ':', '+', '!'):
        return dict(command_prefix_present=True, executable_path_exported=False, arguments_exported=False)
    return dict(command_prefix_present=False, matches_previous_observed_execution_binary=executable == EXPECTED_EXE,
                basename_kind='hepta-ib-executiond' if executable.rsplit('/', 1)[-1] == 'hepta-ib-executiond'
                else 'shell' if executable in ('/bin/sh', '/bin/bash', '/usr/bin/bash')
                else 'python' if executable in ('/usr/bin/python3', '/usr/bin/python3.14') else 'OTHER',
                executable_path_exported=False, arguments_exported=False)


def parse_unit(raw, role):
    section, env, counts_local, execs = '', {}, {k:0 for k in KNOWN_DIRECTIVES}, []
    resets, envfiles, blocked = 0, [], []
    for row in lines(raw):
        row = row.strip()
        if not row or row.startswith(('#', ';')): continue
        need(not row.endswith('\\'), 'UNIT_CONTINUATION_UNSUPPORTED')
        if row.startswith('[') and row.endswith(']'):
            section = row[1:-1]
            continue
        key, sep, value = row.partition('=')
        key = key.strip()
        need(sep, 'UNIT_LINE_UNSUPPORTED')
        if section != 'Service' or key not in KNOWN_DIRECTIVES: continue
        counts_local[key] += 1
        value = value.strip()
        if key == 'Environment':
            words = literal_words(value)
            if not words:
                env.clear()
                resets += 1
            for word in words:
                name, val = assignment(word)
                if name in KEYS: env[name] = val
        elif key == 'EnvironmentFile':
            words = literal_words(value)
            need(len(words) <= 1, 'MULTIPLE_ENVFILE_WORDS_UNSUPPORTED')
            if not words:
                envfiles.append(dict(reset=True))
            else:
                optional = words[0].startswith('-')
                path = words[0][1:] if optional else words[0]
                envfiles.append(dict(reset=False, matches_bound_environment_file=path == ENV_FILE,
                                     optional=optional, unknown_path_exported=False))
        elif key == 'ExecStart':
            execs.append(executable_projection(value))
        elif key in ('PassEnvironment', 'UnsetEnvironment'):
            blocked.append(key)
        # WorkingDirectory, directories and all credential directive values are deliberately omitted.
    return env, dict(role=role, service_directive_counts=counts_local, environment_reset_count=resets,
                     environment_files=envfiles, execution_commands=execs,
                     inherited_or_unset_directives_present=sorted(set(blocked)),
                     directive_values_not_whitelisted_are_omitted=True)


def bounded_uint(value, limit):
    if not isinstance(value, str) or re.fullmatch(r'[0-9]{1,20}', value) is None: return None
    n = int(value)
    return n if 0 <= n <= limit else None


def project(values):
    out = dict(present_whitelist_keys=[k for k in KEYS if k in values],
               account_agent_client_path_values_or_value_hashes_exported=False,
               projection_is_full_runtime_validation=False)
    mode = values.get('HEPTA_IB_EXECUTION_MODE')
    out['mode_literal'] = 'ABSENT' if mode is None else mode if mode in ('', 'DISABLED', 'PAPER') else 'OTHER'
    for key in ('HEPTA_IB_PAPER_OBSERVATION_ONLY', 'HEPTA_IB_PAPER_USER_SCOPE',
                'HEPTA_EXECUTION_EXTERNAL_P1_CANARY_LMT_DAY', 'HEPTA_EXECUTION_EXTERNAL_QUALIFICATION_LMT_DAY'):
        value = values.get(key)
        out[key] = 'ABSENT' if value is None else value if value in ('0', '1', '') else 'OTHER'
    agent = values.get('HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID', '')
    domain = values.get('HEPTA_IB_EXECUTION_DOMAIN_ID', '')
    out.update(agent_present=bool(agent), account_present=bool(values.get('HEPTA_IB_PAPER_ACCOUNT')),
               agent_lexically_canonical=re.fullmatch(r'[a-z][a-z0-9-]{0,31}', agent) is not None,
               domain_kind='ABSENT_OR_EMPTY' if not domain else 'PAPER' if domain == 'PAPER'
               else 'PAPER_SCOPED' if re.fullmatch(r'PAPER:[a-z][a-z0-9-]{0,31}', domain) else 'OTHER',
               explicit_domain_matches_explicit_agent=bool(agent) and domain == 'PAPER:' + agent)
    client = bounded_uint(values.get('HEPTA_IB_PAPER_CLIENT_ID'), 65535)
    out['client_literal_positive_uint16'] = client is not None and client > 0
    gross = values.get('HEPTA_IB_PAPER_MAX_GROSS_POSITION')
    try: out['gross_literal_finite_positive'] = gross is not None and math.isfinite(float(gross)) and float(gross) > 0
    except (ValueError, OverflowError): out['gross_literal_finite_positive'] = False
    for key in ('STATE_DIRECTORY', 'CREDENTIALS_DIRECTORY'):
        value = values.get(key, '')
        out[key] = dict(present=bool(value), is_single_absolute_lexical_path=bool(re.fullmatch(r'/[A-Za-z0-9._/-]+', value)),
                        value_and_value_hash_omitted=True)
    contracts = values.get('HEPTA_IB_PAPER_QUOTE_CONTRACTS')
    rows = [] if contracts is None or contracts == '' else contracts.split(';')
    out['quote_contracts'] = dict(present=contracts is not None, entries=min(len(rows), 65),
                                 within_64_entries=len(rows) <= 64, cash=0, crypto=0, other_or_malformed=0,
                                 instrument_symbol_exchange_currency_values_omitted=True)
    for row in rows[:64]:
        f = row.split('|')
        key = 'cash' if len(f) == 5 and f[2] == 'CASH' else 'crypto' if len(f) == 5 and f[2] == 'CRYPTO' else 'other_or_malformed'
        out['quote_contracts'][key] += 1
    out['explicit_replay_integer_limits'] = {}
    for key in ('HEPTA_OMS_REPLAY_MAX_BYTES', 'HEPTA_OMS_REPLAY_MAX_RECORDS', 'HEPTA_OMS_REPLAY_MAX_RECORD_BYTES'):
        out['explicit_replay_integer_limits'][key] = dict(present=key in values, literal_uint=bounded_uint(values.get(key), 1 << 40))
    return out


def main():
    global guard_start
    guard_start = time.monotonic()
    def timeout(_signum, _frame): raise Refusal('WALL_ALARM')
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(5)
    failed = False
    result = dict(schema='wsp.pocket4.config-projection.result.v1', event=EVENT, content_digests=[],
                  binding='configured_source_projection_only', current_service_snapshot_claimed=False,
                  full_systemd_or_process_environment_evaluation=False, invalid_branch_determined=False,
                  journal_HFX_state_or_credential_body_read=False, cgroup_actual_verified=False,
                  body_contents_or_sensitive_values_exported=False, historical_failure_input_bound=False)
    try:
        bounds()
        protocol, protocol_sha, binding = identity()
        result.update(source_sha256=protocol['source_sha256'], protocol_sha256=protocol_sha,
                      input_binding_sha256=protocol['input_binding_sha256'],
                      observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      profile=dict(python=sys.version, uid=os.getuid(), machine=os.uname().machine,
                                   affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0)))
        import ctypes as ct
        need(ct.sizeof(ct.c_void_p) == ct.sizeof(ct.c_long) == 8, 'SYSCALL_ABI_WIDTH')
        syscall = ct.CDLL(None, use_errno=True).syscall
        syscall.restype = ct.c_long
        syscall.argtypes = [ct.c_long, ct.c_int, ct.c_char_p, ct.c_void_p, ct.c_size_t]
        emit(dict(kind='EVENT_STARTED', event=EVENT, source_sha256=protocol['source_sha256'], protocol_sha256=protocol_sha))
        content = capture(binding, result, syscall, ct)
        projections = []
        result['per_file_projections'] = projections
        for role in ['fragment_target'] + ['dropin_' + str(i) for i in range(6)] + ['execution_environment']:
            wall_guard()
            try:
                values, structure = parse_env(content[role]) if role == 'execution_environment' else parse_unit(content[role], role)
                projections.append(dict(role=role, literal_projection_complete=True, structure=structure,
                                        explicit_local_assignments=project(values)))
                values.clear()
            except Refusal as exc:
                failed = True
                projections.append(dict(role=role, literal_projection_complete=False, failure_code=exc.code,
                                        private_values_exported=False))
            except (ValueError, UnicodeError):
                failed = True
                projections.append(dict(role=role, literal_projection_complete=False,
                                        failure_code='TEXT_OR_LITERAL_PARSE_REDACTED', private_values_exported=False))
        result['all_eight_literal_projections_complete'] = all(x['literal_projection_complete'] for x in projections)
        result['cross_file_precedence_or_effective_environment_inferred'] = False
        result['status'] = 'CONFIGURATION_PROJECTION_COMPLETE_NOT_RUNTIME_VALIDATION'
        content.clear()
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
    if failed: result['status'] = 'FAILED'
    result.update(counts=counts, cpu_before_result=usage(), guarded_wall_before_result=time.monotonic() - guard_start)
    try:
        emit(dict(kind='RESULT', result=result))
        finish_budget()
        emit(dict(kind='TERMINAL', event=EVENT, passed=not failed, cpu_before_terminal=usage(),
                  guarded_wall_before_terminal=time.monotonic() - guard_start,
                  stdout_bytes_before_terminal=out_bytes, requires_original_durable_exit0=True))
        finish_budget()
    except BaseException:
        return 1
    finally:
        signal.alarm(0)
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
