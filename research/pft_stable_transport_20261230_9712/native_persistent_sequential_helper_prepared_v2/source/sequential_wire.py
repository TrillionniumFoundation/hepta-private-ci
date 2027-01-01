"""One-generation, one-outstanding-request wire. No import-time native work."""
import hashlib
import os
from pathlib import Path
import re
import stat
import struct

from bench_contract import (BODY_PIN, CAPSULE_PIN, CLOSURE_PIN, ELF_PIN, ENTRY,
    RUNTIME_PROFILE_ID, SIGNATURES, canonical, need, parse, pin, read_exact)

NAMESPACE = 'pft971240-native-persistent-saved88-runtime314-v2'
WIRE = 'pft.native-sequential-wire.v1'
FREEZE_SCHEMA = 'pft.native-sequential-source-freeze.v1'
GENERATION = '2'
COUNT = 88
ABI = SIGNATURES[ENTRY]['abi']
CAPS = {'bootstrap': 65536, 'ready': 8192, 'query': 4096, 'reply': 8192,
        'finish': 4096, 'final': 16384}
LIMITS = {'owner_as': 512 << 20, 'owner_cpu_soft': 15, 'owner_cpu_hard': 25,
          'helper_as': 256 << 20, 'helper_cpu': 25, 'file_bytes': 8 << 20,
          'bootstrap_seconds': 5, 'query_seconds': 1, 'finish_seconds': 5,
          'main_seconds': 115, 'cleanup_seconds': 5, 'outer_seconds': 120,
          'stdout_bytes': 2 << 20, 'stderr_bytes': 65536,
          'output_bytes': 16 << 20, 'files': 512, 'owner_receipt_bytes': 1 << 20}
SOURCE_NAMES = ('bench_contract.py', 'owned_children.py', 'sequential_wire.py',
                'sequential_helper.py', 'sequential_owner.py', 'check_protocol_literals.py',
                'check_timing_literals.py')


def exact_int(value, low, high, code):
    need(type(value) is int and low <= value <= high, code)
    return value


def exact_keys(value, keys, code):
    need(type(value) is dict and set(value) == set(keys), code)


def validate_pin(value, size=None):
    exact_keys(value, ('bytes', 'sha256'), 'WIRE_PIN_FIELDS')
    exact_int(value['bytes'], 0, 8 << 20, 'WIRE_PIN_BYTES')
    need(size is None or value['bytes'] == size, 'WIRE_PIN_EXTENT')
    need(type(value['sha256']) is str and
         re.fullmatch('[0-9a-f]{64}', value['sha256']), 'WIRE_PIN_SHA')


def _wire_types(value, depth=0, budget=None):
    if budget is None:
        budget = [0]
    budget[0] += 1
    need(depth <= 12 and budget[0] <= 2048, 'WIRE_JSON_COMPLEXITY')
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'WIRE_KEY_TYPE')
        for v in value.values():
            _wire_types(v, depth + 1, budget)
    elif type(value) is list:
        for v in value:
            _wire_types(v, depth + 1, budget)
    elif type(value) is int:
        exact_int(value, 0, (1 << 64) - 1, 'WIRE_INTEGER')
    else:
        need(value is None or type(value) in (str, bool), 'WIRE_VALUE_TYPE')


def encode_frame(value, kind):
    need(kind in CAPS and type(value) is dict and value.get('kind') == kind,
         'WIRE_KIND')
    _wire_types(value)
    raw = canonical(value)
    need(0 < len(raw) <= CAPS[kind], 'WIRE_FRAME_CAP')
    return struct.pack('<I', len(raw)) + raw


def decode_payload(raw, kind):
    need(kind in CAPS and 0 < len(raw) <= CAPS[kind], 'WIRE_FRAME_CAP')
    value = parse(raw)
    _wire_types(value)
    need(canonical(value) == raw, 'WIRE_NONCANONICAL')
    need(type(value) is dict and value.get('kind') == kind, 'WIRE_KIND')
    return value


def envelope(kind, session):
    return {'schema': WIRE, 'kind': kind, 'namespace': NAMESPACE,
            'session': session, 'generation': GENERATION}


BASE = {'schema', 'kind', 'namespace', 'session', 'generation'}


def validate_envelope(value, kind, session, fields):
    exact_keys(value, BASE | set(fields), 'WIRE_FIELDS')
    need(all(value[k] == v for k, v in envelope(kind, session).items()),
         'WIRE_ENVELOPE')
    need(type(session) is str and re.fullmatch('[0-9a-f]{64}', session), 'SESSION')


def bootstrap(session, freeze_pin):
    return {**envelope('bootstrap', session), 'source_freeze': freeze_pin,
            'closure': CLOSURE_PIN, 'elf': ELF_PIN, 'body': BODY_PIN,
            'input_capsule': CAPSULE_PIN, 'entry': ENTRY, 'abi': ABI,
            'generation_lo_u32': 2, 'generation_hi_u32': 0, 'planned': COUNT}


def validate_bootstrap(value, session, freeze_pin):
    expected = bootstrap(session, freeze_pin)
    validate_envelope(value, 'bootstrap', session, set(expected) - BASE)
    need(value == expected, 'BOOTSTRAP_BINDING')
    for k in ('generation_lo_u32', 'generation_hi_u32', 'planned'):
        need(type(value[k]) is int, 'BOOTSTRAP_EXACT_INTEGER')


def ready(session, freeze_pin, pid):
    return {**envelope('ready', session), 'source_freeze': freeze_pin,
            'closure': CLOSURE_PIN, 'elf': ELF_PIN, 'body': BODY_PIN,
            'entry': ENTRY, 'abi': ABI, 'runtime_profile': RUNTIME_PROFILE_ID,
            'helper_pid': pid, 'mapped': True, 'helper_terminal': False}


def validate_ready(value, session, freeze_pin, pid):
    expected = ready(session, freeze_pin, pid)
    validate_envelope(value, 'ready', session, set(expected) - BASE)
    exact_int(value['helper_pid'], 1, (1 << 31) - 1, 'READY_PID')
    need(value == expected and value['mapped'] is True and
         value['helper_terminal'] is False, 'READY_BINDING')


def snapshot_names(ordinal):
    exact_int(ordinal, 1, COUNT, 'QUERY_ORDINAL')
    return ('query-%03d.bin' % ordinal, 'body-%03d.bin' % ordinal)


def query(session, ordinal, query_pin):
    q, b = snapshot_names(ordinal)
    return {**envelope('query', session), 'ordinal': ordinal, 'query_file': q,
            'body_file': b, 'query': query_pin, 'body': BODY_PIN}


def validate_query(value, session, ordinal):
    validate_envelope(value, 'query', session,
        ('ordinal', 'query_file', 'body_file', 'query', 'body'))
    exact_int(value['ordinal'], 1, COUNT, 'QUERY_ORDINAL')
    validate_pin(value['query'], 512)
    validate_pin(value['body'], 6272)
    need(value == query(session, ordinal, value['query']), 'QUERY_BINDING')


def check_u64(text):
    need(type(text) is str and re.fullmatch('[0-9a-f]{16}', text), 'NATIVE_U64_WIRE')
    value = int(text, 16)
    high, low = value >> 32, value & 0xffffffff
    need(high == 0, 'NATIVE_ABI_HIGH_WORD')
    need(0 <= low <= 12 or low == 0x80000000, 'NATIVE_CORE_ERROR')
    return low


def decimal_ns(value):
    need(type(value) is str and re.fullmatch('0|[1-9][0-9]{0,19}', value), 'WIRE_NS')
    return int(value)


def validate_reply(value, session, ordinal, query_pin, expected_buffers, expected_code):
    validate_envelope(value, 'reply', session, ('ordinal', 'query', 'body',
        'native_u64_hex', 'abi_status_u32', 'core_u32', 'elapsed_ns', 'buffers',
        'buffer_bytes_unchanged', 'mappings_closed', 'native_attempted',
        'native_returned', 'reply_state', 'helper_terminal'))
    exact_int(value['ordinal'], 1, COUNT, 'REPLY_ORDINAL')
    validate_pin(value['query'], 512)
    validate_pin(value['body'], 6272)
    need(value['ordinal'] == ordinal and value['query'] == query_pin and
         value['body'] == BODY_PIN, 'REPLY_BINDING')
    need(type(value['buffers']) is list and len(value['buffers']) == 2, 'REPLY_BUFFER_FIELDS')
    for index, buffer in enumerate(value['buffers']):
        exact_keys(buffer, ('argument', 'kind', 'byte_length', 'sha256'), 'REPLY_BUFFER_FIELDS')
        exact_int(buffer['argument'], index, index, 'REPLY_BUFFER_ARGUMENT')
        exact_int(buffer['byte_length'], 512 if index == 0 else 6272,
                  512 if index == 0 else 6272, 'REPLY_BUFFER_EXTENT')
        need(type(buffer['kind']) is str and buffer['kind'] == 'readbuf' and
             type(buffer['sha256']) is str and
             re.fullmatch('[0-9a-f]{64}', buffer['sha256']), 'REPLY_BUFFER_IDENTITY')
    high = exact_int(value['abi_status_u32'], 0, 0xffffffff, 'REPLY_ABI_TYPE')
    low = exact_int(value['core_u32'], 0, 0xffffffff, 'REPLY_CORE_TYPE')
    observed = check_u64(value['native_u64_hex'])
    need(high == 0 and low == observed, 'REPLY_U64_DECOMPOSITION')
    need(type(expected_code) is int and 0 <= expected_code <= 12 and low == expected_code,
         'SAVED_FULL_U32_MISMATCH')
    need(value['buffers'] == expected_buffers and
         value['buffer_bytes_unchanged'] is True and value['mappings_closed'] is True,
         'REPLY_READBUF')
    for key in ('native_attempted', 'native_returned'):
        exact_int(value[key], 1, 1, 'REPLY_CALL_COUNT')
    need(value['reply_state'] == 'reply_observed' and value['helper_terminal'] is False,
         'PREMATURE_TERMINAL_CLAIM')
    return decimal_ns(value['elapsed_ns'])


def finish(session):
    return {**envelope('finish', session), 'queries': COUNT}


def validate_finish(value, session):
    validate_envelope(value, 'finish', session, ('queries',))
    exact_int(value['queries'], COUNT, COUNT, 'FINISH_COUNT')


def validate_final(value, session, ctypes_sum):
    validate_envelope(value, 'final', session, ('status', 'queries_seen',
        'native_attempted', 'native_returned', 'replies_written', 'ctypes_ns_sum',
        'sealed_context_closed', 'source_after_verified', 'runtime_after_verified',
        'input_eof_observed', 'helper_terminal', 'error', 'io'))
    need(value['status'] == 'normal' and value['error'] is None, 'HELPER_FAILED')
    for k in ('queries_seen', 'native_attempted', 'native_returned', 'replies_written'):
        exact_int(value[k], COUNT, COUNT, 'FINAL_COUNT')
    need(decimal_ns(value['ctypes_ns_sum']) == ctypes_sum, 'FINAL_CTYPES_SUM')
    need(all(value[k] is True for k in ('sealed_context_closed',
         'source_after_verified', 'runtime_after_verified', 'input_eof_observed')) and
         value['helper_terminal'] is False, 'FINAL_CUSTODY_FIELDS')
    need(type(value['io']) is dict and all(type(v) is int and 0 <= v < 1 << 64
         for v in value['io'].values()), 'FINAL_IO')


def checked_directory(path):
    path = Path(path)
    st = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and
         stat.S_ISDIR(st.st_mode) and st.st_uid == os.geteuid() and
         not st.st_mode & 0o022, 'OWNED_DIRECTORY')
    return path


def verify_source(root, freeze_pin, io):
    root = checked_directory(root)
    freeze = parse(read_exact(root / 'SOURCE_FREEZE_V1.json', freeze_pin, io))
    exact_keys(freeze, ('schema', 'status', 'files'), 'SOURCE_FREEZE_FIELDS')
    need(freeze['schema'] == FREEZE_SCHEMA and freeze['status'] == 'SOURCE_ONLY',
         'SOURCE_FREEZE_SCHEMA')
    expected_names = {'source/' + n for n in SOURCE_NAMES} | {
        'PROTOCOL_V1.json', 'SOURCE_PROVENANCE_V1.json', 'RUNTIME_PROFILE_V1.json'}
    need(type(freeze['files']) is dict and set(freeze['files']) == expected_names,
         'SOURCE_FREEZE_ROSTER')
    checked_directory(root / 'source')
    need({p.name for p in (root / 'source').iterdir()} == set(SOURCE_NAMES),
         'SOURCE_DIRECTORY_ROSTER')
    for relative, expected in sorted(freeze['files'].items()):
        validate_pin(expected)
        read_exact(root / relative, expected, io)
    return freeze


def err(error, phase):
    message = str(error)
    return {'type': type(error).__name__[:128], 'message': message[:4096],
            'message_truncated': len(message) > 4096, 'phase': str(phase)[:128]}


def fsync_directory(path, io):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
        io['directory_fsync_returned'] = io.get('directory_fsync_returned', 0) + 1
    finally:
        os.close(fd)


class Sink:
    """Create-only raw bytes; attempted/returned counters are not durability claims."""
    def __init__(self, path, cap, io):
        self.path, self.cap, self.io = Path(path), cap, io
        self.size, self.hash, self.fd, self.complete = 0, hashlib.sha256(), None, True
        io['write_open_attempted'] = io.get('write_open_attempted', 0) + 1
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                          os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
        io['write_open_returned'] = io.get('write_open_returned', 0) + 1

    def append(self, raw):
        need(type(raw) is bytes, 'WRITE_BYTES_TYPE')
        allowed = max(0, self.cap - self.size)
        overflow = len(raw) > allowed
        if overflow:
            self.complete = False
            self.io.setdefault('overflows', []).append({'path': self.path.name,
                'observed_chunk': pin(raw), 'bytes_beyond_cap_observed': len(raw) - allowed})
            raw = raw[:allowed]
        offset = 0
        while offset < len(raw):
            self.io['write_attempted'] = self.io.get('write_attempted', 0) + 1
            n = os.write(self.fd, raw[offset:])
            self.io['write_returned'] = self.io.get('write_returned', 0) + 1
            need(n > 0, 'WRITE_NO_PROGRESS')
            piece = raw[offset:offset + n]
            self.hash.update(piece)
            self.size += n
            offset += n
            self.io['write_bytes_returned'] = self.io.get('write_bytes_returned', 0) + n
        need(not overflow, 'WRITE_CAP')

    def sync(self):
        self.io['file_fsync_attempted'] = self.io.get('file_fsync_attempted', 0) + 1
        os.fsync(self.fd)
        self.io['file_fsync_returned'] = self.io.get('file_fsync_returned', 0) + 1

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)

    def identity(self):
        return {'bytes': self.size, 'sha256': self.hash.hexdigest(),
                'all_observed_bytes_retained': self.complete}


def create_bytes(path, raw, cap, io):
    sink = Sink(path, cap, io)
    try:
        sink.append(raw)
        sink.sync()
    finally:
        sink.close()
    fsync_directory(Path(path).parent, io)
    return pin(raw)


def create_json(path, value, cap, io):
    return create_bytes(path, canonical(value) + b'\n', cap, io)
