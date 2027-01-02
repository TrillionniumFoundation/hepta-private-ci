"""Live Runtime hidden queries, fixed ELF, one mapping. SOURCE_ONLY.

The helper never loads the saved88 capsule or an expected result. A reply is
provisional; this process cannot certify its own wait4 terminal or final custody.
"""
import argparse
from contextlib import ExitStack
import ctypes
import mmap
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from weight_runtime.pythia_held_contract import (BODY_PIN, CLOSURE_PIN, ELF_PIN,
    ENTRY, SIGNATURES, check_source, runtime_identity)
from weight_runtime.pythia_field_contract import read_exact
from weight_runtime.pythia_indexed12_contract import load_profile as indexed_profile
from weight_runtime.pythia_indexed12_hia import HeptaClosure
from weight_runtime.artifacts import PathPolicy
from weight_runtime.errors import loads
from weight_runtime import pythia_held_wire as wire
from weight_runtime.pythia_held_wire import need
from weight_runtime.pythia_field_contract import blob_identity as pin


def read_exact_pipe(size, io):
    chunks, remaining = [], size
    while remaining:
        io['stdin_read_attempted'] = io.get('stdin_read_attempted', 0) + 1
        piece = os.read(0, remaining)
        io['stdin_read_returned'] = io.get('stdin_read_returned', 0) + 1
        io['stdin_bytes_returned'] = io.get('stdin_bytes_returned', 0) + len(piece)
        need(bool(piece), 'INPUT_EOF_MID_FRAME')
        chunks.append(piece)
        remaining -= len(piece)
    return b''.join(chunks)


def receive(kind, io):
    length = struct.unpack('<I', read_exact_pipe(4, io))[0]
    cap = 4096 if kind == 'request' else wire.CAPS[kind]
    need(0 < length <= cap, 'INPUT_FRAME_CAP')
    raw = read_exact_pipe(length, io)
    if kind == 'request':
        parsed = loads(raw)
        need(type(parsed) is dict and parsed.get('kind') in ('query', 'finish'), 'INPUT_REQUEST_KIND')
        kind = parsed['kind']
    return wire.decode_payload(raw, kind)


def send(value, kind, io):
    raw = wire.encode_frame(value, kind)
    need(io.get('stdout_bytes_returned', 0) + len(raw) <= wire.LIMITS['stdout_bytes'],
         'HELPER_STDOUT_CAP')
    offset = 0
    while offset < len(raw):
        io['stdout_write_attempted'] = io.get('stdout_write_attempted', 0) + 1
        n = os.write(1, raw[offset:])
        io['stdout_write_returned'] = io.get('stdout_write_returned', 0) + 1
        io['stdout_bytes_returned'] = io.get('stdout_bytes_returned', 0) + n
        need(n > 0, 'HELPER_STDOUT_NO_PROGRESS')
        offset += n


def early_guard(parent):
    """No native artifact load: only libc's ordinary parent-death/rlimit gates."""
    libc = ctypes.CDLL(None, use_errno=True)
    need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0, 'EARLY_PDEATHSIG')
    need(os.getppid() == parent and parent > 1, 'EARLY_PARENT_IDENTITY')
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    resource.setrlimit(resource.RLIMIT_AS, (wire.LIMITS['helper_as'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (wire.LIMITS['helper_cpu'],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (wire.LIMITS['helper_file_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def fingerprint(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def mapped_call(functions, query, body, paths, buffers, state):
    """Fresh nonaliased mappings; no reset, replay, warmup, or hidden F32 decode."""
    before_rows, observations, mapping_rows, arguments = [], [], [], []
    result = None
    with ExitStack() as custody:
        for index, (initial, path) in enumerate(zip((query, body), paths)):
            fd = os.open(path, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
            custody.callback(os.close, fd)
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid() and
                 before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == 0o600 and
                 before.st_size == len(initial), 'SNAPSHOT_FILE_IDENTITY')
            need((before.st_dev, before.st_ino) not in
                 [(s.st_dev, s.st_ino) for s in before_rows], 'SNAPSHOT_ALIAS')
            mapping = mmap.mmap(fd, len(initial), flags=mmap.MAP_SHARED,
                                prot=mmap.PROT_READ | mmap.PROT_WRITE)
            custody.callback(mapping.close)
            need(mapping[:] == initial, 'SNAPSHOT_CHANGED_BEFORE_CALL')
            address = ctypes.addressof(ctypes.c_ubyte.from_buffer(mapping))
            arguments.extend((address, len(initial)))
            mapping_rows.append((fd, before, initial, mapping))
            before_rows.append(before)
        arguments.extend((2, 0))
        fn = functions[ENTRY]
        try:
            state['native_attempted'] += 1
            start = time.perf_counter_ns()
            result = fn(*arguments)
            elapsed = time.perf_counter_ns() - start
            state['native_returned'] += 1
        finally:
            # Do not retain a callable outside the sealed mapping's context.
            del fn
        need(type(result) is int and 0 <= result < 1 << 64, 'NATIVE_RETURN_TYPE')
        state['ctypes_ns_sum'] += elapsed
        unchanged = True
        for index, (fd, before, initial, mapping) in enumerate(mapping_rows):
            returned_bytes = mapping[:]
            observations.append(buffers.buffer_observation(index, 'readbuf', returned_bytes))
            unchanged = unchanged and returned_bytes == initial and fingerprint(before) == fingerprint(os.fstat(fd))
    # ExitStack has closed BOTH mappings and their descriptors before returning.
    return result, elapsed, observations, unchanged


def main():
    parser = argparse.ArgumentParser()
    for name in ('output', 'session', 'manifest-sha256'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--manifest-bytes', required=True, type=int)
    parser.add_argument('--parent', required=True, type=int)
    args = parser.parse_args()
    state = {'queries_seen': 0, 'native_attempted': 0, 'native_returned': 0,
        'replies_written': 0, 'ctypes_ns_sum': 0, 'sealed_context_closed': False,
        'source_after_verified': False, 'runtime_after_verified': False,
        'input_eof_observed': False}
    io, phase, error, status, session_validated = {}, 'early_guard', None, 'failed', False
    try:
        early_guard(args.parent)
        output = wire.checked_directory(args.output)
        snapshots = wire.checked_directory(output / 'snapshots')
        manifest_pin = {'bytes': args.manifest_bytes, 'sha256': args.manifest_sha256}
        wire.validate_pin(manifest_pin)
        manifest = loads(read_exact(output / 'BOOTSTRAP_MANIFEST.json', manifest_pin, io))
        need(manifest['schema'] == 'hepta.weight.indexed12-held-bootstrap.v1' and
             manifest['session'] == args.session and manifest['generation'] == '2' and
             manifest['limits'] == wire.LIMITS and manifest['output'] == str(output),
             'BOOTSTRAP_MANIFEST')
        source_pin = manifest['source_pin']
        phase = 'source_runtime_before'
        check_source(manifest['worker_sources'], source_pin, io)
        profile = indexed_profile(io)
        runtime_before = runtime_identity(io, helper=True)
        need(runtime_before == manifest['runtime'], 'HELPER_RUNTIME_BINDING')
        need(os.getpriority(os.PRIO_PROCESS, 0) >= 15, 'HELPER_NICE')
        deadline = int(manifest['deadline_monotonic_ns']) / 1000000000
        need(time.monotonic() < deadline, 'HELPER_SESSION_DEADLINE')
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.setitimer(signal.ITIMER_REAL, deadline - time.monotonic())
        hepta_root = wire.checked_directory(manifest['hepta_root'])
        closure = HeptaClosure(hepta_root, profile, PathPolicy([str(hepta_root)], output), io)
        import hepta.hia_agent_buffers as buffers
        import hepta.hia_program as program
        setup = closure.module._child_setup
        sealed = closure.module._sealed_native_functions
        validate = buffers.validate_cases
        observe = buffers.buffer_observation
        scalar = program.scalar_value_valid

        def bindings():
            need(closure.module._child_setup is setup and
                 closure.module._sealed_native_functions is sealed and
                 buffers.validate_cases is validate and buffers.buffer_observation is observe and
                 program.scalar_value_valid is scalar, 'ORIGINAL_HELPER_REBOUND')
            need(not [k for k in os.environ if k.startswith('HEPTA_HIA_')], 'SELECTOR_ENVIRONMENT')

        setup(args.parent, wire.LIMITS['helper_as'], wire.LIMITS['helper_cpu'])
        elf = read_exact(output / 'inputs/router.so', ELF_PIN, io)
        body = read_exact(output / 'inputs/body.bin', BODY_PIN, io)
        phase = 'bootstrap'
        boot = receive('bootstrap', io)
        wire.validate_bootstrap(boot, args.session, source_pin)
        session_validated = True
        phase = 'sealed_mapping'
        with sealed(elf, SIGNATURES) as functions:
            bindings()
            # The sealed context lazily imports mapping helpers: check their origins too.
            closure.check()
            send(wire.ready(args.session, source_pin, os.getpid()), 'ready', io)
            while True:
                ordinal = state['queries_seen'] + 1
                phase = 'query_or_finish_%03d' % ordinal
                request = receive('request', io)
                if request['kind'] == 'finish':
                    wire.validate_finish(request, args.session, state['queries_seen'])
                    break
                need(ordinal <= wire.COUNT, 'HELPER_QUERY_CAP')
                wire.validate_query(request, args.session, ordinal)
                bindings()
                state['queries_seen'] += 1
                qpath = snapshots / request['query_file']
                bpath = snapshots / request['body_file']
                query = read_exact(qpath, request['query'], io)
                current_body = read_exact(bpath, BODY_PIN, io)
                need(current_body == body, 'CURRENT_BODY_CHANGED')
                case = {'function': ENTRY,
                        'arguments': [{'bytes_hex': query.hex()}, {'bytes_hex': body.hex()}, 2, 0]}
                need(validate(SIGNATURES, [case]) == 6784, 'ORIGINAL_ARGUMENT_VALIDATION')
                value, elapsed, observations, unchanged = mapped_call(
                    functions, query, body, (qpath, bpath), buffers, state)
                high, low = value >> 32, value & 0xffffffff
                reply = {**wire.envelope('reply', args.session), 'ordinal': ordinal,
                    'query': request['query'], 'body': BODY_PIN, 'native_u64_hex': '%016x' % value,
                    'abi_status_u32': high, 'core_u32': low, 'elapsed_ns': str(elapsed),
                    'buffers': observations, 'buffer_bytes_unchanged': unchanged,
                    'mappings_closed': True, 'native_attempted': 1, 'native_returned': 1,
                    'reply_state': 'reply_observed', 'helper_terminal': False}
                send(reply, 'reply', io)
                state['replies_written'] += 1
                need(unchanged, 'NATIVE_READBUF_CHANGED')
                wire.check_u64(reply['native_u64_hex'])
            phase = 'finish'
            io['stdin_read_attempted'] = io.get('stdin_read_attempted', 0) + 1
            trailing = os.read(0, 1)
            io['stdin_read_returned'] = io.get('stdin_read_returned', 0) + 1
            io['stdin_bytes_returned'] = io.get('stdin_bytes_returned', 0) + len(trailing)
            need(trailing == b'', 'INPUT_TRAILING_BYTES')
            state['input_eof_observed'] = True
            bindings()
        state['sealed_context_closed'] = True
        phase = 'source_runtime_after'
        closure.check()
        bindings()
        check_source(manifest['worker_sources'], source_pin, io)
        read_exact(output / 'inputs/router.so', ELF_PIN, io)
        read_exact(output / 'inputs/body.bin', BODY_PIN, io)
        state['source_after_verified'] = True
        need(runtime_identity(io, helper=True) == runtime_before, 'RUNTIME_CHANGED')
        state['runtime_after_verified'] = True
        status = 'normal'
    except BaseException as exc:
        error = wire.err(exc, phase)
        # Original stderr is retained by the owning parent; any truncation is explicit.
        raw = traceback.format_exc().encode('utf-8', 'backslashreplace')
        io['stderr_traceback_bytes_observed'] = len(raw)
        io['stderr_traceback_truncated'] = int(len(raw) > wire.LIMITS['stderr_bytes'])
        raw = raw[:wire.LIMITS['stderr_bytes']]
        try:
            offset = 0
            while offset < len(raw):
                n = os.write(2, raw[offset:])
                if n <= 0:
                    break
                offset += n
                io['stderr_bytes_written'] = offset
        except BaseException:
            pass
    if session_validated:
        final = {**wire.envelope('final', args.session), **state, 'status': status,
                 'ctypes_ns_sum': str(state['ctypes_ns_sum']), 'helper_terminal': False,
                 'error': error, 'io': dict(io)}
        try:
            send(final, 'final', io)
        except BaseException:
            return 1
    return 0 if status == 'normal' else 1


if __name__ == '__main__':
    raise SystemExit(main())
