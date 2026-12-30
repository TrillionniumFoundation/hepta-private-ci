"""Known historical replay only: one existing Rust stdio process, no policy edits."""
import os
from pathlib import Path
import select
import signal
import subprocess
import time

from replay_support import (BINARY, BINARY_SHA, CONFIG, TASK, WORKSPACE,
                            canonical, digest, parsed, require, save)

KNOWN_HISTORICAL_REPLAY = True


class Stdio:
    def __init__(self, error_stream, journal):
        self.sequence = 0
        self.buffer = b''
        self.journal = journal
        self.pending_mutation = None
        self.tool_call_counts = {'weight_artifact_patch': 0, 'weight_artifact_restore': 0}
        self.proc = subprocess.Popen(
            [str(BINARY), 'mcp', '--path', str(WORKSPACE), '--runtime-config', str(CONFIG)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=error_stream,
            cwd=str(TASK), start_new_session=True)
        os.set_blocking(self.proc.stdin.fileno(), False)
        os.set_blocking(self.proc.stdout.fileno(), False)

    def pin_loaded_binary(self):
        path = Path('/proc') / str(self.proc.pid) / 'exe'
        st = path.stat()
        record = {'pid': self.proc.pid, 'bytes': st.st_size, 'sha256': digest(path),
                  'device': st.st_dev, 'inode': st.st_ino}
        require(record['sha256'] == BINARY_SHA, 'EXECUTED_BINARY_SHA_MISMATCH')
        return record

    def send(self, message, deadline=None):
        deadline = time.monotonic() + 60 if deadline is None else deadline
        raw = canonical(message) + b'\n'
        require(len(raw) <= 131072, 'RPC_REQUEST_TOO_LARGE')
        position = 0
        while position < len(raw):
            remaining = deadline - time.monotonic()
            require(remaining > 0, 'RPC_SEND_TIMEOUT')
            require(self.proc.poll() is None, 'RPC_CHILD_EXITED_BEFORE_SEND_COMPLETE')
            _, writable, _ = select.select([], [self.proc.stdin], [], min(1, remaining))
            if writable:
                try:
                    written = os.write(self.proc.stdin.fileno(), raw[position:])
                    require(written > 0, 'RPC_ZERO_WRITE')
                    position += written
                except BlockingIOError:
                    pass

    def rpc(self, method, params, label, *, mutation=None):
        require(self.pending_mutation is None, 'UNRESOLVED_MUTATION_MUST_NOT_BE_RETRIED')
        self.sequence += 1
        call_id = self.sequence
        deadline = time.monotonic() + 60
        if mutation is not None:
            require(mutation in self.tool_call_counts and method == 'tools/call' and
                    params['name'] == mutation, 'UNDECLARED_MUTATION')
            self.tool_call_counts[mutation] += 1
            require(self.tool_call_counts[mutation] == 1, 'ONE_CALL_PER_MUTATION_REQUIRED')
            self.pending_mutation = {'tool': mutation, 'rpc_id': call_id}
            stage = 'patch_dispatched' if mutation == 'weight_artifact_patch' else 'restore_dispatched'
            self.journal.event(stage, rpc_id=call_id, tool=mutation,
                               transport_effect_unknown_until_response=True)
        self.send({'jsonrpc': '2.0', 'id': call_id, 'method': method, 'params': params}, deadline)
        frames = 0
        while True:
            while b'\n' in self.buffer:
                line, self.buffer = self.buffer.split(b'\n', 1)
                frames += 1
                require(frames <= 1024, 'RPC_FRAME_COUNT_LIMIT')
                require(time.monotonic() < deadline, 'RPC_RESPONSE_TIMEOUT')
                if not line.strip():
                    continue
                reply = parsed(line)
                require(isinstance(reply, dict), 'RPC_OBJECT_REQUIRED')
                if reply.get('id') == call_id:
                    reference = save(label + '.response.private.json', reply)
                    self.pending_mutation = None
                    self.journal.event('rpc_response_received', rpc_id=call_id,
                                       response=reference, mutation=mutation)
                    return reply, reference
                require('id' not in reply, 'UNEXPECTED_RPC_RESPONSE_ID')
            remaining = deadline - time.monotonic()
            require(remaining > 0, 'RPC_RESPONSE_TIMEOUT')
            readable, _, _ = select.select([self.proc.stdout], [], [], min(1, remaining))
            if not readable:
                require(self.proc.poll() is None, 'RPC_CHILD_EXITED_BEFORE_REPLY')
                continue
            chunk = os.read(self.proc.stdout.fileno(), 65536)
            require(bool(chunk), 'RPC_EOF_BEFORE_REPLY')
            self.buffer += chunk
            require(len(self.buffer) <= 4 * 1024 * 1024, 'RPC_BOUNDED_READER_LIMIT')

    def close(self):
        before_eof = self.proc.poll()
        forced = []
        if not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            rc = self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            for signum, name in [(signal.SIGTERM, 'SIGTERM_owned_child_group'),
                                 (signal.SIGKILL, 'SIGKILL_owned_child_group')]:
                forced.append(name)
                try:
                    os.killpg(self.proc.pid, signum)
                except ProcessLookupError:
                    pass
                try:
                    rc = self.proc.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    continue
            else:
                raise RuntimeError('OWNED_CHILD_DID_NOT_EXIT_AFTER_CLEANUP')
        self.proc.stdout.close()
        return {'exit_code': rc, 'pre_eof_returncode': before_eof,
                'normal_eof': before_eof is None and not forced and rc == 0,
                'cleanup_signals': forced, 'only_owned_process_group_signalled': True}


def tool_value(reply):
    require('error' not in reply, 'RPC_ERROR_RECEIVED')
    result = reply.get('result', {})
    require(result.get('isError') is not True, 'NATIVE_TOOL_ERROR_RECEIVED')
    texts = [part['text'] for part in result.get('content', []) if part.get('type') == 'text']
    require(len(texts) == 1, 'ONE_NATIVE_JSON_RECEIPT_REQUIRED')
    value = parsed(texts[0])
    require(isinstance(value, dict), 'NATIVE_RECEIPT_OBJECT_REQUIRED')
    return value
